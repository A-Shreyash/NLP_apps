# Revision notes

- `app.py`: replaced test-specific context rules with class-based confusion sets; added document-consistency context bonus, better protection (abbreviations, brands, mid-sentence names, hyphenated compounds, contractions), a `retained` list with reasons, a larger Hindi lexicon plus verb-stem patterns, localhost-only default (port 5000, `HOST`/`PORT` overrides).
- `evaluate.py`: runs baseline / proposed / proposed+hindi on dev and held-out sets; multi-target sentences; the Task B "before" is now the real Task A app.
- `data/`: added `english_heldout.csv` (32) and `multilingual_heldout.csv` (18), `has_error` column in the multilingual dev set.
- `weight_study.py`: grid study of ranking weights.
- `tests/`: 17 unit tests, all passing with pyspellchecker.
- UI: shows words left unchanged and why.
- `report/`: rebuilt technical report (HTML + PDF) from `results/metrics.json`.

Still to do by the group: test two external products (e.g. Grammarly, LanguageTool) on a common subset and fill `product_test_template.csv`; capture Virtual Lab screenshots; re-run `evaluate.py` in the Virtual Lab and confirm the numbers match the report.
