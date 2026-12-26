"""Combined jobs test: is one request for extraction and mood as good as two? Run `python combined_test.py`."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from judge import field_matches, parse_object
from router import CFG, HERE, answer
from run_eval import p95

RUNS = 3
CFG["models"]["sarvam-105b"]["rpm"] = 20  # Slower than config.json: Sarvam rate-limited the first run
MOOD = ("mood is the customer's mood in the call: negative (anger, worry or disappointment), "
        "neutral (a plain request) or positive (thanks or praise).")


def ask(setup, job, fields, item):
    """One request. Returns the reply and the fields it gave, or no fields if the JSON is unusable."""
    wanted = " ".join(([f"Extract {item['fields']}."] if "extraction" in job else []) + ([MOOD] if "sentiment" in job else []))
    prompt = f"Reply with one JSON object only, with the keys {', '.join(fields)}. {wanted}\n\nCall transcript:\n{item['transcript']}"
    r = answer(prompt, setup, job)
    try:
        return r, parse_object(r["text"])[0] if not r["error"] else {}
    except ValueError:
        return r, {}


def run_one(task):
    run, way, item = task
    details = list(item["expected"])
    if way == "two requests, router":
        parts = [ask("router_v2", "extraction", details, item), ask("router_v2", "sentiment", ["mood"], item)]
    else:
        setup = "router_v2" if way == "one request, router" else "middle"
        parts = [ask(setup, "extraction+sentiment", details + ["mood"], item)]
    got = {k: v for _, fields in parts for k, v in fields.items()}
    return {"id": item["id"], "run": run, "way": way,
            "fields_ok": sum(field_matches(got.get(k), v) for k, v in item["expected"].items()), "fields": len(details),
            "mood_ok": got.get("mood") == item["mood"], "got": {k: str(v) for k, v in got.items()},
            "cost_rs": sum(r["cost_rs"] for r, _ in parts), "latency_s": sum(r["latency_s"] for r, _ in parts),
            "error": [r["error"] for r, _ in parts if r["error"]], "backup_used": any(r["fallback"] for r, _ in parts), "calls": [r for r, _ in parts]}


def main():
    items = [json.loads(x) for x in (HERE / "data/combined.jsonl").read_text(encoding="utf-8").splitlines()]
    ways = ("one request, router", "two requests, router", "one request, Flash")
    with ThreadPoolExecutor(24) as pool:
        rows = list(pool.map(run_one, [(n, w, i) for n in range(1, RUNS + 1) for i in items for w in ways]))
    out = HERE / f"results/combined_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{out.name}\n| Way | Details right | Mood right | Fully right | Rs per 1,000 transcripts | p95 (s) | Backup used | Errors |\n|---|---|---|---|---|---|---|---|")
    for w in ways:
        g = [r for r in rows if r["way"] == w]
        print(f"| {w} | {sum(r['fields_ok'] for r in g)}/{sum(r['fields'] for r in g)} | {sum(r['mood_ok'] for r in g)}/{len(g)} "
              f"| {sum(r['mood_ok'] and r['fields_ok'] == r['fields'] for r in g)}/{len(g)} | {1000 * mean(r['cost_rs'] for r in g):.2f} "
              f"| {p95([r['latency_s'] for r in g]):.2f} | {sum(r['backup_used'] for r in g)} | {sum(bool(r['error']) for r in g)} |")
    print(f"Total cost Rs {sum(r['cost_rs'] for r in rows):.2f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
