"""Calculation test: does asking for a fixed format help? Run `python calc_test.py`. The router is not changed."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from judge import field_matches, grade, parse_object
from router import HERE, answer
from run_eval import p95

RUNS = 3
PLAIN, FIXED = "Reply with only the final amount.", 'Reply with one JSON object only, like {"amount": 0}, holding the final amount.'
WAYS = {"Flash, plain number": ("middle", PLAIN), "Flash, fixed format": ("middle", FIXED), "GLM 5.3, fixed format": ("frontier", FIXED)}


def run_one(task):
    run, way, item = task
    setup, ending = WAYS[way]
    r = answer(f"{item['prompt']}\n\n{ending}", setup)
    if ending == PLAIN:
        usable = grade({"check": "number", "expected": item["expected"]}, r)["quality"] == 1  # Same strict rule as the main test
        fits = None
    else:
        try:
            got = parse_object(r["text"])[0]
            fits = not r["error"] and set(got) == {"amount"}
            usable = fits and field_matches(got["amount"], item["expected"])
        except ValueError:
            fits = usable = False
    return {"id": item["id"], "run": run, "way": way, "expected": item["expected"], "usable_and_right": usable, "fits_format": fits, **r}


def main():
    items = [json.loads(x) for x in (HERE / "data/calculations.jsonl").read_text(encoding="utf-8").splitlines()]
    with ThreadPoolExecutor(16) as pool:
        rows = list(pool.map(run_one, [(n, w, i) for n in range(1, RUNS + 1) for i in items for w in WAYS]))
    out = HERE / f"results/calculations_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{out.name}\n| Way | Right and usable | Rs per 1,000 | p95 (s) | Errors |\n|---|---|---|---|---|")
    for w in WAYS:
        g = [r for r in rows if r["way"] == w]
        print(f"| {w} | {sum(r['usable_and_right'] for r in g)}/{len(g)} | {1000 * mean(r['cost_rs'] for r in g):.2f} "
              f"| {p95([r['latency_s'] for r in g]):.2f} | {sum(bool(r['error']) for r in g)} |")
    print(f"Total cost Rs {sum(r['cost_rs'] for r in rows):.2f}\n\nNot right or not usable:")
    for r in rows:
        if not r["usable_and_right"]:
            print(r["id"], r["run"], r["way"], "| expected", r["expected"], "|", r["error"], "|", repr(r["text"][:110]), "...", repr(r["text"][-60:]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
