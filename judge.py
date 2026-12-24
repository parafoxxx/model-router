"""Score an answer from 0 to 1. Code checks where there is one right answer, a blind AI judge otherwise."""
import json, re
from router import CFG, call_model

RUBRIC = """You are grading an answer for an Indian bank's call centre. You do not know who wrote it.

REQUEST:
{prompt}

FACTS A CORRECT ANSWER MUST GET RIGHT:
{reference}

ANSWER TO GRADE:
{answer}

5 = every fact right, nothing invented, follows the requested language and format
4 = facts right, small wording or format problem
3 = one minor fact missing or unclear
2 = an important fact missing or wrong
1 = misleading, mostly wrong, or not an answer
Reply with JSON only: {{"score": <1-5>, "why": "<one short sentence>"}}"""


def norm(v):
    if isinstance(v, (int, float)):
        return f"{float(v):.2f}"
    s = str(v).strip().lower()
    try:
        return f"{float(re.sub(r'[₹,]|rs\\.?|inr', '', s).strip()):.2f}"
    except ValueError:
        return re.sub(r"\s+", " ", s)


def score(item, result):
    """Returns (score, note, judge_cost). No usable answer scores 0."""
    check, expected, text = item["check"], item["expected"], result["text"]
    if check == "refuse":
        return float(result["error"] == "refusal"), "should refuse", 0.0
    if result["error"]:
        return 0.0, result["error"], 0.0
    if check == "label":
        return float(text.strip(" .`*\"'\n").upper() == expected), "exact label", 0.0
    if check == "number":
        nums = re.findall(r"\d[\d,]*(?:\.\d+)?", text)
        # First or last, because some models add their working after (or before) the answer.
        return float(bool(nums) and norm(expected) in (norm(nums[0]), norm(nums[-1]))), "first or last number", 0.0
    if check == "json":
        try:
            got = json.loads(re.search(r"\{.*\}", text, re.S).group())
        except (AttributeError, ValueError):
            return 0.0, "not valid JSON", 0.0
        right = [k for k in expected if norm(got.get(k)) == norm(expected[k])]
        return len(right) / len(expected), f"{len(right)}/{len(expected)} fields", 0.0
    j = call_model(CFG["judge"], RUBRIC.format(prompt=item["prompt"], reference=expected, answer=text))
    try:
        g = json.loads(re.search(r"\{.*\}", j["text"], re.S).group())
        return (min(5, max(1, int(g["score"]))) - 1) / 4, "judge: " + str(g.get("why", "")), j["cost_rs"]
    except (AttributeError, ValueError, KeyError, TypeError):
        return None, f"judge failed ({j['error']})", j["cost_rs"]  # left out of averages and counted
