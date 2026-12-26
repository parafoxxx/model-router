"""Label test on messages I did not write. `python outside_test.py sample` picks them, `python outside_test.py` runs the models."""
import json, random, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from router import HERE, answer
from run_eval import p95

SAMPLE = HERE / "data/outside_labels.jsonl"
API = "https://datasets-server.huggingface.co/rows?dataset=Sachin-099%2Fhinglish-support-intents-india&config=default"
SETUPS = ("cheapest", "middle", "frontier")  # Version 2 sends a tagged label job to "cheapest"
PROMPT = """Label this customer support message. Reply only with JSON like {"topic": "...", "mood": "..."}.

topic, pick one:
- payment_failed: payment attempt declined, timed out, or marked failed
- refund_status: status or timing of an expected refund or reversal
- order_delay: late, stuck, or missed order or delivery
- wrong_or_damaged_item: received item is wrong, defective, damaged, or incomplete
- cancel_order: request to stop or cancel an order
- login_issue: sign-in, password, OTP, or account-access problem
- kyc_verification: identity verification, document upload, or KYC review
- network_or_recharge_issue: mobile network, data, calling, SMS, or prepaid-recharge problem
- billing_dispute: disputed charge, bill, duplicate debit, or unexpected amount
- feedback_or_other: praise, suggestion, general information, or anything else

mood, pick one:
- negative: frustration, anger, worry, disappointment, or distress
- neutral: factual question or request without emotional evaluation
- positive: thanks, praise, satisfaction, or clearly happy wording

Message: """


def make_sample():
    """Shuffle all 3,000 rows with a fixed seed, then keep one message from each of the first 100 scenarios."""
    rows = []
    for split, size in (("train", 2400), ("validation", 300), ("test", 300)):
        for start in range(0, size, 100):
            with urllib.request.urlopen(f"{API}&split={split}&offset={start}&length=100", timeout=60) as r:
                page = json.loads(r.read())
            names = {f["name"]: f["type"].get("names") for f in page["features"] if isinstance(f["type"], dict)}
            for x in (p["row"] for p in page["rows"]):
                rows.append({"id": x["id"], "scenario": x["scenario_id"], "text": x["text"],
                             "topic": names["intent"][x["intent"]], "mood": names["sentiment"][x["sentiment"]]})
    rows.sort(key=lambda r: r["id"])
    random.Random(20261225).shuffle(rows)
    one_each = {}
    for r in rows:
        one_each.setdefault(r["scenario"], r)
    picked = list(one_each.values())[:100]
    SAMPLE.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in picked), encoding="utf-8")
    print(f"Saved {len(picked)} messages from {len(rows)} rows to {SAMPLE.name}")


def run_one(job):
    setup, item = job
    r = answer(PROMPT + item["text"], setup)
    text = r["text"]
    try:
        got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        got = {}  # Unreadable answer: both labels count as wrong
    return {**item, "setup": setup, "got_topic": got.get("topic"), "got_mood": got.get("mood"),
            "topic_ok": got.get("topic") == item["topic"], "mood_ok": got.get("mood") == item["mood"], **r}


def main():
    items = [json.loads(line) for line in SAMPLE.read_text(encoding="utf-8").splitlines()]
    with ThreadPoolExecutor(24) as pool:
        rows = list(pool.map(run_one, [(s, i) for i in items for s in SETUPS]))
    out = HERE / f"results/outside_labels_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{out.name}\n| Setup | Topic right | Mood right | Rs per 1,000 | p95 (s) | Errors |\n|---|---|---|---|---|---|")
    for s in SETUPS:
        g = [r for r in rows if r["setup"] == s]
        print(f"| {s} | {sum(r['topic_ok'] for r in g)}/{len(g)} | {sum(r['mood_ok'] for r in g)}/{len(g)} "
              f"| {1000 * mean(r['cost_rs'] for r in g):.2f} | {p95([r['latency_s'] for r in g]):.2f} | {sum(bool(r['error']) for r in g)} |")
    print(f"Total cost Rs {sum(r['cost_rs'] for r in rows):.2f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    make_sample() if sys.argv[1:] == ["sample"] else main()
