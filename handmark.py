"""Check the AI judge against a person. Give the reviewer only the CSV.
  python handmark.py make results/heldout_v3_XXXX.jsonl   writes handmark_v3.csv
  python handmark.py check --v3                           compares marks with the judge
Earlier logs use handmark.csv and 'python handmark.py check'."""
import argparse, csv, json, random
from pathlib import Path
from router import HERE


def sample_v3(rows, rng):
    """Target one lower-rated response per setup when available, then vary the prompts."""
    pick = []
    seen = set()
    for setup in ("cheapest", "middle", "frontier", "router_v1", "router_v2", "router_v3"):
        eligible = [r for r in rows if r["setup"] == setup and not r["error"]
                    and r["quality_note"].startswith("judge: ")]
        if len(eligible) < 3:
            raise SystemExit(f"Need 3 valid run-one judge scores for {setup}, found {len(eligible)}.")
        for i in range(3):
            pool = [r for r in eligible if (r["quality"] < 1) == (i == 0)] or eligible
            chosen = rng.choice([r for r in pool if r["id"] not in seen] or pool)
            pick.append(chosen)
            eligible.remove(chosen)
            seen.add(chosen["id"])
    return pick


def sample_legacy(rows, rng):
    rng.shuffle(rows)
    hard = [r for r in rows if r["level"] == "hard" and r["setup"] in ("cheapest", "middle", "frontier")]
    doubtful = [r for r in rows if r not in hard and r["quality"] < 1][:7]   # otherwise nearly all would be full marks
    rest = [r for r in rows if r not in hard and r not in doubtful]
    return hard + doubtful + rest[:18 - len(hard) - len(doubtful)]


def make(log, v3, sheet, key):
    for path in (sheet, key):
        if path.exists():
            raise SystemExit(f"{path.name} already exists. Move it before generating a new audit.")
    splits = ("heldout_v3",) if v3 else ("heldout", "heldout_v2")
    items = {i["id"]: i for f in splits for i in map(json.loads, (HERE / f"data/{f}.jsonl").read_text(encoding="utf-8").splitlines())}
    with log.open(encoding="utf-8") as f:
        rows = [r for r in map(json.loads, f) if r["run"] == 1 and items[r["id"]]["check"] == "judge" and r["quality"] is not None]
    rng = random.Random(7)
    pick = sample_v3(rows, rng) if v3 else sample_legacy(rows, rng)
    rng.shuffle(pick)
    with sheet.open("x", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["no", "request", "facts it must get right", "answer", "your mark 1-5"])
        for n, r in enumerate(pick, 1):
            w.writerow([n, items[r["id"]]["prompt"], items[r["id"]]["expected"], r["text"], ""])
    with key.open("x", encoding="utf-8") as f:
        json.dump([[r["id"], r["setup"], round(r["quality"] * 4 + 1)] for r in pick], f)
    print(len(pick), "answers to mark in", sheet)


def check(sheet, key_path):
    key = json.loads(key_path.read_text(encoding="utf-8"))
    with sheet.open(encoding="utf-8-sig") as f:
        marks = [r["your mark 1-5"].strip() for r in csv.DictReader(f)]
    pairs = [(int(m), k[2], k[0]) for m, k in zip(marks, key) if m]
    print(f"Marked {len(pairs)}. Same mark: {sum(a == b for a, b, _ in pairs)}. Within 1: {sum(abs(a - b) <= 1 for a, b, _ in pairs)}.")
    print("Biggest gaps (you, judge, prompt):", [p for p in pairs if abs(p[0] - p[1]) > 1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("make").add_argument("log", type=Path)
    commands.add_parser("check").add_argument("--v3", action="store_true")
    args = parser.parse_args()
    v3 = args.log.name.startswith("heldout_v3_") if args.command == "make" else args.v3
    suffix = "_v3" if v3 else ""
    sheet = HERE / f"results/handmark{suffix}.csv"
    key = HERE / f"results/handmark_key{suffix}.json"
    if args.command == "make":
        make(args.log, v3, sheet, key)
    else:
        check(sheet, key)
