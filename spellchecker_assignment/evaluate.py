"""Evaluate the baseline, the proposed checker and the multilingual enhancement.

Datasets (data/):
  english_test.csv        30 sentences used while the rules were developed ("development set")
  english_heldout.csv     32 sentences written after the rules were frozen (first-run test set)
  multilingual_test.csv   20 Hindi / code-mixed sentences used while the Hindi lexicon was built
  multilingual_heldout.csv 18 further Hindi / code-mixed sentences, not used during development

Systems:
  baseline            dictionary + edit distance only (no context, no protection)
  proposed            Task A checker (multilingual=False)
  proposed+hindi      Task A checker with the lightweight Hindi enhancement (multilingual=True)

Metrics (see README):
  sentence level  : a sentence is positive if >=1 token is flagged. P, R, F1 from TP/FP/FN/TN.
  target level    : every labelled error token is one target (';' separates several per sentence).
                    detection rate, top-1 / top-5 accuracy among detected targets, and strict
                    correction accuracy = top-1 correct / all targets.
  false correction: share of error-free sentences with >=1 flag; false flags = flagged tokens that
                    are not labelled targets.
"""
import csv
import json
import os
import re

import app
from app import check_text, spell, edit_distance

BASE = os.path.dirname(os.path.abspath(__file__))
TOKEN_RE = re.compile(r"[A-Za-z]+(?:['\u2019][A-Za-z]+)?")


def read_rows(name):
    with open(os.path.join(BASE, "data", name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def baseline(text):
    """Conventional checker: flag out-of-dictionary tokens, rank by edit distance then frequency."""
    issues = []
    for match in TOKEN_RE.finditer(text):
        word = match.group(0)
        lower = word.lower()
        if lower not in spell:
            candidates = list(spell.candidates(lower) or [])
            candidates.sort(key=lambda c: (edit_distance(lower, c), -spell.word_frequency[c], c))
            issues.append({"word": word, "start": match.start(), "end": match.end(),
                           "type": "non-word", "suggestions": [{"word": c} for c in candidates[:5]]})
    return issues


def targets_of(row):
    tokens = [t.strip().lower() for t in row.get("error_token", "").split(";") if t.strip()]
    fixes = [t.strip().lower() for t in row.get("expected_correction", "").split(";")]
    return list(zip(tokens, fixes + [""] * (len(tokens) - len(fixes))))


def evaluate(rows, detector):
    tp = fp = fn = tn = 0
    n_targets = detected = top1 = top5 = false_flags = 0
    clean_total = clean_flagged = 0
    details, failures = [], []
    for row in rows:
        predicted = detector(row["text"])
        has_error = row.get("has_error", "").strip() == "1"
        flagged = bool(predicted)
        if has_error:
            tp, fn = (tp + 1, fn) if flagged else (tp, fn + 1)
        else:
            clean_total += 1
            clean_flagged += flagged
            fp, tn = (fp + 1, tn) if flagged else (fp, tn + 1)
        targets = targets_of(row)
        target_words = {t for t, _ in targets}
        extra = [i for i in predicted if i["word"].lower() not in target_words]
        false_flags += len(extra)
        per_target = []
        for token, expected in targets:
            n_targets += 1
            hit = next((i for i in predicted if i["word"].lower() == token), None)
            sugg = [s["word"].lower() for s in hit["suggestions"]] if hit else []
            if hit:
                detected += 1
                top1 += bool(sugg and sugg[0] == expected)
                top5 += expected in sugg[:5]
            per_target.append((token, expected, bool(hit), sugg[:1] == [expected], ";".join(sugg)))
            if not hit:
                failures.append((row["id"], row["text"], "missed error", f"{token} -> {expected}"))
            elif not (sugg and sugg[0] == expected):
                failures.append((row["id"], row["text"], "wrong top-1 suggestion",
                                 f"{token}: expected {expected}, got {';'.join(sugg[:3]) or 'abstained'}"))
        for i in extra:
            failures.append((row["id"], row["text"], "false flag",
                             f"{i['word']} ({i.get('type', '')}) -> {[s['word'] for s in i['suggestions'][:2]]}"))
        details.append({"id": row["id"], "text": row["text"], "category": row.get("category", ""),
                        "label_has_error": int(has_error), "flagged": int(flagged),
                        "targets": row.get("error_token", ""), "expected": row.get("expected_correction", ""),
                        "flagged_tokens": ";".join(f"{i['word']}->{(i['suggestions'][0]['word'] if i['suggestions'] else 'abstain')}" for i in predicted)})
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    r4 = lambda x: round(x, 4)
    return {
        "sentences": len(rows),
        "sentence_level": {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
                           "precision": r4(prec), "recall": r4(rec), "f1": r4(f1)},
        "target_level": {
            "labelled_targets": n_targets, "detected": detected,
            "detection_rate": r4(detected / n_targets) if n_targets else 0,
            "top1_among_detected": r4(top1 / detected) if detected else 0,
            "top5_among_detected": r4(top5 / detected) if detected else 0,
            "strict_correction_accuracy": r4(top1 / n_targets) if n_targets else 0},
        "clean_sentence_false_correction_rate": r4(clean_flagged / clean_total) if clean_total else 0,
        "clean_sentences": clean_total,
        "false_flags": false_flags,
    }, details, failures


def write_csv(path, rows, header=None):
    if not rows:
        return
    with open(path, "w", encoding="utf-8", newline="") as f:
        if isinstance(rows[0], dict):
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
        else:
            w = csv.writer(f)
            if header:
                w.writerow(header)
        w.writerows(rows)


def main():
    out = os.path.join(BASE, "results")
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):                      # remove stale files from earlier versions
        if old.endswith(".csv"):
            os.remove(os.path.join(out, old))
    datasets = {"english_dev": "english_test.csv", "english_heldout": "english_heldout.csv",
                "multilingual_dev": "multilingual_test.csv", "multilingual_heldout": "multilingual_heldout.csv"}
    systems = {
        "baseline": baseline,
        "proposed": lambda t: check_text(t)["issues"],
        "proposed+hindi": lambda t: check_text(t, multilingual=True)["issues"],
    }
    results, all_failures = {}, []
    for dname, fname in datasets.items():
        rows = read_rows(fname)
        results[dname] = {}
        for sname, fn in systems.items():
            metrics, details, failures = evaluate(rows, fn)
            results[dname][sname] = metrics
            write_csv(os.path.join(out, f"details_{dname}_{sname.replace('+', '_')}.csv"), details)
            if sname in ("proposed", "proposed+hindi"):
                all_failures += [(dname, sname) + f for f in failures]
    write_csv(os.path.join(out, "failures.csv"), all_failures,
              ["dataset", "system", "id", "text", "failure_type", "detail"])
    results["metric_definitions"] = {
        "sentence_precision": "TP/(TP+FP); a sentence is positive if at least one token is flagged.",
        "sentence_recall": "TP/(TP+FN) over sentences labelled as containing an error.",
        "f1": "2PR/(P+R).",
        "target_detection_rate": "Labelled error tokens that were flagged / all labelled error tokens.",
        "top1_among_detected": "Detected targets whose first suggestion equals the expected correction / detected targets.",
        "strict_correction_accuracy": "Targets with a correct first suggestion / all labelled targets (missed targets count as wrong).",
        "false_correction_rate": "Error-free sentences with at least one flag / all error-free sentences.",
        "false_flags": "Flagged tokens that are not labelled targets (all sentences).",
    }
    results["dataset_caveats"] = [
        "All datasets were written by the project authors; none is independent of the authors' expectations.",
        "The *_dev sets were used while rules, thresholds and the Hindi lexicon were written; the *_heldout sets were written afterwards and scored once before any further change.",
        "The multilingual sets contain only a few labelled English typos (dev 2, held-out 4); they measure unwanted flags on correct Hindi/code-mixed text, not Hindi spelling correction.",
        "Sets are small (18-32 sentences); differences of one or two sentences are not statistically meaningful.",
    ]
    results["execution_environment"] = ("pyspellchecker" if not app.USING_FALLBACK
                                        else "offline fallback lexicon - not valid for final results")
    with open(os.path.join(out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    for dname in datasets:
        for sname in systems:
            m = results[dname][sname]
            s, t = m["sentence_level"], m["target_level"]
            print(f"{dname:21s} {sname:15s} P={s['precision']:.2f} R={s['recall']:.2f} F1={s['f1']:.2f} "
                  f"det={t['detection_rate']:.2f} top1={t['top1_among_detected']:.2f} "
                  f"strict={t['strict_correction_accuracy']:.2f} FCR={m['clean_sentence_false_correction_rate']:.2f} "
                  f"falseflags={m['false_flags']}")
    print("environment:", results["execution_environment"])


if __name__ == "__main__":
    main()
