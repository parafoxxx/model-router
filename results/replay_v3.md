# Offline replay on the V2 development set

Run `python replay.py` to reproduce this comparison from [600 saved responses](heldout_v2_20261224_200931.jsonl). Each setup covers 40 prompts repeated three times. V3 was designed after seeing these prompts.

V3 uses the saved standalone answer for each selected model, matching prompt ID and run. The router controls fallback. Costs and service times sum the saved attempts and exclude local decision time. V1 and V2 retain their original calls, including Prism and fallbacks. This exercise made no API calls.

| Setup | ₹ per 1,000 | p95 (s) | Original quality | Rescored | Hard | Without n17 | Format passed | Fallbacks |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cheapest | 2.37 | 0.92 | 88.5% | 83.5% | 33.3% | 85.7% | 41/66 | 0 |
| middle | 4.96 | 1.24 | 95.6% | 89.7% | 55.6% | 89.5% | 42/66 | 0 |
| frontier | 103.92 | 3.37 | 95.0% | 90.0% | 36.1% | 89.7% | 40/66 | 0 |
| router_v1 | 5.10 | 1.41 | 96.9% | 89.4% | 50.0% | 89.1% | 45/66 | 3 |
| router | 4.23 | 1.28 | 96.9% | 89.4% | 50.0% | 89.1% | 42/66 | 3 |
| router_v3 | 4.34 | 1.24 | — | 89.0% | 55.6% | 91.2% | 42/66 | 0 |

Here `middle` means Flash and `router` means V2. Hard covers six distinct prompts. The new scorer checks labels, amounts, JSON and expected refusals. Format is measured separately for labels, amounts and JSON. Open answers retain their saved scores.

For example, all three V2 responses to n37 state a refund of ₹4,830 before revising it to ₹4,320. The old scorer accepted either the first or last amount. The new scorer requires a single amount.

The old detector treated the 105B translation on n17 as a refusal. Its saved score remains zero because no independent grade exists. V1 and V2 paid for a second answer. The sensitivity column excludes all three n17 runs from every setup.

## Complaint classification and summaries

This proposed pilot covers 13 prompts repeated three times. V3 picks Flash on every one, so its replay reuses exactly the same responses as Flash.

| Setup | ₹ per 1,000 | Rescored |
|---|---:|---:|
| middle | 3.96 | 100.0% |
| router | 3.29 | 94.9% |
| router_v3 | 3.96 | 100.0% |
