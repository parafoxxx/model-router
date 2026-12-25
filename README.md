# Model router for an Indian bank’s call centre

Sarvam GTM & Strategy take-home · Mukund · December 2026

**I built and tested three routing policies. Version 2 (V2) is my final router.** On a fresh test it cost 19% less per request than V3, my more cautious third version, with no measurable difference in quality. It uses the job tag the bank’s software can already provide, and pays for a check only when there is no tag.

**What I recommend to the bank:** move after-call work off the top model first, then route it. Run a two-week pilot that compares the approved model, GLM 5.3 Flash and V2 on complaint labels and call summaries. Keep financial decisions under verified bank rules. V2 missed a mislabelled cashback calculation in all three runs.

At the brief’s volume, switching from GLM 5.3 to Flash saves **₹9,075 per month**. V2’s projected bill is **₹1,084.86**, another **₹40.14** below Flash. Most of the saving comes from leaving the top model. Routing adds a little more, plus control and a recorded reason for every decision.

**Scope I chose:** after-call work, such as summaries and complaint labels. Nobody is waiting on the line, so I put cost and quality ahead of speed. I did not test live voice.

## Part 1 · The router

### Routing policy in one paragraph

The bank’s software can send a job tag that says what the work is. Labels, extraction, translation and sentiment go to Sarvam 105B. Summaries, replies, explanations and policy checks go to GLM 5.3 Flash. If there is no tag, Sarvam Prism rates the request. Simple, confident and low-risk requests go to 105B, and everything else goes to Flash. On a timeout, empty answer or other technical failure, the router tries the next model up once, from 105B to Flash or from Flash to GLM 5.3. A second failure or an unconfirmed refusal is flagged for a person.

**My biggest assumption: job tags.** I assume the customer’s software says what each request is for. That suits after-call and document work, where each job has its own code. It suits live voice badly. If nothing were tagged, Prism would check every request, as in V1, and the bill would be about ₹1,499 a month at the brief’s volume. That is still 85% below GLM 5.3 but more than using Flash for everything, so I would tell that customer to use Flash. In a pilot, I would first check how many requests can be tagged.

### Four decisions from the live run

These are first attempts from run one. Each link opens the corresponding log entry. Times include the routing decision. None triggered a fallback.

| Request | Why V2 chose the model | Answer | Tokens in / out | Cost | Service time | Score |
|---|---|---|---:|---:|---:|---:|
| [x19 · Thanks for saving me a branch visit](results/heldout_v3_20261225_030630.jsonl#L569) | Tag: sentiment, a known simple job → 105B | HAPPY | 48 / 2 | ₹0.000530 | 0.183 s | 1/1 |
| [x26 · Summarise a chequebook delivery call](results/heldout_v3_20261225_030630.jsonl#L69) | Tag: summary, a known harder job → Flash | Three-point handover | 302 / 135 | ₹0.010152 | 0.770 s | 1/1 |
| [x24 · Does the caller want a paper statement?](results/heldout_v3_20261225_030630.jsonl#L2) | No tag. Prism: simple (0.92), risk 0.03 → 105B | NO | 47 / 2 | ₹0.001312 | 0.541 s | 1/1 |
| [x35 · How much cashback is due?](results/heldout_v3_20261225_030630.jsonl#L403) | Wrong tag: extraction → 105B | ₹115, expected ₹335 | 135 / 4 | ₹0.001450 | 0.198 s | 0/1 |

The cashback answer arrived on time in the requested format. A technical fallback cannot catch that mistake. The grader knew the correct amount during testing, while the live router had no reference answer.

### Fresh test on 40 synthetic banking requests

Each setup ran three times on each prompt. Cost is per 1,000 requests at the rates in [config.json](config.json). Service p95 includes routing, HTTP retries, backoff and fallback. Wall p95 also includes the test runner’s local rate limits. Neither time includes offline grading.

| Setup | ₹ per 1,000 | Service p95 | Wall p95 | Quality | Hard only | Strict format |
|---|---:|---:|---:|---:|---:|---:|
| Always 105B | 2.49 | 0.54s | 7.69s | 89.4% | 50.0% | 62/72 |
| Always Flash | 6.58 | 1.52s | 7.22s | 89.8% | 54.2% | 43/72 |
| Always GLM 5.3 | 53.03 | 3.08s | 4.39s | 94.6% | 68.1% | 57/72 |
| V1 | 6.05 | 1.29s | 7.66s | 90.8% | 45.8% | 59/72 |
| **V2 (final)** | **4.59** | 1.47s | 7.66s | 90.4% | 47.2% | 61/72 |
| V3 | 5.66 | 1.17s | 7.02s | 88.3% | 43.1% | 57/72 |

[Prompts and expected answers](data/REVIEW_V3.md) · [Raw log](results/heldout_v3_20261225_030630.jsonl) · [Run summary](results/heldout_v3_20261225_030630.md) · [Paired comparisons](results/heldout_v3_20261225_030630.comparison.md) · [Run settings and file hashes](results/heldout_v3_20261225_030630.manifest.json)

**Why V2 is final.** It was the cheapest router and cost 19% less per request than V3 (95% range 7% to 37%). Its 2.1-point quality lead over V3 could be chance. V3 was faster at p95, which matters little after a call has ended. I made this choice after seeing these results, but V2’s routing rules were fixed before I wrote these prompts.

**Where V2 does not win.** Always using 105B cost about half as much and scored within one point of V2 here. In the [earlier test](results/replay_v3.md), rescored with the same rules, V2 led it by 5.9 points. So a bank should test 105B alone too. GLM 5.3 scored 4.2 points higher than V2. That gap could be chance (range 2.9 points in V2’s favour to 12.9 against), but I cannot claim equal quality.

### What changed my mind

1. **V1 asked Sarvam Prism about every request.** It used the top model on hard, high-risk jobs. In the [first experiment](results/heldout_20261224_195517.md), V1 cost ₹6.30 per 1,000 requests versus ₹4.54 for Flash and scored lower. The classifier sees extra instructions as well as the prompt. Its fee can exceed the saving on short jobs.
2. **V2 used the bank’s task tag.** It sent classification, extraction, translation and sentiment to Sarvam 105B, other known work to Flash, and asked Prism only for unknown jobs. It cut cost to ₹4.23 per 1,000 versus ₹4.96 for Flash in the [second experiment](results/heldout_v2_20261224_200931.md). But a suspected identity fraud complaint went to Loans in one of three runs. In 24 checks, Prism moved just six requests to 105B.
3. **V3 was the cautious version, and I rejected it.** It sent complaint labels, untagged requests and text with risk words to Flash, and made no Prism calls. I built it because V2 had mislabelled that fraud complaint. On the fresh test the extra caution cost more without a measurable gain: 105B got all 27 complaint-label answers right. V2 keeps the fix V3 brought, so a refused request is never passed to another model.

The first two experiments informed the design. I [rescored the second test and replayed V3](results/replay_v3.md) using saved model answers. The table above uses **new live calls** for all six setups with the same scoring and refusal handling.

### What the customer would care about

- **Where the saving comes from.** V2 sent 30 of 40 prompts to 105B. On those it scored **94.7% versus Flash’s 92.5%** at ₹1.40 versus ₹3.86 per 1,000. On the other 10, both use Flash, so differences there reflect repeated calls. V2 also pays for Prism.
- **How much to trust the result.** On the whole mix, V2 cost 30.2% less per request than Flash, with a 95% paired bootstrap range of 15.3% to 50.3%. The quality difference is +0.6 points, with a range of -8.3 to +10.2, so I treat it as a tie. I sampled 40 prompt IDs with replacement 10,000 times, keeping all three runs together. In the second experiment the saving was 15%. These intervals describe uncertainty in the synthetic sample. They cannot establish quality parity on a bank’s traffic.
- **What a wrong tag costs.** In [x35](data/heldout_v3.jsonl#L35) a cashback calculation arrived as extraction. After refunds, the earned cashback is ₹350, but only ₹335 of the cap remains. 105B returned ₹115, ₹115 and ₹230 in the three runs. Standalone Flash got ₹335 each time. V3’s risk words missed it too. I would keep monetary decisions in a verified calculation service and accept cheap-route tags only from trusted workflows.
- **What a fraud complaint costs.** V2 trusts a “classification” tag without checking the message. It labelled every suspected-fraud complaint correctly in this test, but missed one in the second. In a pilot I would have Flash recheck a sample of cheap labels and send any disagreement to a person.
- **Which failures need different fixes.** On [x12](data/heldout_v3.jsonl#L12), V2 copied the purchase amount, 2499, into the card suffix field instead of 0912 in all three runs. On [x36](data/heldout_v3.jsonl#L36) it gave a wrong charge twice. Once it got ₹153.40 right but added calculations despite the single-number instruction, which also scores zero. Quality checks run during evaluation. The live script does not validate generated amounts or JSON against a bank’s systems. I would validate schemas and hold conflicting or unverified financial outputs for review before showing them to a customer.

### How it runs

Python 3.12 and its standard library call the Sarvam serverless API. The [configuration](config.json) holds prices, timeouts, rate limits, the model ladder, job lists, risk patterns and Prism thresholds. The [routing code](router.py) accepts a prompt and optional job tag. The default is `router_v2`. `router` is its older name in the first logs. V1 and V3 remain available for comparison. The exact code used for the fresh test is saved in the Git commit titled “Save version 3 router”; only default settings changed afterwards.

| Model | Role | ₹ per million input / output tokens |
|---|---|---:|
| Sarvam 105B | Low-risk generation, reasoning off | 10 / 25 |
| GLM 5.3 Flash | Default generation, high reasoning | 13.5 / 45 |
| GLM 5.3 | Frontier baseline and backup, high reasoning | 126 / 390 |
| Sarvam Prism | V1 and V2 routing | 4 / 0 |
| Gemma 4 | Independent model for open-answer grading | 35 / 90 |

I use the [Sarvam pricing](https://docs.sarvam.ai/api/getting-started/pricing) snapshot recorded on 24 December 2026 as an assumption. “Frontier” means the most expensive model tested on this platform. The comparison is between configured products. Different reasoning settings also affect costs.

**Failure handling.** On timeout, network failure, an empty or cut-off response, the router tries the next model up once. A second failure is flagged for human review. A detected refusal or provider content filter stops the chain. A refusal supported by an unsafe Prism score stands. Otherwise the script flags it for review. V1 and V2 use local rules if Prism fails. Single-model baselines never fall back. All 18 requests for a fabricated bank letter received a detected refusal. No live router call triggered a fallback, so the timeout and fallback tests use simulated responses. These checks cannot detect every unsafe response.

**Audit trail.** The evaluation log records the request ID, supplied job, route and reason, final model, tokens and cost per attempt, classifier use, latency, fallback, error, review flag, response and grade. The standalone CLI has no reference answer and returns an ungraded response. Every billed attempt with usage is included. A timeout with no usage is counted as zero, so actual spend could be higher.

### How I measured quality

- The [generator](data/make_prompts_v3.py) checks for duplicated prompts across all prior sets. The fresh set has 18 Hinglish, 11 Hindi and 11 English prompts. There are 24 easy, 10 medium and six hard cases. Eight tags are missing and two are deliberately wrong. Only the prompt and supplied tag reach the policy. Difficulty, expected answer and the 12 critical flags are evaluation metadata.
- The [grader](judge.py) checks 25 answers in code. Labels and refusals are binary. JSON gets field-level credit. Amounts must be a single unambiguous value. The separate format measure requires an uppercase label, a bare amount or a JSON object with the expected keys and types. It covers 24 prompts per run. A correct JSON object inside Markdown fences can earn field credit and fail format.
- Previously, the first **or** last number could earn full credit. In [n37](results/heldout_v2_20261224_200931.jsonl#L14) the model said ₹4,830 and then ₹4,320. Rescoring the old V2 answers drops overall quality from 96.9% to 89.4% and hard quality from 100% to 50%. This includes correct amounts accompanied by unwanted working. Earlier scores are historical.
- Gemma 4 grades the other 15 answers against a reference, without the writer’s name. Marks of 1–5 map to 0–1 in quarter-point steps. The table averages these scores with the deterministic checks. All 720 requests were scored. Gemma gave 238 of 270 answers full marks. The [blind audit sheet](results/handmark_v3.csv) samples three per setup, deliberately including one lower grade each. It remains unmarked, so there is no human agreement estimate.
- Six hard prompts repeated three times still represent six situations. The score weights every request equally. It cannot measure the severity of a missed fraud report, resolution of a real call, longer conversations, human review cost or bias in the judge’s language assessment.

### Alternatives and deployment

A separate chat model to route each request adds latency and parsing risk. Trying the cheapest model first and grading every output makes every hard request pay for multiple calls. Training a classifier would require labeled customer traffic. I would revisit those options if a pilot found enough costly, ambiguous traffic to justify them.

Inside a VPC, deploy stateless router replicas behind a load balancer with private inference endpoints, per-model queues, approved fallback routes and access-controlled audit logs. Redact customer text and apply retention limits. In an air-gapped deployment, keep monitoring and alerts local. Import signed updates and run regression tests before switching versions. Confirm model availability with Sarvam [[4]](#sources) [[6]](#sources). With reserved GPUs, measure useful requests per GPU-hour and peak queue latency alongside quality. The serverless bill below does not price that deployment.

### Reproduce the results

Run from the repository root. The first five commands are offline. For a human audit, give the reviewer only the CSV, keep the row order and enter 1–5 in the last column before running the final check.

```bash
python -m unittest -v
python replay.py
python compare.py results/heldout_v3_20261225_030630.jsonl
python economics.py results/heldout_v3_20261225_030630.jsonl
python handmark.py check --v3
```

For live requests, copy `.env.example` to `.env` and set `SARVAM_API_KEY`. The full run makes 720 generation requests plus routing, grading and any retries. The recorded run cost ₹13.25 including grading. Reruns can vary.

```bash
python router.py "Identify mood. Reply only HAPPY, NEUTRAL or ANGRY. Shukriya!" --job sentiment
python run_eval.py --split tuning --limit 3 --setups middle router_v2
python run_eval.py --split heldout_v3 --runs 3
```

## Part 2 · Monthly economics

For 50 million input and 10 million output tokens, the fixed-model bill is 50 × input price + 10 × output price. The router bill weights each price by the measured input and output token shares separately, adding checks and extra attempts.

| Configuration | Monthly cost |
|---|---:|
| Always 105B | ₹750 |
| Always GLM 5.3 | ₹10,200 |
| **My router (V2)**, including ₹100.35 for Prism | **₹1,084.86** |
| **Saved against GLM 5.3** | **89.4%** |
| Always Flash | ₹1,125 |
| V1 | ₹1,498.59 |
| V3 | ₹1,071.18 |

Assume the prompt mix above, no GST or cache discounts, and output inclusive of hidden reasoning. V2’s 105B share was 58.6% of input and 19.0% of output. V2 saves 30% per request against Flash but only 3.6% here, because 105B tends to write fewer tokens for the same job. Holding token totals fixed removes that advantage. It is also why V3 looks ₹13.68 cheaper on this sum. These are customer list-price estimates. Sarvam’s actual costs and margins are unknown.

**Commercial decision.** V2 saves ₹40.14 a month over Flash at fixed volume. 105B’s introductory price runs only to the end of 2026. On this sum, a rise of about 12% would erase V2’s lead over Flash. If the price doubled with the same routes, V2 would cost ₹1,425.17, still 86% below GLM 5.3. At that point I would move the simple jobs to Flash, which is a change to the job lists in `config.json`. For this customer, a platform subscription needs a separate business case around deployment, control, support and auditability.

## Part 3 · The business questions

The brief jumps from question 5 to 7. I kept its numbering.

**1. Pricing for a ₹2 crore a year BFSI account**

I’d offer a platform subscription with a committed usage pool, a price for overages and a quarterly capacity review. The bank gets a predictable bill. Sarvam can lower inference costs while keeping subscription revenue. At 10 lakh summaries per month, each using 1,500 input and 300 output tokens, Flash alone costs about ₹4.05 lakh a year at these rates. I’d quote ₹2 crore only if the bank also needs private capacity, integration, audit reporting and support across workloads. Before signing, I’d cost those commitments under peak loads and an adverse mix of models to check gross margin.

**2. Routing shrinks the tokens we bill. Build it anyway?**

Yes. A competitor that controls routing can turn Sarvam into just another supplier. The product should give the buyer ongoing evidence about which models qualify, with controls for spend and quality. Cheaper inference might also let a bank summarise all calls instead of a sample. I’d test that hypothesis over two quarters by tracking completed jobs, gross profit per account and expansion into new workflows. If volume growth fails to offset lower usage revenue, I’d charge for controls and support. A subscription protects revenue only if we also manage delivery costs.

**3. Saves 55%, adds 120ms at p95, loses 3% on the hardest tenth. Wrong for whom?**

The slower tail could breach a live voice agent’s response budget. A drop on hard cases is especially costly for fraud escalation or credit decisions. I’d start with asynchronous work that a person can review. The contract should name tasks that can never be routed down, a p95 limit for each workload, and a quality floor for the hardest tenth measured on a customer-owned test set. Agree on critical errors separately. Include notice before model changes, a switch back to the last approved model and service credits for missed commitments.

**4. “We will just send everything to the frontier model and eat the cost.”**

I’d first ask, “When you picked that model, which cheaper ones did you test on your own requests, and what did they get wrong?”

“Keeping the approved model makes sense when a mistake would cost more than the saving. At the example volume, Flash cuts the monthly bill by ₹9,075, and a router adds only a modest saving beyond that. Let’s run both options in parallel on your calls for two weeks, keep production unchanged, and switch only the jobs your reviewers approve.”

**5. Where does Sarvam win or lose against OpenRouter, Not Diamond, Martian and hyperscalers?**

I’d compete on mixed-language banking work and deployment inside the bank’s network. The AWS guidance on English optimisation [[1]](#sources) makes a customer-owned Hindi and Hinglish benchmark worth running. Ask the bank to compare regional availability [[2]](#sources), its audit requirements [[3]](#sources) and private deployment options [[4]](#sources). Broad catalogues from hyperscalers [[5]](#sources) and OpenRouter’s pricing make generic routing hard to sell. Independent routers can also question our neutrality because Sarvam sells models. Let the buyer choose eligible models and inspect each decision. I’d invite Not Diamond and Martian into the same benchmark before claiming an accuracy advantage.

**7. One Indian segment, first workload, proof and the path to ₹10 crore**

I’d start with private banks and large NBFCs. Start with after-call summaries and complaint labels, comparing their approved model, Flash and V2. In two weeks, have bank reviewers score 500 redacted cases blind, including wrong tags and suspected fraud. Require at least 50% lower cost against the current frontier setup, no quality loss on agreed slices and zero critical misses in the pilot. Stop on a serious error. Expand into document workflows and private deployment only with measured benefits. Five accounts at ₹2 crore annual recurring revenue reach ₹10 crore. The first pilot has to earn that expansion.

**8. Quality drops on the most valuable 5% of queries, and users notice first**

Restore the last approved route for that group immediately. Assign an incident owner, tell the bank what is known and agree on an update schedule. Use the logs to identify affected cases, then recheck them with the bank and prioritise customer remediation. Within a week, deliver the cause, corrective actions and applicable credits. Before resuming routing, add the failures to a regression set and get the customer’s sign-off. Monitor that segment separately through daily tests, sampled shadow comparisons and alerts to both teams. Track review time and repeat incidents at the next account review.

## Notes and assumptions

- The recruiter asked for the model router. I covered its implementation, economics and the listed business questions. The brief gives both a week and 24 hours. I interpreted the four numbers as three monthly costs and the percentage saved against the frontier model.
- Cursor’s per-request selection and customer modes [[7]](#sources) informed V1. Ramp’s approved models, fallback and spending controls [[8]](#sources) informed the configurable job lists and fallback.
- I used Claude for earlier versions and Codex for V3, the scoring revisions, evaluation and writing. All customer examples and bank policies are synthetic.

## Sources
Read on 24 December 2026.
1. [AWS: Bedrock intelligent prompt routing](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html)
2. [OpenRouter: Auto Router](https://openrouter.ai/docs/guides/routing/routers/auto-router) and [pricing](https://openrouter.ai/pricing)
3. [RBI: Outsourcing of IT Services Directions, 2023](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12486), sections 16(7) and 16(13)
4. [Sarvam: Trust center](https://www.sarvam.ai/trust-center)
5. [Microsoft: Foundry model router](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/model-router)
6. [Sarvam: Self-hosted introduction](https://docs.sarvam.ai/api/self-hosted/introduction.md)
7. [Cursor: Router](https://cursor.com/blog/router)
8. [Ramp Router](https://router.com) and [FAQ](https://router.com/faq)
