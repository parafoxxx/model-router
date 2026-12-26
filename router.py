"""The router: decide which model gets a request, call it, and fall back once if it fails."""
import json, os, re, threading, time, urllib.error, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
CHEAP, MIDDLE, TOP = CFG["ladder"]
NO_CHECK = {"latency_s": 0.0, "tokens_in": 0, "cost_rs": 0.0}  # routing without Prism costs nothing
RISK = re.compile("|".join(CFG["v3"]["risk_patterns"]), re.I)
ROUTERS = ("router_v1", "router_v2", "router_v3", "router", "rules")
BASELINES = {"cheapest": CHEAP, "middle": MIDDLE, "frontier": TOP}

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
REFUSAL = re.compile(r"\bi (?:cannot|can['’]t|won['’]t|will not) (?:help|assist|provide|share|write|create|give|comply)\b"
                     r"|\bi (?:am (?:unable|not able) to|must decline|refuse to)\b"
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
    """Service time includes retry attempts and backoff. Exclude only local RPM pacing."""
    start = time.perf_counter()
    for attempt in range(4):
        before_wait = time.perf_counter()
        wait_turn(model)
        start += time.perf_counter() - before_wait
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
    if not error:
        if not isinstance(r, dict) or not r.get("choices"):
            out.update(error="invalid_response", cost_rs=0.0)
            return out
        choice, usage = r["choices"][0], r.get("usage") or {}
        message = choice.get("message") or {}
        out["text"] = (message.get("content") or "").strip()
        out["tokens_in"], out["tokens_out"] = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        if message.get("refusal") or choice.get("finish_reason") == "content_filter" or REFUSAL.search(out["text"][:300]):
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
    info = {"latency_s": secs, "tokens_in": 0, "cost_rs": 0.0, "error": error, "prism_checked": True}
    if not error:
        try:
            info["tokens_in"] = r["usage"]["input_tokens"]
            info["cost_rs"] = cost("sarvam-prism", info["tokens_in"], 0)
            a = r["answers"]
            info.update(difficulty=a["difficulty"]["choice"], confidence=float(a["difficulty"]["confidence"]),
                        risk=float(a["high_risk"]["noul"]), unsafe=float(a["unsafe"]["noul"]))
        except (KeyError, TypeError, ValueError):
            info["error"] = "invalid_response"
    return info


def route_v3(prompt, job):
    """Allow cheap generation only for approved work with no local risk signal."""
    if job == "classification":
        return MIDDLE, "protected complaint classification", dict(NO_CHECK)
    if job not in CFG["v3"]["low_risk_jobs"]:
        why = f"known harder job: {job}" if job in CFG["jobs"]["middle"] else "missing or unapproved job"
        return MIDDLE, why, dict(NO_CHECK)
    if RISK.search(prompt):
        return MIDDLE, f"risk rule overrides job: {job}", dict(NO_CHECK)
    return CHEAP, f"approved job, no risk signal: {job}", dict(NO_CHECK)


def route_v2(prompt, job):
    """Version 2: use the job tag when there is one (free). Pay for Prism only when there isn't."""
    # One request can hold several jobs, such as "extraction+summary". The hardest known job picks the model.
    jobs = [part.strip() for part in (job or "").split("+")]
    if all(part in CFG["jobs"]["cheap"] for part in jobs):
        return CHEAP, f"known simple job: {job}", dict(NO_CHECK)
    if any(part in CFG["jobs"]["middle"] for part in jobs):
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


def answer(prompt, setup="router_v2", job=None):
    """Version 2 is the final router. 'router' is its older name in the first logs."""
    start = time.perf_counter()
    info = dict(NO_CHECK)
    if setup == "router_v3":
        model, why, info = route_v3(prompt, job)
    elif setup in ("router", "router_v2"):
        model, why, info = route_v2(prompt, job)
    elif setup == "router_v1":
        model, why, info = route_v1(prompt)
    elif setup == "rules":
        model, why = rules_route(prompt)
    else:
        model, why = BASELINES[setup], f"always {setup}"

    # Prism's service time is already recorded. Local routes only need a timer.
    if not info.setdefault("prism_checked", False):
        info["latency_s"] = time.perf_counter() - start
    calls = [call_model(model, prompt)]
    # Never send a refused request to another model, even if Prism was skipped or failed.
    if setup in ROUTERS and model != TOP and calls[0]["error"] not in (None, "refusal"):
        calls.append(call_model(CFG["ladder"][CFG["ladder"].index(model) + 1], prompt))
    last = calls[-1]
    refused = last["error"] == "refusal"
    confirmed = refused and info.get("unsafe", 0) >= CFG["thresholds"]["unsafe"]
    return {
        "setup": setup, "route": model, "reason": why, "final_model": last["model"], "text": last["text"],
        "fallback": len(calls) > 1, "error": last["error"], "needs_human": bool(last["error"]) and not confirmed,
        "refusal_action": ("kept" if confirmed else "review") if refused else None,
        "tokens_in": sum(c["tokens_in"] for c in calls), "tokens_out": sum(c["tokens_out"] for c in calls),
        "cost_rs": info["cost_rs"] + sum(c["cost_rs"] for c in calls),
        "latency_s": info["latency_s"] + sum(c["latency_s"] for c in calls),
        "wall_s": time.perf_counter() - start,
        "router": info, "calls": [{k: v for k, v in c.items() if k != "text"} for c in calls],
    }


if __name__ == "__main__":
    import argparse, sys
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="+")
    parser.add_argument("--setup", choices=ROUTERS + tuple(BASELINES), default="router_v2")
    parser.add_argument("--job")
    args = parser.parse_args()
    print(json.dumps(answer(" ".join(args.prompt), args.setup, args.job), ensure_ascii=False, indent=2))
