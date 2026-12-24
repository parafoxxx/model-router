"""Part 2: monthly bill for 50M input + 10M output tokens, using the split measured in a held-out run.
  python economics.py results/heldout_v2_XXXX.jsonl [router_v1]
In the first run's log (heldout_...), "router" means version 1."""
import json, sys
from router import CFG, CHEAP, MIDDLE, TOP

IN_M, OUT_M = 50, 10
rows = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
NAME = sys.argv[2] if len(sys.argv) > 2 else "router"
rows = [r for r in rows if r["setup"] == NAME]
calls = [c for r in rows for c in r["calls"]]  # includes failed first attempts
used_in = sum(c["tokens_in"] for r in rows for c in r["calls"][-1:])  # tokens of the answer the customer got
used_out = sum(c["tokens_out"] for r in rows for c in r["calls"][-1:])
# Share of tokens per model. Adds to slightly over 100% when fallbacks paid for a second call.
share = {m: (sum(c["tokens_in"] for c in calls if c["model"] == m) / used_in,
             sum(c["tokens_out"] for c in calls if c["model"] == m) / used_out) for m in CFG["ladder"]}
prism_ratio = sum(r["router"]["tokens_in"] for r in rows) / used_in  # Prism tokens per input token

def monthly(cheap_multiplier=1.0):
    price = {m: (CFG["models"][m]["in"], CFG["models"][m]["out"]) for m in CFG["ladder"]}
    price[CHEAP] = tuple(p * cheap_multiplier for p in price[CHEAP])
    flat = {m: IN_M * price[m][0] + OUT_M * price[m][1] for m in CFG["ladder"]}
    prism = IN_M * prism_ratio * CFG["models"]["sarvam-prism"]["in"]
    routed = prism + sum(IN_M * share[m][0] * price[m][0] + OUT_M * share[m][1] * price[m][1] for m in CFG["ladder"])
    return flat, routed, prism

flat, routed, prism = monthly()
print("| Setup | Rs a month |\n|---|---|")
print(f"| Always cheapest ({CHEAP}) | {flat[CHEAP]:,.0f} |\n| Always middle ({MIDDLE}) | {flat[MIDDLE]:,.0f} |\n| Always frontier ({TOP}) | {flat[TOP]:,.0f} |")
print(f"| Router (including Rs {prism:,.0f} for Prism) | {routed:,.0f} |\n| **Saved against frontier** | **{1 - routed / flat[TOP]:.1%}** |")
print("\nMeasured token share (input / output): " + ", ".join(f"{m} {i:.0%} / {o:.0%}" for m, (i, o) in share.items()))
print(f"Prism reads {prism_ratio:.2f} tokens per input token (it is higher when prompts are short).")
print("\nIf the 105B introductory price rises:\n| 105B price | Always 105B | Router | Saved against frontier |\n|---|---|---|---|")
for k in (1, 1.5, 2, 3):
    f, r, _ = monthly(k)
    print(f"| x{k} | {f[CHEAP]:,.0f} | {r:,.0f} | {1 - r / f[TOP]:.1%} |")
print(f"\n105B stops being the cheapest above x{flat[MIDDLE] / flat[CHEAP]:.2f} its current price.")
