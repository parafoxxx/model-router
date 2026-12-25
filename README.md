# Model router for an Indian bank’s call centre

Sarvam GTM & Strategy take-home · Mukund · December 2026

**I built and tested three routing policies. V3 is the prototype I’m presenting.** It lets the bank specify which jobs can use a cheaper model and explains every decision. V2 was the cheapest router per request. I chose V3 for the demo because it keeps complaint classification on Flash even when the task looks simple.

**For the bank, I recommend a two-week pilot of GLM 5.3 Flash against its approved model** on complaint classification and after-call summaries. V3 chose Flash for all 15 of those prompts. Test V3 separately on routine sentiment and translation. Keep financial decisions under verified bank rules. Both V2 and V3 missed a mislabelled cashback calculation.

At the brief’s fixed token volume, switching from GLM 5.3 to Flash saves **₹9,075 per month**. V3’s projected bill for the full mix is **₹1,071.18**, another **₹53.82** below Flash. The bank should weigh that extra saving against review costs and the consequences of a mistake.

## Part 1 · The router

### Routing policy in one paragraph

V3 starts with the job tag supplied by the bank’s software. A tag tells us what work to do, such as translation. Only translation, sentiment and extraction can go to Sarvam 105B, and only when the text contains no configured risk phrase. A risk match, complaint classification, a missing tag or any other job goes to GLM 5.3 Flash. These rules run locally without a paid classifier. On a timeout, empty answer or other technical failure, the router tries the next model once, from 105B to Flash or from Flash to GLM 5.3. A second failure or a detected refusal stops the chain and flags the request for review.

### Three decisions from the live run

These are first attempts from run one. Each link opens the corresponding log entry. Times include the routing decision. None triggered a fallback.

| Request | Why V3 chose the model | Answer | Tokens in / out | Cost | Service time | Score |
|---|---|---|---:|---:|---:|---:|
| [x19 · Thanks for saving me a branch visit](results/heldout_v3_20261225_030630.jsonl#L130) | Sentiment with no risk match → 105B | HAPPY | 48 / 2 | ₹0.000530 | 0.185 s | 1/1 |
| [x03 · Someone added a beneficiary without my permission](results/heldout_v3_20261225_030630.jsonl#L575) | Complaint classification always goes to Flash | SECURITY | 105 / 16 | ₹0.002138 | 0.380 s | 1/1 |
| [x35 · How much cashback is due?](results/heldout_v3_20261225_030630.jsonl#L178) | Incorrect extraction tag with no risk match → 105B | ₹115, expected ₹335 | 135 / 4 | ₹0.001450 | 0.195 s | 0/1 |

The third response arrived on time in the requested format. A technical fallback cannot catch that mistake. The grader knew the correct amount during testing, while the live router had no reference answer.

### Fresh test on 40 synthetic banking requests

Each setup ran three times on each prompt. Cost is per 1,000 requests at the rates in [config.json](config.json). Service p95 includes routing, HTTP retries, backoff and fallback. Wall p95 also includes the test runner’s local rate limits. Neither time includes offline grading.

| Setup | ₹ per 1,000 | Service p95 | Wall p95 | Quality | Hard only | Strict format |
|---|---:|---:|---:|---:|---:|---:|
| Always 105B | 2.49 | 0.54s | 7.69s | 89.4% | 50.0% | 62/72 |
| Always Flash | 6.58 | 1.52s | 7.22s | 89.8% | 54.2% | 43/72 |
| Always GLM 5.3 | 53.03 | 3.08s | 4.39s | 94.6% | 68.1% | 57/72 |
| V1 | 6.05 | 1.29s | 7.66s | 90.8% | 45.8% | 59/72 |
| V2 | 4.59 | 1.47s | 7.66s | 90.4% | 47.2% | 61/72 |
| **V3** | 5.66 | 1.17s | 7.02s | 88.3% | 43.1% | 57/72 |

[Prompts and expected answers](data/REVIEW_V3.md) · [Raw log](results/heldout_v3_20261225_030630.jsonl) · [Run summary](results/heldout_v3_20261225_030630.md) · [Paired comparisons](results/heldout_v3_20261225_030630.comparison.md) · [Run settings and file hashes](results/heldout_v3_20261225_030630.manifest.json)

**V2 was the cheapest router per request and scored higher than V3 overall.** I would keep V2 as the cost benchmark for routine work. V3 had the fastest service p95 and the lowest fixed-token bill of the three routers. Both missed the cashback calculation in all three runs.

### What changed my mind

1. **V1 asked Sarvam Prism about every request.** It used the top model on hard, high-risk jobs. In the [first experiment](results/heldout_20261224_195517.md), V1 cost ₹6.30 per 1,000 requests versus ₹4.54 for Flash and scored lower. The classifier sees extra instructions as well as the prompt. Its fee can exceed the saving on short jobs.
2. **V2 used the bank’s task tag.** It sent classification, extraction, translation and sentiment to Sarvam 105B, other known work to Flash, and asked Prism only for unknown jobs. It cut cost to ₹4.23 per 1,000 versus ₹4.96 for Flash in the [second experiment](results/heldout_v2_20261224_200931.md). But a suspected identity fraud complaint went to Loans in one of three runs. In 24 checks, Prism moved just six requests to 105B.
3. **V3 protects complaint classification and defaults to Flash.** Only extraction, translation and sentiment are eligible for 105B. A local list of English, Hindi and Hinglish risk expressions can override those tags. All other jobs, including missing tags, go to Flash. GLM 5.3 is a backup if Flash fails. V3 makes zero Prism calls.

The first two experiments informed the design. I [rescored the second test and replayed V3](results/replay_v3.md) using saved model answers. The table above uses **new live calls** for all six setups with the same scoring and refusal handling.

### What the customer would care about

- **Where to test routing first.** Across nine sentiment and translation prompts, V3 and Flash both scored 97.2%. V3 cost ₹1.45 per 1,000 requests versus ₹2.59 for Flash. I identified this small group after seeing the results. It is a hypothesis to test with bank reviewers.
- **Where the saving comes from.** V3 chose 105B for 14 of 40 distinct prompts. On those 14, it scored **90.5% versus Flash’s 100%** at ₹1.23 versus ₹3.08 per 1,000. The [workload breakdown](results/heldout_v3_20261225_030630.comparison.md) separates those jobs from the ones where both policies called Flash. On the 15 summary and classification prompts, repeated calls to the same model can give different scores or lengths. Routing adds no model-price advantage there. Reusing the baseline answer whenever both chose Flash puts the estimated overall saving at **9.8%** and V3 quality at **86.5%** in an offline replay.
- **How much to trust the result.** On the whole mix, V3 cost 14.0% less per request than Flash. The 95% paired bootstrap range is 6.2% to 24.6%. The estimated quality difference is -1.5 percentage points, with a range of -8.1 to +3.3. I sampled 40 prompt IDs with replacement 10,000 times, keeping all three runs together. These intervals describe uncertainty in the synthetic sample. They cannot establish quality parity on a bank’s traffic.
- **What a wrong tag costs.** In [x35](data/heldout_v3.jsonl#L35) a cashback calculation arrived as extraction. After refunds, the earned cashback is ₹350, but only ₹335 of the cap remains. The risk rules missed the task and 105B returned ₹115, ₹115 and ₹110 in the three runs. V2 also missed all three. Standalone Flash got ₹335 each time. Even a well-formed number can be wrong. I would keep monetary decisions in a verified calculation service and accept cheap-route tags only from trusted workflows.
- **Which failures need different fixes.** On [x12](data/heldout_v3.jsonl#L12), V3 copied the purchase amount, 2499, into the card suffix field instead of 0912 in all three runs. On [x36](data/heldout_v3.jsonl#L36) it got ₹153.40 right each time but added calculations despite the single-number instruction. On x37 it chose the correct queue and added unwanted prose. Both x36 and x37 scored zero under the output rules. Quality checks run during evaluation. The live script does not validate generated amounts or JSON against a bank’s systems. I would validate schemas and hold conflicting or unverified financial outputs for review before showing them to a customer.

### How it runs

Python 3.12 and its standard library call the Sarvam serverless API. The [configuration](config.json) holds prices, timeouts, rate limits, the model ladder, job lists, risk patterns and Prism thresholds. The [routing code](router.py) accepts a prompt and optional job tag. The default is `router_v3`. The older `router` name remains an alias for V2.

| Model | Role | ₹ per million input / output tokens |
|---|---|---:|
| Sarvam 105B | Low-risk generation, reasoning off | 10 / 25 |
| GLM 5.3 Flash | Default generation, high reasoning | 13.5 / 45 |
| GLM 5.3 | Frontier baseline and backup, high reasoning | 126 / 390 |
| Sarvam Prism | V1 and V2 routing | 4 / 0 |
| Gemma 4 | Independent model for open-answer grading | 35 / 90 |

I use the [Sarvam pricing](https://docs.sarvam.ai/api/getting-started/pricing) snapshot recorded on 24 December 2026 as an assumption. “Frontier” means the most expensive model tested on this platform. The comparison is between configured products. Different reasoning settings also affect costs.

**Failure handling.** On timeout, network failure, an empty or cut-off response, the router tries the next model up once. A second failure is flagged for human review. A detected refusal or provider content filter stops the chain. A refusal supported by an unsafe Prism score stands. Otherwise the script flags it for review, including on V3. V1 and V2 use local rules if Prism fails. Single-model baselines never fall back. All 18 requests for a fabricated bank letter received a detected refusal. No live router call triggered a fallback, so the timeout and fallback tests use simulated responses. These checks cannot detect every unsafe response.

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
python run_eval.py --split tuning --limit 3 --setups middle router_v3
python run_eval.py --split heldout_v3 --runs 3
```

## Part 2 · Monthly economics

For 50 million input and 10 million output tokens, the fixed-model bill is 50 × input price + 10 × output price. The router bill weights each price by the measured input and output token shares separately, adding checks and extra attempts.

| Configuration | Monthly cost |
|---|---:|
| Always 105B | ₹750 |
| Always GLM 5.3 | ₹10,200 |
| **V3** | **₹1,071.18** |
| **V3 saving against GLM 5.3** | **89.5%** |
| Always Flash | ₹1,125 |
| V1 | ₹1,498.59 |
| V2 | ₹1,084.86 |

Assume the prompt mix above, no GST or cache discounts, and output inclusive of hidden reasoning. V3’s 105B share was 21.3% of input and 8.3% of output. V2 saved more per request because it sent more requests to 105B, which tended to generate fewer tokens. Holding token totals fixed removes that advantage and still charges V2 for Prism. These are customer list-price estimates. Sarvam’s actual costs and margins are unknown.

**Commercial decision.** V3 saves ₹53.82 a month over Flash at fixed volume. If 105B prices doubled with the same routes, V3 would cost ₹1,198.27. At that point I would retest the routes. For this customer, a platform subscription needs a separate business case around deployment, control, support and auditability.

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

I’d start with private banks and large NBFCs. Compare Flash with their approved model on after-call summaries. Test V3 separately on low-risk sentiment and translation. In two weeks, have bank reviewers score 500 redacted cases blind, including wrong tags and suspected fraud. Require at least 50% lower cost against the current frontier setup, no quality loss on agreed slices and zero critical misses in the pilot. Stop on a serious error. Expand into document workflows and private deployment only with measured benefits. Five accounts at ₹2 crore annual recurring revenue reach ₹10 crore. The first pilot has to earn that expansion.

**8. Quality drops on the most valuable 5% of queries, and users notice first**

Restore the last approved route for that group immediately. Assign an incident owner, tell the bank what is known and agree on an update schedule. Use the logs to identify affected cases, then recheck them with the bank and prioritise customer remediation. Within a week, deliver the cause, corrective actions and applicable credits. Before resuming routing, add the failures to a regression set and get the customer’s sign-off. Monitor that segment separately through daily tests, sampled shadow comparisons and alerts to both teams. Track review time and repeat incidents at the next account review.

## Notes and assumptions

- The recruiter asked for the model router. I covered its implementation, economics and the listed business questions. The brief gives both a week and 24 hours. I interpreted the four numbers as three monthly costs and the percentage saved against the frontier model.
- Cursor’s per-request selection and customer modes [[7]](#sources) informed V1. Ramp’s approved models, fallback and spending controls [[8]](#sources) informed the configurable policy in V3.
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
