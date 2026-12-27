# Model router for an Indian bank’s call centre

Sarvam GTM & Strategy take-home · Mukund · December 2026

**Scope:** The email with this assignment asked me to focus only on the model router, which I read as Part 1. I completed Parts 2 and 3 as well, because the pricing and customer questions shaped my recommendation.

## The short version

**The problem.** A bank sends every request to the most expensive model it has approved. A one-line complaint label is billed like a hard reasoning task.

**What I recommend.** Move after-call work off the top model first. Then add a router where the bank has several kinds of work and needs control over which model does what. Prove both in a two-week pilot on the bank’s own calls.

**What I built.** A router that reads a job tag, such as “summary” or “sentiment”, and picks a model from it. It pays for an extra check only when the tag is missing. I tested three versions, and Version 2 (V2) is final.

| At 50M input and 10M output tokens a month | Monthly cost | Quality in my test |
|---|---:|---:|
| Always the cheapest model (Sarvam 105B) | ₹750 | 89.4% |
| Always the most expensive model (GLM 5.3) | ₹10,200 | 94.6% |
| **My router (V2)** | **₹1,084.86, saving 89.4%** | **90.4%** |
| Extra baseline: always the middle model (GLM 5.3 Flash) | ₹1,125 | 89.8% |

**The finding that shaped my pitch.** Switching from GLM 5.3 to Flash saves ₹9,075 a month without any router. V2 saves only ₹40.14 more. So I would not sell the router on savings alone. I would sell the choice of model per job, a recorded reason for every decision and a backup when a model fails.

**What I assumed**

| Assumption | If it is wrong |
|---|---|
| The bank’s software can tag each request with its job. This is the biggest one | The bill rises to about ₹1,498, and I would recommend Flash alone |
| The work happens after the call, so nobody is waiting | My results do not cover live voice |
| 105B stays at its introductory price, which runs to the end of 2026 | A rise of about 12% removes V2’s lead over Flash |
| My 40 made-up prompts resemble the bank’s work | Cost and quality both change, so the pilot must use the bank’s own calls |

[Part 1: The router](#part-1-the-router) · [Part 2: Economics](#part-2-monthly-economics) · [Part 3: Business questions](#part-3-business-questions) · [Detailed evidence](EVIDENCE.md)

## Part 1: The router

### 1. How I approached the problem

I chose a bank’s call centre because it has high volume, mixed Hindi, Hinglish and English, and a clear mix of easy and hard work. I started with three beliefs and tested them.

| What I believed | What I found |
|---|---|
| Cost alone will not sell a router at this volume | **Held up.** Almost all the saving comes from leaving GLM 5.3 |
| A cheap check on every request will pay for itself | **Mostly wrong.** V1 cost more per request than Flash alone in two of three tests, and more on the monthly bill |
| When unsure, a stronger model is worth the money | **Not shown.** The cautious V3 cost more with no measurable gain |

### 2. The models I chose

| Model | ₹ per million tokens, input / output | Why I included it | Role in V2 |
|---|---:|---|---|
| Sarvam 105B | 10 / 25 | Cheapest, and Sarvam’s own model for Indian languages | Simple jobs |
| GLM 5.3 Flash | 13.5 / 45 | A small step up in price, with reasoning switched on | Harder jobs |
| GLM 5.3 | 126 / 390 | The expensive model a cautious bank might approve | Backup only |
| Sarvam Prism | 4 / 0 | Rates difficulty and risk, but writes no answers | Checks untagged requests |

**The price gap matters most.** GLM 5.3 costs about nine times as much as Flash. Flash input costs only 1.35 times as much as 105B, so there is little room to pay for a check between those two.

Prices are from [Sarvam’s pricing page](https://docs.sarvam.ai/api/getting-started/pricing) on 24 December 2026, excluding GST.

### 3. Why there are three versions

| | V1: check everything | **V2: trust the job tag (final)** | V3: be cautious |
|---|---|---|---|
| **Idea** | Prism rates every request | The bank already knows the job, so use its tag. Call Prism only if it is missing | Send complaint labels, untagged requests and risky words to Flash |
| **Why I tried it** | It needs nothing from the bank | V1 paid for information the bank already had | V2 sent a suspected fraud complaint to Loans in one of three runs |
| **What happened** | First test: ₹6.30 per 1,000 requests against ₹4.54 for Flash, and a lower score | Second test: ₹4.23 against ₹4.96 for Flash | Final test: ₹5.66 against ₹4.59 for V2, with no measurable quality gain |
| **Decision** | Rejected | **Chosen** | Rejected, but V2 keeps its rule that a refused request never goes to another model |

I chose V2 after seeing the final results, but its routing rules were fixed before I wrote those prompts.

### 4. How the final router works

**The policy in one paragraph.** If the bank’s software sends a job tag, the tag decides. Labels, extraction, translation and sentiment go to Sarvam 105B. Summaries, replies, explanations, action items and policy checks go to GLM 5.3 Flash. If one request holds several jobs, the hardest known job decides. If there is no tag, Prism rates the request: simple, confident and low-risk requests go to 105B, and everything else goes to Flash. GLM 5.3 is used only as a backup.

![V2 pipeline. A request with a known job tag skips the paid check and goes to Sarvam 105B or GLM 5.3 Flash. A request without a tag is rated by Prism first. A technical failure gets one try on the next model up. A refusal stops. Format checks and regular re-tests are planned for a pilot.](images/router_pipeline.png)

*The solid boxes are built. The router flags a request for a person, but there is no review screen yet. The dashed boxes are planned for a pilot.*

The router sits between the bank’s software and Sarvam. It reads the tag, then sends only the prompt to the chosen model, so Sarvam’s API does not need a tag field.

**Real decisions from the final test**

| Request | Why it went there | Result | Cost |
|---|---|---|---:|
| [Thanks for saving me a branch visit](results/heldout_v3_20261225_030630.jsonl#L569) | Tag: sentiment → 105B | HAPPY, correct | ₹0.0005 |
| [Summarise a chequebook delivery call](results/heldout_v3_20261225_030630.jsonl#L69) | Tag: summary → Flash | Full marks | ₹0.0102 |
| [Does the caller want a paper statement?](results/heldout_v3_20261225_030630.jsonl#L2) | No tag. Prism: simple, low risk → 105B | NO, correct | ₹0.0013 |
| [How much cashback is due?](results/heldout_v3_20261225_030630.jsonl#L403) | **Wrong tag**: extraction → 105B | **₹115, expected ₹335** | ₹0.0015 |

The last row shows the main risk. The answer was fast, well formatted and wrong, so no technical backup would catch it.

**When something fails**

- **Timeout, network failure, empty or cut-off answer:** try the next model up once. A second failure is flagged for a person.
- **Refusal:** stop. If Prism also rated the request unsafe, the refusal stands. Otherwise a person reviews it.
- **Prism fails:** simple local rules choose the model.

No live router request needed a backup in the final test, so I tested these paths with simulated failures.

**Each test log records** the chosen model and reason, tokens, cost, time, quality score and whether a backup was used. Live requests outside the test have no quality score, because there is no correct answer to compare with.

### 5. Results

I ran 40 new made-up prompts through six setups, three times each. Router cost and time include Prism.

| Setup | ₹ per 1,000 requests | p95 time | Quality | Hard prompts only |
|---|---:|---:|---:|---:|
| **Always cheapest** (105B) | 2.49 | 0.54s | 89.4% | 50.0% |
| Always Flash | 6.58 | 1.52s | 89.8% | 54.2% |
| **Always most expensive** (GLM 5.3) | 53.03 | 3.08s | 94.6% | 68.1% |
| V1 | 6.05 | 1.29s | 90.8% | 45.8% |
| **V2 (final)** | **4.59** | **1.47s** | **90.4%** | **47.2%** |
| V3 | 5.66 | 1.17s | 88.3% | 43.1% |

p95 means 95% of requests finished within this time. With so few prompts, treat it as a guide.

**What I can claim.** V2 costs 91% less per request than GLM 5.3. It costs 30% less than Flash (95% range 15% to 50%), and quality against Flash is a tie.

**What I cannot claim**

- **Equal quality with GLM 5.3.** It scored 4.2 points higher. That could be chance, but I would not promise parity.
- **That V2 beats 105B alone.** Here 105B cost about half as much and scored within one point. On [12 extra prompts](EVIDENCE.md#five-smaller-checks) it scored 91.7% against V2’s 88.9%. V2 led by 5.9 points only in the [earlier test](results/replay_v3.md). So 105B alone is the baseline V2 must beat in the pilot.
- **Strength on hard work.** V2 got none of its nine calculation answers right under my scoring rule. I would keep money calculations in the bank’s own verified systems.

**Who I would sell it to**

| Customer | What I would recommend |
|---|---|
| Uses a top model for one simple, repeated job | Test 105B alone |
| Cannot tag its requests | Flash alone |
| Runs many kinds of tagged work and needs control and audit records | **The router** |
| Needs live voice, credit decisions or money calculations | Not this router yet |

### 6. How I measured quality, and what it misses

Each answer gets a mark from 0 to 1, and quality is the average. Code marks the 25 prompts with one right answer. Another model, Gemma 4, marks the 15 written answers against a reference without knowing which model wrote them. AI tools helped me write the prompts and expected answers. After the test, I reviewed all 40 expected answers and changed none.

The score does not capture:

- **How serious a mistake is.** A missed fraud report counts the same as any other wrong label.
- **Real customers.** The prompts are made up, and only six are hard.
- **Every mistake by the AI judge.** I marked 18 of its answers myself, without seeing its marks. We gave the same mark on 12 and were within one mark on 17. In the other, it gave full marks to a summary I scored 3 out of 5. [My marks](results/handmark_v3.csv) are one person’s view on a small sample.
- **The wider outcome.** It leaves out longer conversations, human review time and whether the customer’s problem was solved.

### 7. Trade-offs I considered and dropped

| Option | Why I dropped it |
|---|---|
| Send every hard request to GLM 5.3 | It scored higher in one replay and lower in another, at 2 to 3.6 times the cost |
| Ask a chat model to route each request | Adds time, and its reply can be misread |
| Try the cheapest model first and grade every answer | Every hard request pays for several calls |
| Train my own classifier | Needs labelled customer traffic, which I do not have |

### 8. Stack, and scaling it inside a bank

**Stack.** Python with only its standard library, calling Sarvam’s cloud API. Prices, job lists and thresholds sit in [config.json](config.json), so a rule can change without rewriting the [router](router.py). I tested only on Sarvam’s cloud. The rest is a plan.

- **Inside a customer VPC** (the bank’s private area in a cloud): run several copies of the router, so one failure does not stop work. Use private connections to the models. Remove personal details from logs, limit who can read them and delete them on schedule.
- **Air-gapped** (no internet connection): keep models, monitoring and alerts on site. Bring in signed updates and rerun the quality test before switching. Confirm with Sarvam which models it can supply there [[4]](#sources) [[6]](#sources).
- **The cost case changes.** With reserved GPUs the bank may pay whether they are busy or idle, so fewer tokens may not mean a smaller bill. I would measure useful requests per GPU-hour, waiting time at peak and quality.

## Part 2: Monthly economics

**Customer volume:** 50 million input and 10 million output tokens a month.

| The four numbers | Working | Answer |
|---|---|---:|
| 1. Always cheapest (105B) | 50 × ₹10 + 10 × ₹25 | **₹750** |
| 2. Always most expensive (GLM 5.3) | 50 × ₹126 + 10 × ₹390 | **₹10,200** |
| 3. My router (V2) | 105B ₹340.31 + Flash ₹644.21 + Prism ₹100.35, rounded | **₹1,084.86** |
| 4. Saved against GLM 5.3 | (10,200 − 1,084.86) ÷ 10,200 | **89.4%** |

For the router, I took each model’s share of tokens in the final test and applied it to this volume ([full working](EVIDENCE.md#how-the-routers-monthly-bill-is-built)).

**Assumptions.** The bank’s mix of work matches my test. Prices exclude GST and cache discounts. Output includes hidden reasoning tokens. These are customer list prices; I do not know Sarvam’s costs or margins.

**Why V2 saves 30% per request against Flash but only 3.6% here.** 105B tends to write shorter answers for the same job. This sum fixes output at 10 million tokens, which removes that advantage.

**If 105B’s price doubled** and the routes stayed the same, V2 would cost ₹1,425.17: still 86% below GLM 5.3, but above Flash. I would then move the simple jobs to Flash.

**If the bank uses an outside top model.** At OpenAI’s list price [[9]](#sources) and ₹94 per dollar [[10]](#sources), GPT-6.3 Astra would cost ₹75,200 a month, or ₹37,600 through its half-price batch service. V2 would cost 98.6% or 97.1% less. This compares price only. I did not test GPT’s quality, and models count tokens differently, so my headline stays at 89.4%.

## Part 3: Business questions

**1. Pricing for a ₹2 crore a year BFSI account**

I’d offer a platform subscription with a committed usage pool, a price for overages and a quarterly capacity review. The bank gets a predictable bill. Sarvam can lower inference costs while keeping subscription revenue. At 10 lakh summaries per month, each using 1,500 input and 300 output tokens, Flash alone costs about ₹4.05 lakh a year at these rates. I’d quote ₹2 crore only if the bank also needs private capacity, integration, audit reporting and support across workloads. Before signing, I’d cost those commitments under peak loads and an adverse mix of models to check gross margin.

**2. Routing shrinks the tokens we bill. Build it anyway?**

Yes. A competitor that controls routing can turn Sarvam into just another supplier. The product should give the buyer ongoing evidence about which models qualify, with controls for spend and quality. Cheaper inference might also let a bank summarise all calls instead of a sample. I’d test that hypothesis over two quarters by tracking completed jobs, gross profit per account and expansion into new workflows. If volume growth fails to offset lower usage revenue, I’d charge for controls and support. A subscription protects revenue only if we also manage delivery costs.

**3. Saves 55%, adds 120ms at p95, loses 3% on the hardest tenth. Wrong for whom?**

It is wrong for live voice agents, where a slower tail breaks the conversation. It is also wrong for fraud, credit or claims decisions, where the hardest tenth matters most. I’d start with after-call work that a person can review. The contract should list the jobs, chosen by the bank, that never go to a cheaper model. It should set a p95 limit for each workload, with a switch to bypass the router. It also needs a quality floor for the hardest tenth, measured on a test set agreed before launch, with critical errors counted separately. Include notice before model changes, a return to the last approved model and service credits for missed commitments.

**4. “We will just send everything to the frontier model and eat the cost.”**

I’d first ask, “When you picked that model, which cheaper ones did you test on your own requests, and what did they get wrong?”

“Keeping the approved model makes sense when a mistake would cost more than the saving. At 10 lakh call summaries a month, moving from GLM 5.3 to Flash would save about ₹2.7 lakh a month at list prices, and a router adds only a modest saving beyond that. Let’s run both options in parallel on your calls for two weeks, keep production unchanged, and switch only the jobs your reviewers approve.”

**5. Where does Sarvam win or lose against OpenRouter, Not Diamond, Martian and hyperscalers?**

Sarvam wins where a bank needs Indian-language work and control over where its data runs. It has its own Indian-language models and offers private deployment [[4]](#sources), which the bank should check against RBI’s outsourcing rules [[3]](#sources). AWS says its prompt routing is optimised only for English [[1]](#sources). That gives us an opening, not proof, so I’d invite rivals to the same Hindi and Hinglish test.

Sarvam loses on choice and neutrality. OpenRouter and Microsoft offer far more models [[2]](#sources) [[5]](#sources), and OpenRouter adds no fee for automatic routing, so I wouldn’t sell routing alone. We also sell models, so buyers may doubt our advice. I’d let the bank choose the allowed models, see every decision and score the results itself.

**7. One Indian segment, first workload, proof and the path to ₹10 crore**

I’d start with private banks and large NBFCs, on after-call summaries and complaint labels. First, the bank’s QA team agrees the test set and pass marks. Then we run one week of redacted live calls through their approved model, 105B, Flash and V2 in parallel, while production stays unchanged. By the end of week two, the QA team has scored 500 cases blind, including wrong tags and suspected fraud. I need at least 50% lower cost than their current top model, no quality loss on agreed groups, no critical misses and QA sign-off. One workflow then becomes an annual contract. Summaries alone won’t justify ₹2 crore, so each account must add document work, private capacity and support. Five accounts at ₹2 crore a year reach ₹10 crore.

**8. Quality drops on the most valuable 5% of queries, and users notice first**

First, stop the damage. Move that group back to the last approved model the same day. Acknowledge the problem within an hour of the bank’s report, name one owner and share the cause within 48 hours. Use the logs to find affected cases, recheck them with the bank and apply any credits owed. Before routing resumes, add the failures to the regular test and get the bank’s sign-off. To catch the next drop first, re-score a sample of these queries every day and alert both teams when this group falls, because an overall average can hide it. Review repeat incidents and human review time with the bank every quarter.

## Notes

- **Check my numbers offline, for free:** `python economics.py results/heldout_v3_20261225_030630.jsonl`. All commands, logs and further tests are in [EVIDENCE.md](EVIDENCE.md).
- The brief gives both a week and 24 hours, and its questions jump from 5 to 7. I kept its numbering.
- Cursor’s per-request selection [[7]](#sources) informed V1. Ramp’s approved models, fallback and spending controls [[8]](#sources) informed the job lists and backup.
- I used Claude and Codex to help build, test and write this. A draft from Sarvam’s Indus gave me ideas for the outside price comparison and for questions 3, 7 and 8. All the customer examples and bank policies I wrote are synthetic.

## Sources

Read on 24 December 2026 unless noted. Sources 1, 2, 4 and 5 were checked again on 27 December.

1. [AWS: Bedrock intelligent prompt routing](https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-routing.html)
2. [OpenRouter: Auto Router](https://openrouter.ai/docs/guides/routing/routers/auto-router) and [pricing](https://openrouter.ai/pricing)
3. [RBI: Outsourcing of IT Services Directions, 2023](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12486), sections 16(7) and 16(13)
4. [Sarvam: Trust center](https://www.sarvam.ai/trust-center)
5. [Microsoft: Foundry model router](https://learn.microsoft.com/en-us/azure/ai-foundry/openai/concepts/model-router)
6. [Sarvam: Self-hosted introduction](https://docs.sarvam.ai/api/self-hosted/introduction.md)
7. [Cursor: Router](https://cursor.com/blog/router)
8. [Ramp Router](https://router.com) and [FAQ](https://router.com/faq)
9. [OpenAI: API pricing](https://developers.openai.com/api/docs/pricing), read 26 December 2026. Standard price for requests of up to 272,000 input tokens, and batch price
10. [Sarvam: Token Factory pricing](https://www.sarvam.ai/token-factory/pricing), read 26 December 2026
