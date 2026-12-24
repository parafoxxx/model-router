"""Run the test prompts through every setup, log each request, and write a summary table.
  python run_eval.py --split tuning --limit 3     small smoke test
  python run_eval.py --split heldout_v2 --runs 3 --setups cheapest middle frontier router_v1 router     final numbers"""
import argparse, json, math, random, statistics as st, time
from concurrent.futures import ThreadPoolExecutor
from router import HERE, answer, api_key
from judge import score

SETUPS = ["cheapest", "middle", "frontier", "rules", "router_v1", "router"]

def p95(xs):
    return sorted(xs)[math.ceil(0.95 * len(xs)) - 1]  # nearest-rank

def summarise(rows, runs):
    lines = ["| Setup | Requests | Cost, Rs per 1,000 | p95 latency, s | Median, s | Quality | Quality, hard only | Fallbacks | Failed | Unscored |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    mean = lambda xs: f"{st.mean(xs):.1%}" if xs else "n/a"
    for s in SETUPS:
        r = [x for x in rows if x["setup"] == s]
        if not r: continue
        lat, q = [x["latency_s"] for x in r], [x for x in r if x["quality"] is not None]
        lines.append(f"| {s} | {len(r)} | {1000 * st.mean(x['cost_rs'] for x in r):.2f} | {p95(lat):.2f} | {st.median(lat):.2f} "
                     f"| {mean([x['quality'] for x in q])} | {mean([x['quality'] for x in q if x['level'] == 'hard'])} "
                     f"| {sum(x['fallback'] for x in r)} | {sum(bool(x['error']) and not x['quality'] for x in r)} | {len(r) - len(q)} |")
    lines.append("")
    for s in ("router_v1", "router"):
        routed = [x for x in rows if x["setup"] == s]
        if routed:
            checked = [x for x in routed if x["router"]["latency_s"] > 0]
            lines.append(f"{s}: Prism checked {len(checked)} of {len(routed)} requests"
                         + (f" (median {st.median(x['router']['latency_s'] for x in checked):.3f}s each)" if checked else "")
                         + f" and was {sum(x['router']['cost_rs'] for x in routed) / sum(x['cost_rs'] for x in routed):.1%} of the total cost.  ")
    lines += [f"Judge cost (not in the table): Rs {sum(x['judge_cost_rs'] for x in rows):.2f}. Runs: {runs}. "
              "p95 on this few prompts is indicative only."]
    return "\n".join(lines)

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--split", choices=["tuning", "stress", "heldout", "heldout_v2"], required=True)
    a.add_argument("--limit", type=int)
    a.add_argument("--runs", type=int, default=1)
    a.add_argument("--setups", nargs="+", choices=SETUPS, default=SETUPS)
    a.add_argument("--workers", type=int, default=8)
    a = a.parse_args()
    api_key()
    items = [json.loads(l) for l in (HERE / f"data/{a.split}.jsonl").read_text(encoding="utf-8").splitlines()]
    if a.limit:  # spread across easy, medium and hard
        items = items[::max(1, len(items) // a.limit)][:a.limit]
    jobs = [(run, i, s) for run in range(1, a.runs + 1) for i in items for s in a.setups]
    random.Random(1).shuffle(jobs)  # so no setup gets all the quiet or busy minutes

    name = f"{a.split}_{time.strftime('%Y%m%d_%H%M%S')}" + ("_smoke" if a.limit else "")
    log = (HERE / f"results/{name}.jsonl").open("w", encoding="utf-8")
    def one(job):
        run, item, setup = job
        r = answer(item["prompt"], setup, item.get("job", item["task"]))
        q, note, jc = score(item, r)
        return {"run": run, "id": item["id"], "level": item["level"], "lang": item["lang"], "task": item["task"],
                **r, "quality": q, "quality_note": note, "judge_cost_rs": jc}
    rows = []
    with ThreadPoolExecutor(a.workers) as pool:
        for row in pool.map(one, jobs):
            rows.append(row)
            log.write(json.dumps(row, ensure_ascii=False) + "\n"); log.flush()
    log.close()
    table = summarise(rows, a.runs)
    (HERE / f"results/{name}.md").write_text(table + "\n", encoding="utf-8")
    print(table, f"\nTotal spent: Rs {sum(r['cost_rs'] + r['judge_cost_rs'] for r in rows):.2f}. Log: results/{name}.jsonl")

if __name__ == "__main__":
    main()
