"""Offline comparison for a complete live V3 run. Usage: python compare.py results/<run>.jsonl"""
import hashlib
import json
from pathlib import Path
import random
import statistics as st
import sys

from economics import monthly
from router import HERE, CHEAP, MIDDLE
from run_eval import DEFAULTS


def verified_groups(path):
    """Compare only complete paired runs. Allow line-ending conversion on checkout."""
    settings = json.loads(path.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if settings["split"] != "heldout_v3" or settings["limit"] or set(settings["setups"]) != set(DEFAULTS):
        raise ValueError("Expected a full heldout_v3 run with the six default setups.")
    for filename, digest in settings["sha256"].items():
        if filename == "router.py":
            continue  # After this run its default version changed (V3 to V2) and combined tags were added. This script reads saved answers.
        content = (HERE / filename).read_bytes().replace(b"\r\n", b"\n")
        if digest not in {hashlib.sha256(content.replace(b"\n", eol)).hexdigest() for eol in (b"\n", b"\r\n")}:
            raise ValueError(f"{filename} differs from the tested version.")
    items = [json.loads(line) for line in (HERE / "data/heldout_v3.jsonl").read_text(encoding="utf-8").splitlines()]
    keys = {(i["id"], run) for i in items for run in range(1, settings["runs"] + 1)}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    groups = {s: [x for x in rows if x["setup"] == s] for s in DEFAULTS}
    for setup, group in groups.items():
        if len(group) != len(keys) or {(x["id"], x["run"]) for x in group} != keys:
            raise ValueError(f"Missing or duplicate requests in {setup}.")
        if any(x["quality"] is None for x in group):
            raise ValueError(f"Missing grades in {setup}. Inspect the run before comparing.")
    return groups


def interval(a, b):
    """Sample prompt IDs with replacement. All runs of a prompt stay together."""
    ids = sorted({x["id"] for x in a})
    def totals(group, field):
        return [sum(x[field] for x in group if x["id"] == i) for i in ids]
    cost_a, cost_b = totals(a, "cost_rs"), totals(b, "cost_rs")
    diff = [x - y for x, y in zip(totals(a, "quality"), totals(b, "quality"))]
    savings, quality = [], []
    rng = random.Random(42)
    for _ in range(10000):
        sample = rng.choices(range(len(ids)), k=len(ids))
        savings.append(1 - sum(cost_a[i] for i in sample) / sum(cost_b[i] for i in sample))
        quality.append(100 * sum(diff[i] for i in sample) / len(a))
    savings.sort()
    quality.sort()
    return f"{savings[249]:.1%} to {savings[9749]:.1%}", f"{quality[249]:+.1f} to {quality[9749]:+.1f}"


def report(groups):
    def cost(g):
        return 1000 * st.mean(x["cost_rs"] for x in g)
    def quality(g):
        return st.mean(x["quality"] for x in g)
    flash, v3 = groups["middle"], groups["router_v3"]
    lines = [
        "# V3 comparison on the fresh holdout", "",
        "All three runs of each prompt stay together in 10,000 paired bootstrap samples (seed 42). "
        "The ranges are the 2.5th to 97.5th percentiles for this synthetic mix. "
        "Positive savings mean a lower bill. Quality changes are percentage points.", "",
        "| Policy | Monthly Rs at fixed volumes | Saving per request vs Flash | Range | Quality change vs Flash | Range |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for s in ("router_v1", "router_v2", "router_v3"):
        group = groups[s]
        ci_cost, ci_quality = interval(group, flash)
        lines.append(f"| {s} | {monthly(group)[1]:,.2f} | {1-cost(group)/cost(flash):.1%} | {ci_cost} "
                     f"| {100*(quality(group)-quality(flash)):+.1f} | {ci_quality} |")
    lines += ["", "## Where V3 changes the model", "",
              "Each slice uses the same prompt IDs on both sides. Slices can overlap. "
              "When both sides call Flash, differences reflect repeated calls and grading variability.", "",
              "| Slice | Prompts | V3 Rs/1k | Flash Rs/1k | V3 quality | Flash quality |",
              "|---|---:|---:|---:|---:|---:|"]
    for label, test in (
        ("All", lambda x: True),
        ("V3 selects 105B", lambda x: x["route"] == CHEAP),
        ("V3 selects Flash", lambda x: x["route"] == MIDDLE),
        ("Summaries and classification", lambda x: x["task"] in ("summary", "classification")),
        ("Sentiment and translation (exploratory)", lambda x: x["task"] in ("sentiment", "translation")),
        ("Missing tag", lambda x: not x["job"]),
        ("Incorrect tag", lambda x: x["mistagged"]),
        ("Critical", lambda x: x["critical"]),
        ("Hindi", lambda x: x["lang"] == "hindi"),
        ("Hinglish", lambda x: x["lang"] == "hinglish"),
        ("English", lambda x: x["lang"] == "english"),
    ):
        ids = {x["id"] for x in v3 if test(x)}
        if not ids:
            continue
        a, b = ([x for x in g if x["id"] in ids] for g in (v3, flash))
        lines.append(f"| {label} | {len(ids)} | {cost(a):.2f} | {cost(b):.2f} | {quality(a):.1%} | {quality(b):.1%} |")
    changed = {(x["id"], x["run"]): x for x in v3 if x["route"] == CHEAP}
    paired = [changed.get((x["id"], x["run"]), x) for x in flash]
    lines += ["", "**Sensitivity to model variation.** Reuse the standalone Flash output whenever V3 also chose Flash. "
              f"Keep the {len(changed)} actual V3 requests where it chose 105B. "
              f"That paired replay costs Rs {cost(paired):.2f} per 1,000 requests "
              f"({1-cost(paired)/cost(flash):.1%} saving vs Flash) with {quality(paired):.1%} quality. "
              "It isolates the effect of switching models on these prompts. It is an offline estimate."]
    return "\n".join(lines)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    output = report(verified_groups(path))
    path.with_suffix(".comparison.md").write_text(output + "\n", encoding="utf-8")
    print(output)
