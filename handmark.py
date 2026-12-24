"""Check the AI judge against a person.
  python handmark.py make results/heldout_v2_XXXX.jsonl   writes handmark.csv (no model names, no judge scores)
  python handmark.py check                             compares your marks with the judge's"""
import csv, json, random, sys
from router import HERE

SHEET, KEY = HERE / "results/handmark.csv", HERE / "results/handmark_key.json"
if sys.argv[1] == "make":
    items = {i["id"]: i for f in ("heldout", "heldout_v2") for i in map(json.loads, (HERE / f"data/{f}.jsonl").read_text(encoding="utf-8").splitlines())}
    rows = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
    rows = [r for r in rows if r["run"] == 1 and items[r["id"]]["check"] == "judge" and r["quality"] is not None]
    rng = random.Random(7); rng.shuffle(rows)
    hard = [r for r in rows if r["level"] == "hard" and r["setup"] in ("cheapest", "middle", "frontier")]
    doubtful = [r for r in rows if r not in hard and r["quality"] < 1][:7]   # otherwise nearly all would be full marks
    rest = [r for r in rows if r not in hard and r not in doubtful]
    pick = hard + doubtful + rest[:18 - len(hard) - len(doubtful)]
    rng.shuffle(pick)
    if SHEET.exists(): raise SystemExit("handmark.csv already exists; move it first so your marks are not lost.")
    with SHEET.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["no", "request", "facts it must get right", "answer", "your mark 1-5"])
        for n, r in enumerate(pick, 1):
            w.writerow([n, items[r["id"]]["prompt"], items[r["id"]]["expected"], r["text"], ""])
    KEY.write_text(json.dumps([[r["id"], r["setup"], round(r["quality"] * 4 + 1)] for r in pick]))
    print(len(pick), "answers to mark in", SHEET)
else:
    key = json.loads(KEY.read_text())
    marks = [r["your mark 1-5"].strip() for r in csv.DictReader(SHEET.open(encoding="utf-8-sig"))]
    pairs = [(int(m), k[2], k[0]) for m, k in zip(marks, key) if m]
    print(f"Marked {len(pairs)}. Same mark: {sum(a == b for a, b, _ in pairs)}. Within 1: {sum(abs(a - b) <= 1 for a, b, _ in pairs)}.")
    print("Biggest gaps (you, judge, prompt):", [p for p in pairs if abs(p[0] - p[1]) > 1])
