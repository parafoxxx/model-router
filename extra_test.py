"""Run the 12 extra questions through all six setups, three times each: python extra_test.py
Uses the same router, grading and summary as run_eval.py, which stays unchanged because its hash is part of the final test record."""
import hashlib, json, random, time
from concurrent.futures import ThreadPoolExecutor
from judge import grade
from router import HERE, answer, api_key
from run_eval import DEFAULTS, summarise

RUNS = 3


def one(job):
    run, item, setup = job
    r = answer(item["prompt"], setup, item["job"])
    keep = {k: item[k] for k in ("id", "level", "lang", "task", "job", "critical", "mistagged")}
    return {"run": run, **keep, **r, **grade(item, r)}


def main():
    api_key()
    items = [json.loads(l) for l in (HERE / "data/heldout_v4.jsonl").read_text(encoding="utf-8").splitlines()]
    jobs = [(run, i, s) for run in range(1, RUNS + 1) for i in items for s in DEFAULTS]
    random.Random(1).shuffle(jobs)
    name = f"heldout_v4_{time.strftime('%Y%m%d_%H%M%S')}"
    files = ["config.json", "router.py", "judge.py", "data/heldout_v4.jsonl"]
    hashes = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in files}
    (HERE / f"results/{name}.manifest.json").write_text(json.dumps({"runs": RUNS, "sha256": hashes}, indent=2), encoding="utf-8")
    print(f"Starting {len(jobs)} requests. Log: results/{name}.jsonl", flush=True)
    rows = []
    with (HERE / f"results/{name}.jsonl").open("x", encoding="utf-8") as log, ThreadPoolExecutor(8) as pool:
        for row in pool.map(one, jobs):
            rows.append(row)
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
    table = summarise(rows, RUNS)
    (HERE / f"results/{name}.md").write_text(table + "\n", encoding="utf-8")
    print(table, f"\nTotal spent: Rs {sum(r['cost_rs'] + r['judge_cost_rs'] for r in rows):.2f}")


if __name__ == "__main__":
    main()
