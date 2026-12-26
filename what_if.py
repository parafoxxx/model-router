"""What if the routing rule were different? Reuses saved answers from the three tests, so it makes no API calls.
For each request, look up the model the new rule would pick and take that model's saved answer from the same run."""
import json, sys
from collections import Counter
from statistics import mean
import judge
from router import CFG, HERE

TESTS = [("Test 1", "heldout", "heldout_20261224_195517", "router"),  # "router" was version 1 in this log
         ("Test 2", "heldout_v2", "heldout_v2_20261224_200931", "router_v1"),
         ("Test 3", "heldout_v3", "heldout_v3_20261225_030630", "router_v1")]
THREE_WAY = {"simple": "cheapest", "medium": "middle", "hard": "frontier"}


def lines(path):
    return [json.loads(x) for x in (HERE / path).read_text(encoding="utf-8").splitlines()]


def by_tag(job):
    return "cheapest" if job in CFG["jobs"]["cheap"] else "middle" if job in CFG["jobs"]["middle"] else None


def no_tags(job, prism):  # Version 2's rule for untagged requests, applied to everything
    t = CFG["thresholds"]
    easy = prism["difficulty"] == "simple" and prism["confidence"] >= t["min_confidence"] and prism["risk"] < t["high_risk"]
    return ("cheapest" if easy else "middle"), True


def three_way(job, prism):  # Tag first. Otherwise simple -> 105B, medium -> Flash, hard -> GLM 5.3
    return (by_tag(job), False) if by_tag(job) else (THREE_WAY[prism["difficulty"]], True)


def main():
    print("| Test | Rule | Quality | Rs per 1,000 | Rs a month | Requests per setup |\n|---|---|---|---|---|---|")
    hard = Counter()
    for name, data, log, prism_setup in TESTS:
        items, rows = {i["id"]: i for i in lines(f"data/{data}.jsonl")}, lines(f"results/{log}.jsonl")
        for r in rows:  # Apply the same strict scoring to the older logs
            if items[r["id"]]["check"] != "judge":
                r.update(judge.grade(items[r["id"]], r))
        saved = {(r["setup"], r["id"], r["run"]): r for r in rows}
        rated = [r for r in rows if r["setup"] == prism_setup]  # Prism rated every one of these
        rules = {"Always Flash": lambda j, p: ("middle", False), "Always GLM 5.3": lambda j, p: ("frontier", False),
                 "V2, no tags": no_tags, "Three-way": three_way}
        for rule, pick in rules.items():
            used, prism_cost, prism_tokens = [], 0, 0
            for r in rated:
                setup, checked = pick(items[r["id"]].get("job"), r["router"])
                used.append(saved[setup, r["id"], r["run"]])
                prism_cost += checked * r["router"]["cost_rs"]
                prism_tokens += checked * r["router"]["tokens_in"]
            cost = 1000 * (sum(u["cost_rs"] for u in used) + prism_cost) / len(used)
            tin, tout = sum(u["tokens_in"] for u in used), sum(u["tokens_out"] for u in used)
            price = lambda u, k: CFG["models"][u["final_model"]][k]
            month = (50 * (sum(u["tokens_in"] * price(u, "in") for u in used) + 4 * prism_tokens) / tin
                     + 10 * sum(u["tokens_out"] * price(u, "out") for u in used) / tout)
            print(f"| {name} | {rule} | {mean(u['quality'] for u in used):.1%} | {cost:.2f} | {month:,.0f} "
                  f"| {dict(Counter(u['setup'] for u in used))} |")
        for r in rated:
            hard["true " + r["level"]] += 1
            hard[f"true {r['level']}, rated {r['router']['difficulty']}"] += 1
            if r["router"]["difficulty"] == "hard":
                hard["rated hard"] += 1
                for s in ("middle", "frontier"):
                    hard[s + " points"] += saved[s, r["id"], r["run"]]["quality"]
                    hard[s + " cost"] += saved[s, r["id"], r["run"]]["cost_rs"]
    n = hard["rated hard"]
    print(f"\nOn the {n} answers Prism rated hard: Flash {hard['middle points'] / n:.1%} at Rs {1000 * hard['middle cost'] / n:.0f} per 1,000, "
          f"GLM 5.3 {hard['frontier points'] / n:.1%} at Rs {1000 * hard['frontier cost'] / n:.0f}.")
    print("Prism ratings:", {k: v for k, v in sorted(hard.items()) if k.startswith("true")})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
