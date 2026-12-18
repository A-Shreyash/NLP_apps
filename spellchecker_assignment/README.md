# Intelligent Context-Aware Spell Checker

A Flask-based spell-checking prototype with an HTML/CSS/JavaScript interface. It detects non-word spelling errors, applies a small set of explainable real-word confusion rules, ranks candidate suggestions, and lets the user accept or reject corrections. It does **not** silently modify text.

## Implemented features

- Multi-sentence input, highlighted spans, accept / reject / alternatives per issue, original and corrected text in the page and in the terminal, and a one-line explanation per issue. Text is never changed without the user accepting a suggestion.
- Non-word errors: `pyspellchecker` candidates (edit distance <= 2), ranked by `score = wL*similarity + wF*log-frequency + wC*context_support`, default weights 0.60 / 0.25 / 0.15 (`weight_study.py` shows how sensitive accuracy is to this choice).
- Real-word errors: class-based cue sets (their/there, you're/your, to/too, from/form, see/sea, weather/whether, than/then, its/it's, affect/effect, lose/loose, accept/except). Evidence must favour exactly one member, otherwise the word is left alone.
- Insert / delete / substitute / adjacent-transposition edits; a document-consistency bonus for words already used elsewhere in the text.
- Words deliberately left unchanged (abbreviations, brands, mid-sentence capitalised names, domain terms, hyphenated compounds, contractions) are listed in the UI with the reason.
- Abstention: no suggestion is shown when the best candidate scores below 0.62 (0.80 in code-mixed sentences).
- Task B enhancement (multilingual mode): Devanagari tokens and Romanised Hindi (lexicon + verb-stem/suffix patterns) are protected, with a stricter abstain threshold when >= 30% of a sentence is non-English.

## Run in the Virtual Lab

1. Open a terminal in this folder.
2. Create a virtual environment:
   ```bash
   python -m venv .venv
   ```
3. Activate it:
   - macOS/Linux: `source .venv/bin/activate`
   - Windows: `.venv\\Scripts\\activate`
4. Install dependencies:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
5. Start the application:
   ```bash
   python app.py
   ```
6. Open `http://127.0.0.1:5000` in the Virtual Lab browser.

The server binds to 127.0.0.1:5000; override with the `HOST` and `PORT` environment variables. `pyspellchecker` is required for real results; without it the app falls back to a tiny lexicon and says so in the UI. Never report fallback-lexicon numbers.

## Run tests and evaluation

```bash
python -m unittest discover -s tests -v
python evaluate.py        # writes results/metrics.json, details_*.csv, failures.csv
python weight_study.py    # writes results/weight_study.csv / .json
```

Systems compared: `baseline` (plain dictionary lookup + top edit-distance candidate), `proposed` (this app, English mode) and `proposed+hindi` (multilingual mode). Metrics: sentence-level TP/FP/FN/TN with precision, recall and F1; target-level detection rate, top-1 / top-5 and strict correction accuracy; clean-sentence false-correction rate; number of false flags. Definitions are stored in `results/metrics.json`.

## Dataset and interpretation caveats

- Every dataset was written by the project authors, so none is independent of their expectations. The `*_test.csv` (dev) sets were used while the rules and Hindi lexicon were written. The `*_heldout.csv` sets were written afterwards and scored before any further change; their first-run numbers are reported as they came out.
- The held-out English run shows two false flags on proper nouns (Anjali, Sharma) and one missed error (their -> they're). These are listed in `results/failures.csv` and were deliberately not tuned away.
- The multilingual sets contain only a few labelled English typos; they mainly measure unwanted flags on correct Hindi / code-mixed text, not Hindi spelling correction.
- Sets are small (18-32 sentences); a difference of one or two sentences is not statistically meaningful.

## External product testing and screenshots

The assignment asks for practical testing of at least two existing multilingual writing-assistance products. The supplied `product_test_template.csv` is a blank observation template. Complete it only after actually testing the same inputs in both products. Record unavailable features as “not testable” and capture genuine screenshots in `screenshots/`. Do not invent outputs or screenshots.

Capture genuine Virtual Lab evidence showing: (1) app running, (2) multiple errors highlighted, (3) accepting one correction and rejecting another, (4) original and corrected text plus terminal output, (5) multilingual input, and (6) a failure/abstention case.

## Limitations

Lightweight prototype, not a production grammar checker. Confusion sets cover a fixed list of pairs and use simple cue words, not a trained language model. Unknown proper nouns at the start of a sentence or after an abbreviation such as "Dr." can still be flagged. Hindi support is a protection list plus patterns, not Hindi spell correction. Product testing (Grammarly, LanguageTool) and Virtual Lab screenshots must be done and captured by the student.
