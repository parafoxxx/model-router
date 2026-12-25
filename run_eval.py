"""Run the test prompts through every setup, log each request, and write a summary table.
  python run_eval.py --split tuning --limit 3     small smoke test
  python run_eval.py --split heldout_v3 --runs 3     all three policies and three fixed models"""
import argparse, hashlib, json, math, random, statistics as st, time
from concurrent.futures import ThreadPoolExecutor
from router import HERE, answer, api_key, ROUTERS, BASELINES
from judge import grade

SETUPS = [*BASELINES, *ROUTERS]
DEFAULTS = [*BASELINES, "router_v1", "router_v2", "router_v3"]

def p95(xs):
    return sorted(xs)[math.ceil(0.95 * len(xs)) - 1]  # nearest-rank

def summarise(rows, runs):
    lines = ["| Setup | Requests | Rs per 1,000 | p95 service (s) | p95 wall (s) | Quality | Hard | Format passed | Fallbacks | Failed | Unscored |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    mean = lambda xs: f"{st.mean(xs):.1%}" if xs else "n/a"
    for s in SETUPS:
        r = [x for x in rows if x["setup"] == s]
        if not r: continue
        lat, q = [x["latency_s"] for x in r], [x for x in r if x["quality"] is not None]
        formats = [x['format_ok'] for x in r if x.get('format_ok') is not None]
        wall = [x["wall_s"] for x in r if "wall_s" in x]
        wall_p95 = f"{p95(wall):.2f}" if wall else "n/a"
        lines.append(f"| {s} | {len(r)} | {1000 * st.mean(x['cost_rs'] for x in r):.2f} | {p95(lat):.2f} | {wall_p95} "
                     f"| {mean([x['quality'] for x in q])} | {mean([x['quality'] for x in q if x['level'] == 'hard'])} "
                     f"| {sum(formats)}/{len(formats)} | {sum(x['fallback'] for x in r)} | {sum(bool(x['error']) and not x['quality'] for x in r)} | {len(r) - len(q)} |")
    lines += ["", "Service time includes checks, HTTP retries, backoff and fallback. Wall time also includes local rate limiting. "
              "Both exclude grading. Failed counts request errors except correct refusals. Format checks cover amounts, JSON and labels.", ""]
    if any(x.get("critical") for x in rows):
        lines += ["| Setup | Critical items below full credit | Mistagged quality | Untagged quality | Summaries + classification | Sent for review |",
                  "|---|---:|---:|---:|---:|---:|"]
        for s in SETUPS:
            r = [x for x in rows if x["setup"] == s]
            if not r: continue
            q = [x for x in r if x["quality"] is not None]
            critical = [x for x in q if x["critical"]]
            lines.append(f"| {s} | {sum(x['quality'] < 1 for x in critical)}/{len(critical)} "
                         f"| {mean([x['quality'] for x in q if x['mistagged']])} "
                         f"| {mean([x['quality'] for x in q if not x['job']])} "
                         f"| {mean([x['quality'] for x in q if x['task'] in ('summary', 'classification')])} "
                         f"| {sum(x['needs_human'] for x in r)} |")
        lines += ["", "Critical items below full credit warrant inspection. They include formatting and partial-credit losses. "
                  "Review counts are flags, including unverified refusals. No human review cost is modeled.", ""]
    for s in ROUTERS:
        routed = [x for x in rows if x["setup"] == s]
        if routed:
            checked = [x for x in routed if x["router"].get("prism_checked", x["router"]["tokens_in"] > 0)]
            total = sum(x["cost_rs"] for x in routed)
            share = sum(x["router"]["cost_rs"] for x in routed) / total if total else 0
            lines.append(f"{s}: Prism checked {len(checked)} of {len(routed)} requests"
                         + (f" (median {st.median(x['router']['latency_s'] for x in checked):.3f}s each)" if checked else "")
                         + f" and was {share:.1%} of the total cost.")
            lines.append("")
    lines += [f"Judge cost (not in the table): Rs {sum(x['judge_cost_rs'] for x in rows):.2f}. Runs: {runs}. "
              "p95 on this few prompts is indicative only."]
    return "\n".join(lines)

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--split", choices=["tuning", "stress", "heldout", "heldout_v2", "heldout_v3"], required=True)
    a.add_argument("--limit", type=int)
    a.add_argument("--runs", type=int, default=1)
    a.add_argument("--setups", nargs="+", choices=SETUPS, default=DEFAULTS)
    a.add_argument("--workers", type=int, default=8)
    a = a.parse_args()
    if min(a.runs, a.workers, 1 if a.limit is None else a.limit) < 1:
        raise SystemExit("Runs, workers and limit must be positive.")
    api_key()
    items = [json.loads(l) for l in (HERE / f"data/{a.split}.jsonl").read_text(encoding="utf-8").splitlines()]
    if a.limit:  # spread across easy, medium and hard
        items = items[::max(1, len(items) // a.limit)][:a.limit]
    jobs = [(run, i, s) for run in range(1, a.runs + 1) for i in items for s in a.setups]
    random.Random(1).shuffle(jobs)  # so no setup gets all the quiet or busy minutes

    name = f"{a.split}_{time.strftime('%Y%m%d_%H%M%S')}" + ("_smoke" if a.limit else "")
    # Snapshot the policy, evaluator and exact prompt file before the first live call.
    files = ["config.json", "router.py", "judge.py", "run_eval.py", f"data/{a.split}.jsonl"]
    hashes = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in files}
    manifest = {**vars(a), "shuffle_seed": 1, "sha256": hashes}
    with (HERE / f"results/{name}.manifest.json").open("x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Starting {len(jobs)} requests. Log: results/{name}.jsonl", flush=True)
    def one(job):
        run, item, setup = job
        tag = item.get("job", item["task"])
        r = answer(item["prompt"], setup, tag)
        return {"run": run, "id": item["id"], "level": item["level"], "lang": item["lang"], "task": item["task"],
                "job": tag, "critical": item.get("critical", False), "mistagged": item.get("mistagged", False),
                **r, **grade(item, r)}
    rows = []
    with (HERE / f"results/{name}.jsonl").open("x", encoding="utf-8") as log:
        pool = ThreadPoolExecutor(a.workers)
        try:
            for row in pool.map(one, jobs):
                rows.append(row)
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.flush()
                if len(rows) % 60 == 0:
                    print(f"{len(rows)}/{len(jobs)} requests logged", flush=True)
                if len(rows) == min(8, len(jobs)) and all(x["error"] == "network_error" for x in rows):
                    raise SystemExit("No network connectivity. Stopping before reporting invalid scores.")
        finally:
            pool.shutdown(cancel_futures=True)
    table = summarise(rows, a.runs)
    (HERE / f"results/{name}.md").write_text(table + "\n", encoding="utf-8")
    print(table, f"\nTotal spent: Rs {sum(r['cost_rs'] + r['judge_cost_rs'] for r in rows):.2f}. Log: results/{name}.jsonl")

if __name__ == "__main__":
    main()
