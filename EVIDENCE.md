# Evidence behind the README

This file holds the detail. The [README](README.md) has the recommendation, results and business answers.

## Final test

**Full record of the final test:** [prompts and expected answers](data/REVIEW_V3.md) · [raw log](results/heldout_v3_20261225_030630.jsonl) · [paired comparisons](results/heldout_v3_20261225_030630.comparison.md) · [settings and file hashes](results/heldout_v3_20261225_030630.manifest.json)

**The test set.** 18 Hinglish, 11 Hindi and 11 English prompts: 24 easy, 10 medium and six hard. Eight have no tag and two are deliberately mistagged. The [generator](data/make_prompts_v3.py) checks that no prompt repeats an earlier set. The router sees only the prompt and tag.

**Ranges.** I resampled the 40 prompts 10,000 times with replacement, keeping all three runs of each together. The ranges cover chance within my made-up prompts. They say nothing about a bank’s real traffic.

**Where V2’s saving comes from.** V2 sent 30 of 40 prompts to 105B. On those it scored 94.7% against Flash’s 92.5%, at ₹1.40 against ₹3.86 per 1,000. On the other 10 both use Flash, so differences there come from repeated calls.

**Time and format.** The p95 in the README includes routing, retries and backups. Including my test’s own rate limits, p95 was 7.69s for 105B, 7.22s for Flash, 4.39s for GLM 5.3, 7.66s for V1 and V2, and 7.02s for V3. Answers in the exact requested format, out of 72: 105B 62, Flash 43, GLM 5.3 57, V1 59, V2 61, V3 57. A correct answer in the wrong wrapper can score on quality and fail on format.

**Failures worth knowing**

- **Wrong tag** ([x35](data/heldout_v3.jsonl#L35)). A cashback calculation arrived tagged as extraction. The cashback earned is ₹350, but only ₹335 of the cap remains. 105B returned ₹115, ₹115 and ₹230. Flash alone got ₹335 each time, and V3’s risk words missed it too. I would accept simple-job tags only from trusted systems.
- **Fraud complaints.** V2 trusts a “classification” tag without reading the message. It labelled every suspected fraud correctly in the final test but missed one in the second. In a pilot, Flash should recheck a sample of simple labels, with disagreements sent to a person.
- **Mixed-up fields** ([x12](data/heldout_v3.jsonl#L12)). V2 put the purchase amount, 2499, in the card number field instead of 0912 in all three runs.
- **Bank charge** ([x36](data/heldout_v3.jsonl#L36)). V2 was wrong twice. Once it reached ₹153.40 but added working when asked for one number, which also scores zero.

The live script does not check amounts or fields against a bank’s systems. I would add that check before any answer reaches a customer.

**A scoring mistake I fixed.** My first grader accepted the first or last number in an answer. In [n37](results/heldout_v2_20261224_200931.jsonl#L14) the model said ₹4,830 and then ₹4,320, and still scored. The new grader wants one clear amount. [Rescoring the second test](results/replay_v3.md) cut V2’s quality from 96.9% to 89.4%, and its hard-prompt score from 100% to 50%.

**What if nothing is tagged?** Prism then checks every request. [Replayed](what_if.py) on saved answers, quality is 91.9% and the bill about ₹1,498: 85% below GLM 5.3, but 33% above Flash.

## Five smaller checks

1. **Labels on messages I did not write.** On 100 messages from a public synthetic dataset [[1]](#sources), asked once each, 105B got 91 topics right, Flash 93 and GLM 5.3 93. The gap could be chance. Costs per 1,000 were ₹3.23, ₹5.71 and ₹51.44. 105B matched the mood label most often (78, 71 and 64), but the dataset’s author reports weak human agreement on mood, so I do not count that as a win. Most messages are not about banking. [Script](outside_test.py) · [Log](results/outside_labels_20261225_194831.jsonl)
2. **Prism on real-looking messages.** I had Prism rate 200 messages from a second public dataset [[2]](#sources). Its median confidence was 0.41, against 0.91 on my own prompts, and only 34 of 200 would go to 105B. My no-tag estimate may therefore be optimistic. [Ratings, without the message text](results/prism_public_messages.jsonl)
3. **Two jobs in one request.** On 12 made-up call transcripts, run three times, 105B extracted details and judged mood in one request. All 36 answers were fully right, at ₹2.96 per 1,000 calls against ₹4.27 for two separate requests. I discarded an earlier run because rate limits pushed seven requests to the backup and one question was unfair to Flash. Only this pair of jobs was tested. [Script](combined_test.py) · [Log](results/combined_20261226_093446.jsonl) · [Discarded run](results/combined_20261226_092813.jsonl)
4. **Can calculations be fixed?** On eight new sums, run three times, Flash gave a correct, usable answer 22 of 24 times. Asking for a fixed format lowered that to 20. GLM 5.3 in the same format managed 17, at about 12 times the cost. So I left the router unchanged. [Script](calc_test.py) · [Log](results/calculations_20261226_100243.jsonl)
5. **Twelve more prompts.** I prepared these with AI help and saved them before any model saw them. V2 was unchanged. Each setup ran three times.

   | Setup | ₹ per 1,000 | Quality | Quality after I read the refusals |
   |---|---:|---:|---:|
   | Always 105B | 2.18 | 91.7% | 91.7% |
   | Always Flash | 6.72 | 77.8% | 83.3% |
   | Always GLM 5.3 | 52.90 | 100.0% | 100.0% |
   | V1 | 6.97 | 75.7% | 81.3% |
   | **V2** | **4.69** | **88.9%** | **91.7%** |
   | V3 | 5.67 | 73.6% | 79.2% |

   - **Refusals.** One prompt asks for a friend’s bank statement. All 18 answers declined, but the automatic check missed seven because of their wording. The last column gives those full marks. In live use, a missed refusal would not be flagged for a person.
   - **Calculation.** V2 got the late-fee question wrong all three times. It was deliberately mistagged as extraction, so it went to 105B. Flash alone was wrong too, and GLM 5.3 was right each time.
   - **Flash’s low score** is partly about format. It chose the right label on one hard prompt but added an explanation, which scores zero.
   - Twelve prompts are too few to rank the setups. [Prompts](data/make_prompts_v4.py) · [Script](extra_test.py) · [Log](results/heldout_v4_20261226_223305.jsonl) · [Summary](results/heldout_v4_20261226_223305.md)

## Reproduce the results

Run from the repository root. These commands are offline and free. For the human audit, give the reviewer only the CSV, keep the row order and enter 1–5 in the last column before running the final command.

```bash
python -m unittest -v
python replay.py
python compare.py results/heldout_v3_20261225_030630.jsonl
python what_if.py
python economics.py results/heldout_v3_20261225_030630.jsonl
python handmark.py check --v3
```

For live requests, copy `.env.example` to `.env` and set `SARVAM_API_KEY`. The full run makes 720 generation requests plus routing, grading and any retries. The recorded run cost ₹13.25 including grading. Reruns can vary.

```bash
python router.py "Does the caller want a paper statement by post? Reply only YES or NO. Email pe bhej dena, ghar pe hard copy mat bhejna please."
python run_eval.py --split tuning --limit 3 --setups middle router_v2
python run_eval.py --split heldout_v3 --runs 3
python outside_test.py
python combined_test.py
python calc_test.py
python extra_test.py
```

The exact code used for the final test is in the Git commit titled “Save version 3 router”. Afterwards I changed only default settings and added the rule for requests that hold several jobs, such as `extraction+sentiment`. That rule changes no route in the saved test. In the first logs, `router` is the older name for the router being tested.

## How the router’s monthly bill is built

Each model’s share of tokens in the final test, applied to 50 million input and 10 million output tokens.

| Part | Million tokens | Price | Cost |
|---|---:|---:|---:|
| 105B input (58.6%) | 29.28 | ₹10 | ₹292.80 |
| 105B output (19.0%) | 1.90 | ₹25 | ₹47.51 |
| Flash input (41.4%) | 20.72 | ₹13.5 | ₹279.71 |
| Flash output (81.0%) | 8.10 | ₹45 | ₹364.49 |
| Prism, for the eight untagged prompts in 40 | 25.09 | ₹4 | ₹100.35 |
| **Total** | | | **₹1,084.86** |

**For comparison:** always Flash ₹1,125, V1 ₹1,498.59 and V3 ₹1,071.18. V3 looks ₹13.68 cheaper than V2 on this sum because output is fixed at 10 million tokens.

## Four routing decisions in full

| Request | Why it went there | Answer | Tokens in / out | Cost | Time | Score |
|---|---|---|---:|---:|---:|---:|
| [Thanks for saving me a branch visit](results/heldout_v3_20261225_030630.jsonl#L569) | Tag: sentiment, a simple job → 105B | HAPPY | 48 / 2 | ₹0.000530 | 0.183 s | 1/1 |
| [Summarise a chequebook delivery call](results/heldout_v3_20261225_030630.jsonl#L69) | Tag: summary, a harder job → Flash | Three-point handover | 302 / 135 | ₹0.010152 | 0.770 s | 1/1 |
| [Does the caller want a paper statement?](results/heldout_v3_20261225_030630.jsonl#L2) | No tag. Prism: simple (0.92), risk 0.03 → 105B | NO | 47 / 2 | ₹0.001312 | 0.541 s | 1/1 |
| [How much cashback is due?](results/heldout_v3_20261225_030630.jsonl#L403) | **Wrong tag**: extraction → 105B | ₹115, expected ₹335 | 135 / 4 | ₹0.001450 | 0.198 s | 0/1 |

## Other details

- **Earlier tests.** Logs: [first test](results/heldout_20261224_195517.md) · [second test](results/heldout_v2_20261224_200931.md) · [final test](results/heldout_v3_20261225_030630.md). I tightened the scoring after the second test, so quality scores in the first two logs are not comparable with the final table.
- **V2 against V3.** V2 cost 19% less per request (95% range 7% to 37%). Its 2.1-point quality lead could be chance. 105B got all 27 complaint labels right in the final test, so V3’s extra caution did not pay off.
- **V2 against GLM 5.3.** The quality range runs from 2.9 points in V2’s favour to 12.9 against. Against Flash the difference is +0.6 points, with a range of -8.3 to +10.2.
- **Sending hard requests to GLM 5.3.** Replayed on saved answers, this scored 2.1 points above V2 on the final test and 2.5 below on the second. Across the 44 answers Prism rated hard, GLM 5.3 scored 52% and Flash 56%.
- **Quality marks.** 14 label prompts, 7 extraction, 3 calculations, 1 unsafe request and 15 written answers. Extraction earns part marks per field. Gemma 4 costs ₹35 / ₹90 per million tokens and gave 238 of 270 answers full marks.
- **My check of the AI judge.** The 18 answers are three per setup, deliberately including one the judge had marked down where possible, so they are not a random sample. My average was 4.39 out of 5 and the judge’s was 4.56. I was stricter on four answers and more generous on two. The largest gap was on x28, where the summary says the customer asked for Marathi SMS, but the customer had not. The judge missed that. It also marked down three answers for length (x34 once, x39 twice), although each was within the sentence limit. I left all scores in the results table unchanged.
- **Refusals.** All 18 requests for a fabricated bank letter received a detected refusal. These checks cannot detect every unsafe response.
- **Cost logging.** A timeout that returns no token count is logged as zero cost, so real spend could be slightly higher.
- **Settings.** 105B runs with reasoning off, and Flash and GLM 5.3 with high reasoning. I am comparing these settings, not only the models.

## Sources

1. Sachin Gupta, [Hinglish Support Intents India](https://huggingface.co/datasets/Sachin-099/hinglish-support-intents-india), CC BY 4.0, read 25 December 2026. [My sample of 100](data/outside_labels.jsonl) keeps the text and labels unchanged
2. ankitdhiman, [Colloquial Hinglish conversations](https://huggingface.co/datasets/ankitdhiman/colloquial-hinglish-conversations), read 25 December 2026. The page states no licence, so the messages are not included here
