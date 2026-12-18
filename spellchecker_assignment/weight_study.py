"""Sensitivity study for the ranking weights (lexical, frequency, context).

Every (wL, wF, wC) on a 0.1 grid that sums to 1 is scored by top-1 accuracy on the labelled
NON-WORD targets of the development sets and, separately, of the held-out sets.  The study
shows how much the choice of weights matters and justifies the default (0.60, 0.25, 0.15).
Output: results/weight_study.csv and results/weight_study.json
"""
import csv
import json
import os

from app import check_text, is_known_word, DEFAULT_WEIGHTS
from evaluate import read_rows, targets_of, write_csv, BASE

SETS = {"dev": [("english_test.csv", False), ("multilingual_test.csv", True)],
        "heldout": [("english_heldout.csv", False), ("multilingual_heldout.csv", True)]}


def collect(split):
    items = []
    for fname, multi in SETS[split]:
        for row in read_rows(fname):
            for token, expected in targets_of(row):
                if not is_known_word(token):          # non-word targets only
                    items.append((row["text"], multi, token, expected))
    return items


def top1(items, weights):
    hits = 0
    for text, multi, token, expected in items:
        issue = next((i for i in check_text(text, multilingual=multi, weights=weights)["issues"]
                      if i["word"].lower() == token), None)
        hits += bool(issue and issue["suggestions"] and issue["suggestions"][0]["word"].lower() == expected)
    return hits


def main():
    dev, held = collect("dev"), collect("heldout")
    rows = []
    grid = [(a / 10, b / 10, (10 - a - b) / 10) for a in range(0, 11) for b in range(0, 11 - a)]
    for wl, wf, wc in grid:
        d, h = top1(dev, (wl, wf, wc)), top1(held, (wl, wf, wc))
        rows.append({"w_lexical": wl, "w_frequency": wf, "w_context": wc,
                     "dev_top1": round(d / len(dev), 4), "heldout_top1": round(h / len(held), 4)})
    rows.sort(key=lambda r: (-r["dev_top1"], -r["heldout_top1"]))
    write_csv(os.path.join(BASE, "results", "weight_study.csv"), rows)
    best_dev = rows[0]["dev_top1"]
    default = next((r for r in rows if (r["w_lexical"], r["w_frequency"], r["w_context"]) == (0.6, 0.2, 0.2)), None)
    summary = {
        "non_word_targets": {"dev": len(dev), "heldout": len(held)},
        "grid_points": len(rows),
        "best_dev_top1": best_dev,
        "grid_points_tied_at_best_dev": sum(r["dev_top1"] == best_dev for r in rows),
        "min_dev_top1": min(r["dev_top1"] for r in rows),
        "min_heldout_top1": min(r["heldout_top1"] for r in rows),
        "max_heldout_top1": max(r["heldout_top1"] for r in rows),
        "default_weights": DEFAULT_WEIGHTS,
        "default_on_grid": {"note": "0.6/0.25/0.15 is off the 0.1 grid; nearest grid point 0.6/0.2/0.2 / 0.6/0.3/0.1 shown",
                            "0.6/0.2/0.2": next((r for r in rows if (r["w_lexical"], r["w_frequency"], r["w_context"]) == (0.6, 0.2, 0.2)), None),
                            "0.6/0.3/0.1": next((r for r in rows if (r["w_lexical"], r["w_frequency"], r["w_context"]) == (0.6, 0.3, 0.1)), None)},
        "default_exact": {"dev_top1": round(top1(dev, DEFAULT_WEIGHTS) / len(dev), 4),
                          "heldout_top1": round(top1(held, DEFAULT_WEIGHTS) / len(held), 4)},
        "only_lexical": next(r for r in rows if r["w_lexical"] == 1.0),
        "no_lexical": [r for r in rows if r["w_lexical"] == 0.0][:1],
    }
    with open(os.path.join(BASE, "results", "weight_study.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    print("top 8 by dev accuracy:")
    for r in rows[:8]:
        print(r)


if __name__ == "__main__":
    main()
