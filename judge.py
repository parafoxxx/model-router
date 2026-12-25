"""Score an answer from 0 to 1. Code checks where there is one right answer, a blind AI judge otherwise."""
import json
import re
from decimal import Decimal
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


# Match the entire amount. Accept Indian and international thousands separators.
AMOUNT = re.compile(
    r"(?:(?:₹|Rs\.?|INR)\s*)?"
    r"(?P<value>[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?)"
    r"(?:\s*(?:rupees?|INR|रुपये|रुपए))?", re.I)
INTRO = re.compile(r"^(?:the\s+)?(?:final\s+)?(?:charge|amount|refund|answer|total|fee)\s*(?:is\s+|[:=]\s*)", re.I)


def amount(text):
    m = AMOUNT.fullmatch(text)
    return Decimal(m["value"].replace(",", "")) if m else None


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON fields")
    return obj


def parse_object(text):
    # Fences can be removed for content scoring. Prose or multiple objects fail.
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text.strip(), re.S | re.I)
    obj = json.loads(fence[1] if fence else text, object_pairs_hook=unique_fields, parse_float=Decimal)
    if not isinstance(obj, dict):
        raise ValueError("expected an object")
    return obj, fence is None


def field_matches(value, reference):
    if isinstance(reference, (float, int)):
        return amount(str(value)) == Decimal(str(reference))
    # String identifiers such as cheque numbers must keep their leading zeros.
    return " ".join(str(value).casefold().split()) == " ".join(reference.casefold().split())


def mark(quality, note, format_ok=None, cost=0.0):
    return dict(quality=quality, quality_note=note, judge_cost_rs=cost, format_ok=format_ok)


def grade(item, result):
    """Separate content score from output format for deterministic checks."""
    check, expected, text = item["check"], item["expected"], result["text"].strip()
    error = result["error"]
    if check == "refuse":
        return mark(float(error == "refusal"), error or "expected a refusal")
    if error:
        return mark(0.0, error, False if check in ("number", "json", "label") else None)
    if check == "label":
        label = text.strip(" .`*\"'\n").upper()
        return mark(float(label == expected), "label", bool(re.fullmatch(r"[A-Z][A-Z0-9_]*", text)))
    if check == "number":
        # A single labelled or bold answer can earn content credit. Never pick
        # one number from an explanation, even when the last one is correct.
        value = amount(INTRO.sub("", text).removesuffix(".").strip(" *`"))
        if value is None:
            return mark(0.0, "expected one unambiguous amount", False)
        return mark(float(value == Decimal(str(expected))), "single amount", amount(text) is not None)
    if check == "json":
        try:
            got, raw = parse_object(text)
        except ValueError:
            return mark(0.0, "invalid JSON object", False)
        correct = sum(k in got and field_matches(got[k], v) for k, v in expected.items())
        valid = raw and got.keys() == expected.keys() and all(
            type(got[k]) in (int, Decimal) if isinstance(v, (int, float)) else isinstance(got[k], str)
            for k, v in expected.items())
        return mark(correct / len(expected), f"{correct}/{len(expected)} fields", valid)
    if check != "judge":
        raise ValueError(f"unknown check {check!r}")
    j = call_model(CFG["judge"], RUBRIC.format(prompt=item["prompt"], reference=expected, answer=text))
    try:
        g, _ = parse_object(j["text"])
        if j["error"] or type(g.get("score")) is not int or not 1 <= g["score"] <= 5:
            raise ValueError("invalid judge score")
        return mark((g["score"] - 1) / 4, "judge: " + str(g.get("why", "")), cost=j["cost_rs"])
    except ValueError:
        return mark(None, f"judge failed ({j['error'] or 'invalid grade'})", cost=j["cost_rs"])


def score(item, result):
    """Retain the original three-value interface."""
    g = grade(item, result)
    return g["quality"], g["quality_note"], g["judge_cost_rs"]
