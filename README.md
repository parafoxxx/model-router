# Model Router for an Indian bank's call centre

Take-home assignment for Sarvam's GTM & Strategy team. By Mukund, December 2026.

## The short version

- **The router cuts the bill by 78% against sending everything to the top model**, from Rs 10,200 to Rs 2,232 a month at the brief's volume.
- **But one mid-priced model beat it.** Always using GLM 5.3 Flash was cheaper, faster and scored slightly higher in my test.
- **Why:** routing pays only when the price gap between models is much bigger than the cost of checking each request. Between Sarvam 105B and Flash, it isn't.
- **So I would sell this honestly:** first use the test to move a customer off the top model. Then charge for the control around it: proof, fallback, an audit trail and freedom to switch models. I would not sell it as a cheaper bill than Flash.

| Setup (40 held-out prompts x 3 runs) | Cost per 1,000 requests | p95 latency | Quality | Quality, hard prompts |
|---|---|---|---|---|
| Always cheapest: Sarvam 105B | Rs 1.91 | 0.99s | 83.8% | 25.0% |
| **Always frontier: GLM 5.3** | Rs 40.86 | 2.57s | 97.7% | 100% |
| **My router** | **Rs 6.30** | **1.34s** | **95.8%** | **94.4%** |
| *Extra check:* always GLM 5.3 Flash | Rs 4.54 | 1.17s | 98.5% | 100% |
| *Extra check:* keyword rules, no Prism | Rs 3.40 | 1.15s | 94.4% | 94.4% |

Router figures include Prism's cost and time. "Frontier" here means GLM 5.3, the most expensive model I tested on Sarvam's serverless platform, not an outside model.

---

## Part 1: The router

### Routing policy
Every request first goes to Sarvam Prism, which rates its difficulty and risk. **Simple** requests go to Sarvam 105B. **Medium** or **hard** requests, and anything Prism is unsure about, go to GLM 5.3 Flash. Only requests that are both **hard and high-risk**, such as deciding fraud liability, go to GLM 5.3. When in doubt, the router moves up, because a wrong answer costs a bank more than a few paise.

| Model | Job | Input / output, Rs per 1M tokens |
|---|---|---|
| Sarvam Prism | Rates each request | 4 / 0 |
| Sarvam 105B (thinking off) | Labels, extraction, short translation | 10 / 25 |
| GLM 5.3 Flash | Summaries, replies, policy sums | 13.5 / 45 |
| GLM 5.3 | Hard and high-risk only | 126 / 390 |
| Gemma 4 | Marks answers, never writes them | 35 / 90 |

Prices: [Sarvam's pricing page](https://docs.sarvam.ai/api/getting-started/pricing), 24 December 2026, excluding GST.

### When something goes wrong
- **Timeout, error, empty or cut-off answer:** try the next model up once. If that fails too, return an error and flag it for a person.
- **Refusal:** treated the same way, unless Prism also thinks the request is unsafe. Then the refusal stands. We don't shop around for a model willing to help with fraud.
- **Prism fails:** simple keyword rules choose the model, so the router never blocks a request.

No router request needed a fallback in the final run, so I tested these paths with simulated failures (`python test_router.py`). A timed-out call returns no token count, so its cost would be logged as zero.

### What gets logged
One real entry, shortened. Full logs are in [`results/`](results/).

```json
{"id": "h36", "route": "glm5.3", "reason": "hard (0.80) and high risk (0.96)", "text": "ZERO",
 "tokens_in": 104, "tokens_out": 49, "cost_rs": 0.033262, "latency_s": 1.299, "quality": 1.0,
 "fallback": false, "router": {"latency_s": 0.153, "tokens_in": 262, "cost_rs": 0.001048}}
```

### How I tested it
- **Prompts:** 60 invented call-centre requests in Hindi, Hinglish and English. I tuned on 20 and committed the other 40 to Git before running them. The mix is my assumption: 60% easy, 25% medium, 15% hard.
- **Scoring:** code checks the 25 prompts with one right answer. Gemma marks the 15 open ones without being told which model wrote them.
- **Extra baselines:** a careful buyer would ask "why not just use Flash?" and "why not simple rules?", so I tested both.
- **Hand check of the AI judge:** _PENDING: 18 answers to mark._

### What the results say
1. **The cheapest model is not safe alone.** Sarvam 105B scored 95.8% on easy prompts but 25% on hard ones. Some of that is format: on one prompt it gave the right label but added its working, which I count as a failure because a bank's system could not read it.
2. **The most expensive model did not earn its price.** GLM 5.3 and Flash both scored 100% on hard prompts. On eight tougher sums used during tuning, Flash got 22 of 24 and GLM 5.3 got 21.
3. **My router lost points in few places.** The largest loss was one Hinglish complaint about unwanted loan *sales calls*, which 105B labelled as a loan *repayment* problem all three times. Prism had rated it simple with 0.92 confidence.
4. **Prism did not clearly beat keyword rules.** I wrote both the prompts and the rules, though, so the rules had an unfair advantage. Real traffic would be a fairer test.

**My first policy was worse.** It sent every hard request to GLM 5.3 and cost Rs 22.82 per 1,000 on the tuning set. The current one cost Rs 7.11 on the same prompts. I changed it before the final run and changed nothing after.

### What my quality score does not capture
- Real customers: the prompts are invented, short and single-turn.
- Small differences: with 40 prompts, one is worth 2.5 points, so gaps of 1–3 points prove little. The p95 is only indicative too.
- Whether the customer's problem was solved.
- Judge mistakes, especially in Hindi and Hinglish.
- A scoring fault I found afterwards: one router answer refused a fraud request correctly in Hinglish, but my check missed the wording. I left the score as it was. Corrected, the router would be at 96.7% overall and 100% on hard prompts.
- The cost of switching models mid-conversation, when discounts on repeated text can be lost. Cursor counts this; I don't.

### Trade-offs I considered and dropped
| Option | Why not |
|---|---|
| Ask a chat model to pick the route | Slower and costlier than Prism, and its answer has to be parsed |
| Try the cheap model first, then check its answer | Two calls for every hard request, and the check can be wrong too |
| Train my own classifier | Needs real labelled traffic, which I don't have |
| Give simple but high-risk requests to GLM 5.3 | No sign it was more accurate, at about nine times the price |
| Remove GLM 5.3 completely | It is about a third of the router's monthly bill with no proven gain, but it gives a bank a stronger model for liability decisions. I would let the customer decide |

### Running it in a customer's VPC or an air-gapped site
- **What moves:** the router is a small Python service with no outside packages. It needs the models, Prism, a config file and a log store inside the customer's network.
- **What changes:** cost becomes fixed GPU capacity, not tokens. Routing then helps by freeing up GPUs, so I would measure requests per GPU rather than rupees per token.
- **How to scale:** run several copies of the router behind a load balancer, set a queue limit for each model, and send overflow to the next model up.
- **Updates:** no internet means no live monitoring. Models, prices and test sets would arrive as signed releases, and the test set must pass before each one goes live.
- **To confirm with Sarvam:** the trust center says the whole stack can run in a VPC or air-gapped [[4]](#sources), but the self-hosting docs I read list only speech and vision models [[6]](#sources). I would check that 105B, Prism and GLM are available there before promising it.

### Run it yourself
Needs Python 3.12 and a Sarvam API key. No packages to install.

```bash
cp .env.example .env                                     # then add your key
python test_router.py                                    # free, no key needed
python run_eval.py --split tuning --limit 3              # small live test
python run_eval.py --split heldout --runs 3              # about 5 minutes, about Rs 10
python economics.py results/heldout_20261224_195517.jsonl
```

**For anyone using the 105B API:** the docs say `reasoning_effort: null` turns thinking off. On `/v2/chat/completions` it did not when I tested it; the string `"none"` did. On one label, output fell from 238 tokens to 4.

---

## Part 2: The economics

A customer sending 50 million input and 10 million output tokens a month:

| | Rs a month |
|---|---|
| 1. Always cheapest (Sarvam 105B) | **750** |
| 2. Always frontier (GLM 5.3) | **10,200** |
| 3. My router, including Rs 525 for Prism | **2,232** |
| 4. **Saved against frontier** | **78.1%** |
| *For comparison: always GLM 5.3 Flash* | *1,125 (89% saved)* |

**Assumptions:** list prices, no GST, no caching discounts. The 10 million output tokens include hidden reasoning tokens. The split between models is the one measured in the final run, by tokens. Prism reads 2.6 tokens for every input token because my prompts are short and it also reads its own questions; longer requests would lower that. These are the customer's prices, not Sarvam's costs, which I don't know.

**What I take from this**
1. **Check the price gap before selling a router.** Prism costs Rs 4 per million tokens. Moving input from Flash to 105B saves only Rs 3.50. Even if *every* request went to 105B, and Prism read each input just once, the bill would be Rs 950 against Rs 1,125 for Flash: 16% less at most. Against GLM 5.3, the gap is wide enough for routing to pay easily.
2. **The brief's customer is too small to sell savings to.** The most anyone can save is Rs 9,450 a month. A Rs 2 crore account, on tokens alone at GLM 5.3 prices, would need about 163 times this volume. At my router's prices, about 750 times.
3. **105B's introductory price runs only to the end of 2026.** Above 1.5 times today's price, Flash becomes cheaper for this workload. At double, my router would cost Rs 2,555 and still save 75% against GLM 5.3. Prices sit in `config.json`, so switching is a settings change.

---

## Part 3: The business questions

*The brief's numbering goes 5, 7, 8. There is no question 6, so I have kept its numbering.*

**1. Pricing for a ₹2 crore a year BFSI account**

A platform subscription with a committed usage allowance: a fixed fee for the router, reporting and support, plus a prepaid pool of tokens with an agreed rate beyond it. Procurement gets one predictable number. We stop losing revenue each time routing works. Pass-through plus margin punishes us for saving the customer money, and Ramp has said it will add no token markup from January 2027, so a markup is hard to defend. A blended rate leaves us exposed if the traffic turns harder. Outcome pricing invites arguments over what caused the outcome. The risk I accept is sizing the pool wrongly, so I would reset it after the first quarter.

**2. Routing shrinks the tokens we bill. Build it anyway?**

Yes. The saving exists whether or not we offer it, and if a competitor's router delivers it, they control which models get called and our own become one option on their list. Routing also makes new work affordable: a bank that summarises a sample of calls at frontier prices could cover far more of them at a fraction of the cost. That growth is a hypothesis, so I would track it: total tokens per account, before and after. If volume has not grown enough to offset the lower rate within two quarters, the router should be a paid control feature, not a free one. Pricing by subscription (question 1) protects us meanwhile.

**3. Saves 55%, adds 120ms at p95, loses 3% on the hardest tenth. Wrong for whom?**

Wrong for live voice agents, where 120ms is added to every turn, and for anyone whose hardest tenth is where the money or liability sits: fraud decisions, credit eligibility, medical or legal advice. Fine for call summaries, tagging and overnight document work. In the contract I would put: a list of request types that are never routed down; a quality floor measured on the **hardest tenth separately**, using a test set the customer owns; a p95 latency limit; service credits if either is missed; notice before any model change; and a switch that sends everything to the approved model. An average quality promise would hide exactly this problem.

**4. "We will just send everything to the frontier model and eat the cost."**

"That is a sensible choice while volume is small, and I would not ask you to give up quality to save money. But in my test the most expensive model was not measurably better than one costing about a ninth as much, so you may be paying for safety you are not getting. Let us run your own traffic through both for two weeks, changing nothing in production, and if the frontier model wins, keep it."

*Discovery question:* "When you chose this model, which cheaper ones did you test on your own requests, and what did they get wrong?"

**5. OpenRouter, Not Diamond, Martian, hyperscalers: where do we win and lose?**

**Win:** Indian languages, and where the system runs. AWS says its prompt routing is "only optimized for English prompts" [[1]](#sources). OpenRouter lists global, US and EU regions, not India [[2]](#sources). RBI's IT outsourcing directions expect contracts to cover data storage in India and audit rights [[3]](#sources), and Sarvam says it can deploy inside a customer's VPC or air-gapped [[4]](#sources). **Lose:** breadth, since Microsoft routes across 45 models [[5]](#sources); price, since OpenRouter charges nothing extra for auto-routing; and neutrality, since we sell some of the models we route to. We should answer that last one by showing customers the evidence for every route. I found little public detail on Martian's current product.

**7. One Indian segment: first workload, proof, and the path to ₹10 crore**

**Segment:** private banks and large NBFCs. **First workload:** after-call summaries and complaint tagging. It is high volume and mixed-language, no customer is waiting, and a person can catch mistakes. **Proof by end of week two:** on 500 of the bank's own redacted calls, marked by its own team, quality no worse than today's model, at least 50% lower cost, and no serious error on complaints that carry regulatory risk. **To ₹10 crore:** tokens alone will not get there (see Part 2). It takes about five accounts at ₹2 crore, each growing from summaries into voice agents, document processing and a private deployment. The first bank's audit pack becomes the sales tool for the next four.

**8. Quality quietly drops on the most valuable 5% of queries, and users notice first**

**First day:** send those queries back to the last known good model, before finding the cause. Tell the customer what happened, which requests were affected and when it began, using the log. **First week:** re-check the affected answers with their team, apply the contract's service credits without being asked, and share the cause in writing. **So it does not recur:** have the customer name its valuable 5%, and track that group separately, because the average hid this. Run a fixed test set every day and after each model change, shadow-check a sample against the top model, and alert both teams. Customers can forgive a fault. They leave when they find it before we do and we argue.

---

## What I would do next
1. Run the same test on 500 real, redacted requests from one customer, marked by its own team.
2. Remove the GLM 5.3 route unless that test shows it is more accurate.
3. Test on long documents and multi-turn chats, where Prism's share of the cost should fall.

## Notes and assumptions
- **Scope:** I was asked to focus on the model router. I read that as this whole document and answered all three parts.
- **Unclear points:** the brief gives both one week and 24 hours, and has no question 6. It asks for "four numbers", which I read as three monthly costs and the saving.
- **What I took from others:** Cursor classifies each request before a model runs and lets customers choose a mode [[7]](#sources). Ramp gives teams approved models, spend limits and fallbacks [[8]](#sources). My version combines a classifier with rules a bank can read.
- **AI use:** I built this with Claude, which wrote much of the code and helped draft the text. All customer data is invented.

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
