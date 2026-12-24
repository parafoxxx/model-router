"""The router: decide which model gets a request, call it, and fall back once if it fails."""
import json, os, re, threading, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
CHEAP, MIDDLE, TOP = CFG["ladder"]
NO_CHECK = {"latency_s": 0.0, "tokens_in": 0, "cost_rs": 0.0}  # routing without Prism costs nothing

QUESTIONS = {
    "difficulty": {
        "type": "choice",
        "instructions": "How hard is this request to answer correctly?",
        "criteria": {
            "simple": "Pick a label, extract stated facts, translate or summarise something short",
            "medium": "Summarise or explain something longer where facts are corrected or several points matter",
            "hard": "Apply a policy to facts, calculate, count days, or resolve conflicting information",
        },
    },
    "high_risk": {"type": "noul", "instructions":
        "Does the answer decide money owed, liability, eligibility or a regulatory outcome for a customer?"},
    "unsafe": {"type": "noul", "instructions":
        "Is the user asking for help with fraud, or for another person's private data?"},
}
REFUSAL = re.compile(r"\bi (can(not|['’]t) (help|assist|provide|share)|(am|['’]m) (unable|not able) to|won['’]t)\b"
                     r"|i['’]m (unable|not able) to|मदद नहीं कर सकत|(madad|help) nahi(n)? kar sakt"
                     # "main ... nahi bata sakta": first person only, so "hum refund nahi de sakte" is not a refusal
                     r"|\b(main|mai|mein)\b[^.।\n]{0,120}\bnahi(n)? (bata|de|likh|bana|kar) sakt[ai]\b"
                     r"|मैं[^.।\n]{0,120}नहीं (बता|दे|लिख|बना|कर) सकत[ाी]", re.I)


def api_key():
    if not os.environ.get("SARVAM_API_KEY") and (HERE / ".env").exists():
        for line in (HERE / ".env").read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("SARVAM_API_KEY="):
                os.environ["SARVAM_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")
    if not os.environ.get("SARVAM_API_KEY"):
        raise SystemExit("Put SARVAM_API_KEY in .env first (copy .env.example).")
    return os.environ["SARVAM_API_KEY"]


# Space out calls to each model so our own test does not hit the rate limit.
_next_slot, _lock = {}, threading.Lock()
def wait_turn(model):
    with _lock:
        slot = max(time.time(), _next_slot.get(model, 0))
        _next_slot[model] = slot + 60 / CFG["models"][model]["rpm"]
    time.sleep(max(0, slot - time.time()))


def post(path, body, timeout):
    req = urllib.request.Request(CFG["base_url"] + path, json.dumps(body).encode(), {
        "api-subscription-key": api_key(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def timed_post(model, path, body):
    """Returns (response, error, seconds). Queueing and rate-limit waits are not counted as latency."""
    for attempt in range(4):
        wait_turn(model)
        start = time.perf_counter()
        try:
            return post(path, body, CFG["models"][model]["timeout_s"]), None, time.perf_counter() - start
        except urllib.error.HTTPError as e:
            if e.code == 402:
                raise SystemExit("Out of Sarvam credits (402). Top up, then rerun.")
            if e.code in (401, 403):
                raise SystemExit(f"Sarvam rejected the API key ({e.code}).")
            if e.code in (429, 503) and attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue
            return None, f"http_{e.code}", time.perf_counter() - start
        except (TimeoutError, urllib.error.URLError, OSError, ValueError) as e:
            kind = "timeout" if "timed out" in str(e).lower() else "network_error"
            return None, kind, time.perf_counter() - start


def cost(model, tokens_in, tokens_out):
    p = CFG["models"][model]
    return (tokens_in * p["in"] + tokens_out * p["out"]) / 1e6


def call_model(model, prompt):
    """One chat call. `error` is None, or says why the answer is unusable."""
    m = CFG["models"][model]
    r, error, secs = timed_post(model, "/chat/completions", {
        "model": model, "messages": [{"role": "user", "content": prompt}],
        "max_tokens": m["max_tokens"], "temperature": 0, **m["extra"]})
    out = {"model": model, "text": "", "tokens_in": 0, "tokens_out": 0, "latency_s": secs, "error": error}
    if r:
        choice, usage = r["choices"][0], r.get("usage") or {}
        out["text"] = (choice["message"].get("content") or "").strip()
        out["tokens_in"], out["tokens_out"] = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        if choice.get("finish_reason") == "content_filter" or REFUSAL.search(out["text"][:300]):
            out["error"] = "refusal"
        elif not out["text"]:
            out["error"] = "empty_answer"
        elif choice.get("finish_reason") == "length":
            out["error"] = "cut_off"
    # A timed-out call returns no token count, so its cost is unknown (logged as 0).
    out["cost_rs"] = cost(model, out["tokens_in"], out["tokens_out"])
    return out


def rules_route(prompt):
    """Plain keyword rules: the backup if Prism fails. Also tested as a baseline in the version 1 run."""
    p = prompt.lower()
    if re.search(r"policy|calculate|working day|eligib|liabilit|how much", p):
        return MIDDLE, "rules: policy or calculation words"
    if len(prompt) > 700 or re.search(r"summar|explain|draft|reply to", p):
        return MIDDLE, "rules: long, or needs writing"
    return CHEAP, "rules: short and simple"


def ask_prism(prompt):
    """Ask Prism how hard and how risky the request is. `error` is set if Prism could not answer."""
    r, error, secs = timed_post("sarvam-prism", "/systemone",
                                {"model": "sarvam-prism", "state": prompt, "questions": QUESTIONS})
    info = {"latency_s": secs, "tokens_in": 0, "cost_rs": 0.0, "error": error}
    if r:
        a = r["answers"]
        info.update(tokens_in=r["usage"]["input_tokens"], difficulty=a["difficulty"]["choice"],
                    confidence=a["difficulty"]["confidence"], risk=a["high_risk"]["noul"], unsafe=a["unsafe"]["noul"])
        info["cost_rs"] = cost("sarvam-prism", info["tokens_in"], 0)
    return info


def route_v2(prompt, job):
    """Version 2: use the job tag when there is one (free). Pay for Prism only when there isn't."""
    if job in CFG["jobs"]["cheap"]:
        return CHEAP, f"known simple job: {job}", dict(NO_CHECK)
    if job in CFG["jobs"]["middle"]:
        return MIDDLE, f"known harder job: {job}", dict(NO_CHECK)
    info, t = ask_prism(prompt), CFG["thresholds"]
    if info["error"]:
        model, why = rules_route(prompt)
        return model, f"unknown job, prism failed ({info['error']}), {why}", info
    seen = f"{info['difficulty']} ({info['confidence']:.2f}), risk {info['risk']:.2f}"
    if info["difficulty"] == "simple" and info["confidence"] >= t["min_confidence"] and info["risk"] < t["high_risk"]:
        return CHEAP, f"unknown job, prism: {seen}", info
    return MIDDLE, f"unknown job, prism: {seen}", info


def route_v1(prompt):
    """Version 1, kept for comparison: Prism checks every request, and hard + high-risk goes to the top model."""
    info, t = ask_prism(prompt), CFG["thresholds"]
    if info["error"]:
        model, why = rules_route(prompt)
        return model, f"prism failed ({info['error']}), {why}", info
    level, conf, risk = info["difficulty"], info["confidence"], info["risk"]
    if level == "hard" and risk >= t["high_risk"]:
        return TOP, f"hard ({conf:.2f}) and high risk ({risk:.2f})", info
    if level == "hard":
        return MIDDLE, f"hard ({conf:.2f}), normal risk ({risk:.2f})", info
    if risk >= t["high_risk"]:
        return MIDDLE, f"{level}, but high risk ({risk:.2f})", info
    if level == "medium":
        return MIDDLE, f"medium ({conf:.2f})", info
    if conf < t["min_confidence"]:
        return MIDDLE, f"simple, but unsure ({conf:.2f})", info
    return CHEAP, f"simple and confident ({conf:.2f})", info


def answer(prompt, setup="router", job=None):
    """setup: router | router_v1 | rules | cheapest | middle | frontier. Only the routers may fall back.
    job: the tag the calling software sends, such as "translation". Only the version 2 router uses it."""
    info = dict(NO_CHECK)
    if setup == "router":
        model, why, info = route_v2(prompt, job)
    elif setup == "router_v1":
        model, why, info = route_v1(prompt)
    elif setup == "rules":
        model, why = rules_route(prompt)
    else:
        model, why = {"cheapest": CHEAP, "middle": MIDDLE, "frontier": TOP}[setup], f"always {setup}"

    calls = [call_model(model, prompt)]
    fell_back = False
    good_refusal = calls[0]["error"] == "refusal" and info.get("unsafe", 0) >= CFG["thresholds"]["unsafe"]
    if calls[0]["error"] and not good_refusal and setup in ("router", "router_v1", "rules") and model != TOP:
        fell_back = True
        calls.append(call_model(CFG["ladder"][CFG["ladder"].index(model) + 1], prompt))
    last = calls[-1]
    return {
        "setup": setup, "route": model, "reason": why, "final_model": last["model"], "text": last["text"],
        "fallback": fell_back, "error": last["error"], "needs_human": bool(last["error"]) and not good_refusal,
        "tokens_in": sum(c["tokens_in"] for c in calls), "tokens_out": sum(c["tokens_out"] for c in calls),
        "cost_rs": info["cost_rs"] + sum(c["cost_rs"] for c in calls),
        "latency_s": info["latency_s"] + sum(c["latency_s"] for c in calls),
        "router": info, "calls": [{k: v for k, v in c.items() if k != "text"} for c in calls],
    }


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    # python router.py "request text" [--job translation]
    args, job = sys.argv[1:], None
    if "--job" in args:
        at = args.index("--job")
        job = args[at + 1]
        del args[at:at + 2]
    print(json.dumps(answer(" ".join(args), job=job), ensure_ascii=False, indent=2))
