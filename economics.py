"""Fixed monthly volume at config prices. Example: python economics.py results/heldout_v3_...jsonl [router_v3]"""
import json
import sys
from router import CFG, CHEAP, MIDDLE, TOP

IN_M, OUT_M = 50, 10


def token_mix(rows):
    """Use final calls as the customer's volume and add the cost of all earlier attempts."""
    calls = [c for row in rows for c in row["calls"]]
    final = [row["calls"][-1] for row in rows]
    used_in = sum(c["tokens_in"] for c in final)
    used_out = sum(c["tokens_out"] for c in final)
    if not used_in or not used_out:
        raise ValueError("Need a completed run with measured input and output tokens.")
    share = {m: (sum(c["tokens_in"] for c in calls if c["model"] == m) / used_in,
                 sum(c["tokens_out"] for c in calls if c["model"] == m) / used_out)
             for m in CFG["ladder"]}
    prism_ratio = sum(row["router"]["tokens_in"] for row in rows) / used_in
    return share, prism_ratio


def monthly(rows, cheap_multiplier=1.0):
    share, prism_ratio = token_mix(rows)
    price = {m: (CFG["models"][m]["in"], CFG["models"][m]["out"]) for m in CFG["ladder"]}
    price[CHEAP] = tuple(p * cheap_multiplier for p in price[CHEAP])
    flat = {m: IN_M * i + OUT_M * o for m, (i, o) in price.items()}
    prism = IN_M * prism_ratio * CFG["models"]["sarvam-prism"]["in"]
    routed = prism + sum(IN_M * share[m][0] * i + OUT_M * share[m][1] * o for m, (i, o) in price.items())
    return flat, routed, prism


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit("Usage: python economics.py results/<log>.jsonl [setup]")
    with open(sys.argv[1], encoding="utf-8") as log:
        rows = [json.loads(line) for line in log]
    available = {r["setup"] for r in rows}
    name = next((s for s in ("router_v2", "router", "router_v3", "router_v1") if s in available), None)
    if len(sys.argv) == 3:
        name = sys.argv[2]
    if name not in available:
        raise SystemExit(f"Select a setup in this file: {', '.join(sorted(available))}")
    selected = [r for r in rows if r["setup"] == name]
    flat, routed, prism = monthly(selected)
    print("| Setup | Rs a month |\n|---|---:|")
    for model in (CHEAP, MIDDLE, TOP):
        print(f"| Always {model} | {flat[model]:,.2f} |")
    print(f"| {name} (including Rs {prism:,.2f} for Prism) | {routed:,.2f} |")
    for model in (TOP, MIDDLE):
        print(f"| Saving against {model} | {1 - routed / flat[model]:.1%} |")
    share, prism_ratio = token_mix(selected)
    print("\nMeasured token share (input / output): " + ", ".join(f"{m} {i:.1%} / {o:.1%}" for m, (i, o) in share.items()))
    print(f"Prism reads {prism_ratio:.2f} tokens per input token.")
    print("\nIf 105B prices rise and routes stay fixed:\n| 105B price | Always 105B | Router | Saving vs Flash |\n|---|---:|---:|---:|")
    for k in (1, 1.5, 2, 3):
        f, r, _ = monthly(selected, k)
        print(f"| x{k} | {f[CHEAP]:,.2f} | {r:,.2f} | {1 - r / f[MIDDLE]:.1%} |")


if __name__ == "__main__":
    main()
