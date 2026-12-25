"""Rescore the saved V2 run and replay V3 from paired baseline calls, entirely offline."""
import json
from statistics import mean
from unittest.mock import patch

import judge
import router
from run_eval import p95

SOURCE = router.HERE / "results/heldout_v2_20261224_200931.jsonl"
TARGET = router.HERE / "results/replay_v3.md"


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def replay():
    items = {i["id"]: i for i in read_rows(router.HERE / "data/heldout_v2.jsonl")}
    rows = read_rows(SOURCE)
    cache = {(r["id"], r["run"], r["route"]): r for r in rows
             if r["setup"] in ("cheapest", "middle", "frontier")}

    # The real router decides when to fall back. Each attempt gets its own saved reply.
    def cached_call(model, prompt):
        r = cache[item["id"], run, model]
        return {**r["calls"][0], "text": r["text"]}

    with patch.object(router, "post", side_effect=AssertionError("Replay must stay offline")):
        with patch.object(router, "call_model", cached_call):
            for item in items.values():
                for run in (1, 2, 3):
                    answer = router.answer(item["prompt"], "router_v3", item["job"])
                    source = cache[item["id"], run, answer["final_model"]]
                    answer.pop("wall_s", None)  # No live request was timed.
                    answer["router"]["latency_s"] = 0.0
                    rows.append({**source, **answer, "judge_cost_rs": 0,
                                 "latency_s": sum(c["latency_s"] for c in answer["calls"])})
        for row in rows:
            item = items[row["id"]]
            row["original_quality"] = row["quality"] if row["setup"] != "router_v3" else None
            if item["check"] == "judge":
                row["format_ok"] = None  # Keep the saved grade, including old detector errors.
            else:
                row.update(judge.grade(item, row))
    return rows


def report(rows):
    lines = [
        "# Offline replay on the V2 development set", "",
        f"Run `python replay.py` to reproduce this comparison from [600 saved responses]({SOURCE.name}). "
        "Each setup covers 40 prompts repeated three times. V3 was designed after seeing these prompts.",
        "",
        "V3 uses the saved standalone answer for each selected model, matching prompt ID and run. "
        "The router controls fallback. Costs and service times sum the saved attempts and exclude local "
        "decision time. V1 and V2 retain their original calls, including Prism and fallbacks. "
        "This exercise made no API calls.", "",
        "| Setup | ₹ per 1,000 | p95 (s) | Original quality | Rescored | Hard | Without n17 | Format passed | Fallbacks |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for setup in ("cheapest", "middle", "frontier", "router_v1", "router", "router_v3"):
        group = [r for r in rows if r["setup"] == setup]
        original = "—" if setup == "router_v3" else f"{mean(r['original_quality'] for r in group):.1%}"
        formats = [r["format_ok"] for r in group if r["format_ok"] is not None]
        lines.append(
            f"| {setup} | {1000 * mean(r['cost_rs'] for r in group):.2f} | "
            f"{p95([r['latency_s'] for r in group]):.2f} | {original} | "
            f"{mean(r['quality'] for r in group):.1%} | "
            f"{mean(r['quality'] for r in group if r['level'] == 'hard'):.1%} | "
            f"{mean(r['quality'] for r in group if r['id'] != 'n17'):.1%} | "
            f"{sum(formats)}/{len(formats)} | {sum(r['fallback'] for r in group)} |")
    pilot = [r for r in rows if r["task"] in ("classification", "summary")]
    lines += [
        "", "Here `middle` means Flash and `router` means V2. Hard covers six distinct prompts. "
        "The new scorer checks labels, amounts, JSON and expected refusals. Format is measured separately "
        "for labels, amounts and JSON. Open answers retain their saved scores.",
        "", "For example, all three V2 responses to n37 state a refund of ₹4,830 before revising it to "
        "₹4,320. The old scorer accepted either the first or last amount. The new scorer requires a "
        "single amount.",
        "", "The old detector treated the 105B translation on n17 as a refusal. Its saved score remains zero "
        "because no independent grade exists. V1 and V2 paid for a second answer. The sensitivity column "
        "excludes all three n17 runs from every setup.", "",
        "## Complaint classification and summaries", "",
        "This proposed pilot covers 13 prompts repeated three times. V3 picks Flash on every one, "
        "so its replay reuses exactly the same responses as Flash.", "",
        "| Setup | ₹ per 1,000 | Rescored |",
        "|---|---:|---:|",
    ]
    for setup in ("middle", "router", "router_v3"):
        group = [r for r in pilot if r["setup"] == setup]
        lines.append(f"| {setup} | {1000 * mean(r['cost_rs'] for r in group):.2f} | "
                     f"{mean(r['quality'] for r in group):.1%} |")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    TARGET.write_text(report(replay()), encoding="utf-8")
    print(f"Wrote {TARGET.name}")
