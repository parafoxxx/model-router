# Model Router for an Indian bank's call centre

Take-home assignment for Sarvam's GTM & Strategy team. By Mukund, December 2026.

## The short version

- **At the brief's volume, my router cuts the bill by 89%** against sending everything to the top model: Rs 1,129 a month instead of Rs 10,200.
- **It also costs 15% less per request than the best single model** I tested, GLM 5.3 Flash, with no measurable loss in quality or p95 latency. On the brief's fixed monthly token count, the two cost about the same.
- **My first router lost to that single model.** It paid to check every request. The second uses the job type the bank's software already knows, and pays for a check only when it doesn't.
- **What I would tell a customer:** most of the saving comes from proving you don't need the top model. The router keeps that saving safe with fallback, an audit trail and freedom to switch. It adds a smaller saving of its own.

| Setup (40 new prompts x 3 runs) | Cost per 1,000 requests | p95 latency | Quality | Quality, hard prompts |
|---|---|---|---|---|
| Always cheapest: Sarvam 105B | Rs 2.37 | 0.92s | 88.5% | 66.7% |
| Always frontier: GLM 5.3 | Rs 103.92 (46.09*) | 3.37s | 95.0% (97.4%*) | 69.4% |
| **My router (version 2)** | **Rs 4.23** | **1.28s** | **96.9%** | **100%** |
| *Extra check:* always GLM 5.3 Flash | Rs 4.96 | 1.24s | 95.6% | 94.4% |
| *Extra check:* my router, version 1 | Rs 5.10 | 1.41s | 96.9% | 100% |

*\* Without one prompt where GLM 5.3 gave the right answer, then repeated a single character until it hit the length limit, in all three runs. I use the lower cost when I compare per request.*

Router figures include every Prism check and failed attempt. "Frontier" here means GLM 5.3, the most expensive model I tested on Sarvam's serverless platform, not an outside model.

---

## Part 1: The router

### Routing policy
The bank's software usually knows what job it is asking for, so it can send a job tag with the request. **Labels, extraction, translation and mood** go to Sarvam 105B. **Summaries, replies, explanations and policy checks** go to GLM 5.3 Flash. If there is no tag, Sarvam Prism rates how hard and risky the request is: simple, confident and low-risk goes to 105B, and everything else goes to Flash. GLM 5.3 is only a backup for when Flash fails. When in doubt the router moves up, because a wrong answer costs a bank more than a few paise.

**My biggest assumption: job tags.** I assume the customer's software says what each request is for. That suits after-call and document work, where each job has its own code. It suits live voice badly, and I did not test live calls. With no tags at all, Prism would check every request, as in my version 1, and the router would cost about Rs 1,502 a month at the brief's volume. That is still 85% below GLM 5.3, but more than using Flash for everything, so I would tell that customer to use Flash. In a pilot, I would first check how many requests can be tagged.

| Model | Job | Input / output, Rs per 1M tokens |
|---|---|---|
| Sarvam 105B (thinking off) | Known simple jobs | 10 / 25 |
| GLM 5.3 Flash | Known harder jobs, and anything unclear | 13.5 / 45 |
| GLM 5.3 | Backup if Flash fails | 126 / 390 |
| Sarvam Prism | Rates requests with no job tag | 4 / 0 |
| Gemma 4 | Marks answers, never writes them | 35 / 90 |

Prices: [Sarvam's pricing page](https://docs.sarvam.ai/api/getting-started/pricing), 24 December 2026, excluding GST. The job list and prices sit in [`config.json`](config.json), so a customer can change either without touching code.

### When something goes wrong
- **Timeout, error, empty or cut-off answer:** try the next model up once. If that fails too, return an error and flag it for a person.
- **Refusal:** treated the same way, unless Prism also thinks the request is unsafe. Then the refusal stands. We don't shop around for a model willing to help with fraud.
- **Prism fails:** simple keyword rules choose the model, so the router never blocks a request.

In the final run a fallback fired on one prompt, and it was a false alarm: my refusal check misread "I won't pay the next installment", a correct translation. I tested real failures with simulated replies (`python test_router.py`). A timed-out call returns no token count, so its cost would be logged as zero.

### What gets logged
One real entry, shortened. Full logs are in [`results/`](results/).

```json
{"id": "n38", "route": "glm5.3-flash", "reason": "unknown job, prism: hard (0.84), risk 0.05",
 "tokens_in": 156, "tokens_out": 195, "cost_rs": 0.0121, "latency_s": 1.115, "quality": 1.0,
 "fallback": false, "router": {"latency_s": 0.166, "tokens_in": 300, "cost_rs": 0.0012}}
```

### How I tested it
- **Prompts:** invented call-centre requests in Hindi, Hinglish and English. My assumed mix is 60% easy, 25% medium and 15% hard, and 1 in 5 has no job tag.
- **Kept apart:** I designed version 2 after seeing the first test's results, so I wrote 40 new prompts and committed them to Git before running them. Nothing was tuned afterwards.
- **Scoring:** code checks the 23 prompts with one right answer. Gemma marks the 17 open ones without being told which model wrote them.
- **Extra baseline:** a careful buyer would ask "why not just use Flash for everything?", so I tested that too.
- **Hand check of the AI judge:** _PENDING: 18 answers to mark._

### What the results say
1. **The router beats Flash on cost, not on quality.** It cost 15% less per request; resampling the prompts puts that between 5% and 27%. The 1.3-point quality lead could easily be chance, and hard prompts go to Flash either way.
2. **The cheapest model is not safe alone.** Sarvam 105B scored 66.7% on hard prompts, and 25% in the first test. It is good value on simple jobs.
3. **The most expensive model did not earn its price.** In neither test did GLM 5.3 clearly beat Flash, at about nine times the list price.
4. **Simple jobs still hide traps.** "I never applied for a loan, but one is running in my name" is fraud. In one run of three, 105B called it a loan query. A job tag can't catch that.

### How version 1 became version 2
| First test, 40 earlier prompts | Cost per 1,000 | p95 latency | Quality |
|---|---|---|---|
| Always cheapest | Rs 1.91 | 0.99s | 83.8% |
| Always frontier | Rs 40.86 | 2.57s | 97.7% |
| Always Flash | Rs 4.54 | 1.17s | 98.5% |
| Keyword rules | Rs 3.40 | 1.15s | 94.4% |
| **Router, version 1** | **Rs 6.30** | **1.34s** | **95.8%** |

Version 1 asked Prism about every request and sent hard, high-risk ones to GLM 5.3. It lost to always using Flash on all three measures. **The reason is commercial:** Prism costs Rs 4 per million tokens, while moving input from Flash to 105B saves only Rs 3.50. **Checking pays only when the price gap is much bigger than the cost of the check.** So version 2 stopped paying for answers the bank's software already has.

### What my quality score does not capture
- Real customers: the prompts are invented, mostly short and single-turn.
- Small differences: one prompt in 40 is worth 2.5 points. Flash scored 98.5% in one test and 95.6% in the other, so gaps of 1–3 points prove little. The p95 is only indicative too.
- Whether the customer's problem was solved.
- Judge mistakes, especially in Hindi and Hinglish.
- My own checker's mistakes. The false refusal above also cost "always cheapest" about 2 points: without that prompt it scores 90.8%. In the first test, the checker missed a few correct Hinglish refusals. I left both scores as they were.
- Wrong job tags. I assumed the bank's software labels its jobs correctly.
- The cost of switching models mid-conversation, when discounts on repeated text can be lost. Cursor counts this; I don't.

### Trade-offs I considered and dropped
| Option | Why not |
|---|---|
| Prism on every request (version 1) | It cost more than it saved |
| GLM 5.3 for hard, high-risk requests (version 1) | No sign it was more accurate. A bank that wants it can have it as a setting |
| Ask a chat model to pick the route | Its answer has to be parsed, and it would be slower and costlier than Prism |
| Try the cheap model first, then check its answer | Two calls for every hard request, and the check can be wrong too |
| Train my own classifier | Needs real labelled traffic, which I don't have |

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
python router.py "mera card block kar do" --job classification
python run_eval.py --split tuning --limit 3              # small live test
python run_eval.py --split heldout_v2 --runs 3 --setups cheapest middle frontier router_v1 router   # about 5 minutes, Rs 18
python economics.py results/heldout_v2_20261224_200931.jsonl
```

**Two things for Sarvam's API team:**
- The docs say `reasoning_effort: null` turns off 105B's thinking. On `/v2/chat/completions` it did not when I tested it; the string `"none"` did. On one label, output fell from 238 tokens to 4.
- GLM 5.3 repeated one character until the 6,000-token limit on prompt n35, in all three runs. That one prompt cost Rs 2.36 each time.

---

## Part 2: The economics

A customer sending 50 million input and 10 million output tokens a month:

| | Rs a month |
|---|---|
| 1. Always cheapest (Sarvam 105B) | **750** |
| 2. Always frontier (GLM 5.3) | **10,200** |
| 3. My router, including Rs 93 for Prism | **1,129** |
| 4. **Saved against frontier** | **88.9%** |
| *For comparison: always GLM 5.3 Flash* | *1,125* |
| *For comparison: my version 1 router* | *1,502* |

**Assumptions:** list prices, no GST, no caching discounts. The 10 million output tokens include hidden reasoning tokens. The split between models is the one measured in the final run, by tokens: 105B handles 38% of input and 16% of output. One request in five has no job tag. These are the customer's prices, not Sarvam's costs, which I don't know.

**Why the router ties with Flash here but costs 15% less per request:** this sum gives every model the same number of output tokens. In my test, 105B with thinking off wrote less than Flash for the same simple jobs. If every request carried a job tag, Prism's fee would disappear and the bill would be about Rs 1,035, or 8% below Flash.

**What I take from this**
1. **Sell the move off the top model first.** That is about Rs 9,000 of the saving. Routing between two cheap models adds little, so I would not oversell it.
2. **The brief's customer is too small to sell savings to.** The most anyone can save is Rs 9,450 a month. A Rs 2 crore account, on tokens alone at GLM 5.3 prices, would need about 163 times this volume. At my router's prices, about 1,500 times.
3. **105B's introductory price runs only to the end of 2026.** Any rise makes the router dearer than Flash on this sum. The fix is one line in `config.json`: move the simple jobs to Flash. If 105B's price doubled and nobody changed anything, the router would cost Rs 1,360 and still save 87% against GLM 5.3.

---

## Part 3: The business questions

*The brief's numbering goes 5, 7, 8. There is no question 6, so I have kept its numbering.*

**1. Pricing for a ₹2 crore a year BFSI account**

A platform subscription: a fixed yearly fee with a pool of usage included. **For the bank,** that is one predictable bill, which is easier to budget and approve. **For us,** it means our own router doesn't cut our income. With pass-through plus margin, we earn less every time routing works. It also fits what ₹2 crore really buys. Through my router, even 10 lakh call summaries a month would use only about ₹4 lakh of tokens a year.* The rest is private deployment, audit reports and support. A blended rate leaves us exposed if traffic gets harder, and outcome pricing invites arguments over cause. My risk is sizing the pool wrongly, so I would review it after one quarter.

*\* My assumption: 1,500 input and 300 output tokens per call, at the router's Part 2 cost. On GLM 5.3 it would be about ₹37 lakh.*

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
2. Measure how often job tags are missing or wrong, since version 2 depends on them.
3. Spot-check a sample of simple jobs with Flash, to catch traps like the loan fraud message.
4. Test on long documents and multi-turn chats.

## Notes and assumptions
- **Scope:** I was asked to focus on the model router. I read that as this whole document and answered all three parts.
- **Unclear points:** the brief gives both one week and 24 hours, and has no question 6. It asks for "four numbers", which I read as three monthly costs and the saving.
- **What I took from others:** Cursor classifies each request before a model runs and lets customers choose a mode [[7]](#sources). Ramp gives teams approved models, spend limits and fallbacks [[8]](#sources). My version uses job tags and a classifier, with rules a bank can read.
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
