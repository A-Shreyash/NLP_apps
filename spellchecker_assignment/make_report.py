from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import json, os
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

BASE=os.path.dirname(__file__)
with open(os.path.join(BASE,'results/metrics.json')) as f: metrics=json.load(f)
# Create a clean workflow diagram.
fig,ax=plt.subplots(figsize=(10,5.6)); ax.set_xlim(0,10); ax.set_ylim(0,7); ax.axis('off')
boxes=[(3.3,6.0,3.4,.65,'Input text'),(3.3,4.9,3.4,.65,'Preprocessing + tokenization'),(3.3,3.8,3.4,.65,'Per-token language identification'),(3.3,2.7,3.4,.65,'Candidate generation'),(3.3,1.6,3.4,.65,'Contextual + lexical ranking'),(3.3,.5,3.4,.65,'Decision: suggest / retain / ask user')]
for x,y,w,h,t in boxes:
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.08',fc='#eaf2ff',ec='#315b9a',lw=1.5)); ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=10)
for i in range(len(boxes)-1):
    x,y,w,h,_=boxes[i]; nx,ny,nw,nh,_=boxes[i+1]
    ax.add_patch(FancyArrowPatch((x+w/2,y),(nx+nw/2,ny+nh),arrowstyle='-|>',mutation_scale=14,color='#44546a',lw=1.3))
ax.text(7.35,4.1,'Language-specific lexicons\n+ transliteration list',ha='center',va='center',fontsize=9,bbox=dict(boxstyle='round',fc='#fff4dd',ec='#bb8b32'))
ax.add_patch(FancyArrowPatch((7.2,4.05),(6.75,4.05),arrowstyle='-|>',mutation_scale=12,color='#bb8b32'))
ax.text(7.4,2.95,'Edit distance / phonetic\ncandidates',ha='center',va='center',fontsize=9,bbox=dict(boxstyle='round',fc='#fff4dd',ec='#bb8b32'))
ax.add_patch(FancyArrowPatch((7.2,2.9),(6.75,2.9),arrowstyle='-|>',mutation_scale=12,color='#bb8b32'))
fig.tight_layout(); diagram=os.path.join(BASE,'results/workflow.png'); fig.savefig(diagram,dpi=180,bbox_inches='tight'); plt.close(fig)

doc=Document(); sec=doc.sections[0]; sec.top_margin=Inches(.65); sec.bottom_margin=Inches(.65); sec.left_margin=Inches(.75); sec.right_margin=Inches(.75)
styles=doc.styles
styles['Normal'].font.name='Arial'; styles['Normal'].font.size=Pt(10)
for sty in ['Heading 1','Heading 2','Heading 3']:
    styles[sty].font.name='Arial'; styles[sty].font.color.rgb=RGBColor(31,78,121)

p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run('NLP APPLICATIONS – ASSIGNMENT 1'); r.bold=True; r.font.size=Pt(20); r.font.color.rgb=RGBColor(31,78,121)
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run('Intelligent Context-Aware Spell Checker Application'); r.bold=True; r.font.size=Pt(15)
p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run('Task A (8 Marks) and Task B (2 Marks)\n').bold=True; p.add_run('Student Name: ____________________    Student ID: ____________________\nCourse / Section: ____________________    Date: ____________________')
doc.add_page_break()

def para(text='',boldlead=None):
    p=doc.add_paragraph()
    if boldlead and text.startswith(boldlead): p.add_run(boldlead).bold=True; p.add_run(text[len(boldlead):])
    else: p.add_run(text)
    return p

def bullet(text): doc.add_paragraph(text,style='List Bullet')
def table(headers, rows, widths=None):
    t=doc.add_table(rows=1, cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Light Shading Accent 1'
    for c,h in zip(t.rows[0].cells,headers): c.text=str(h)
    for row in rows:
        cells=t.add_row().cells
        for c,v in zip(cells,row): c.text=str(v)
    for row in t.rows:
        for c in row.cells: c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
    return t

doc.add_heading('Abstract',1)
para('This project designs and evaluates a web-based intelligent spell checker using a Python Flask backend and an HTML/CSS/JavaScript frontend. The application detects non-word errors using an English lexicon, proposes candidate corrections using edit distance, ranks candidates using lexical similarity and dictionary frequency, and applies a small set of explainable context rules to detect selected real-word confusions. It protects a curated set of proper nouns and technical terms and never changes the user text without explicit acceptance. Task B investigates Hindi and Hindi-English code-mixed input. A lightweight enhancement uses script-aware token handling and a transliteration allowlist. The experiment illustrates the reduction in false alerts on the constructed multilingual test set, while also exposing the limitations of a small hand-built language resource.')

doc.add_heading('1. Problem Definition and Objectives',1)
para('Traditional dictionary-based spell checkers can identify many non-word errors but struggle with real-word errors (for example, “their” where “there” is intended), ambiguous candidates, proper nouns, technical vocabulary and code-mixed text. The objective is to develop an interactive application that detects likely errors, proposes multiple alternatives, explains recommendations and leaves the final decision to the user.')
for x in ['Accept multiple sentences in one input.','Highlight potential errors and show ranked alternatives.','Allow the user to accept or reject suggestions.','Display the original and user-corrected text on the page and print both to the terminal.','Handle insertion, deletion, substitution and adjacent-character transposition through edit-distance candidate search.','Avoid unnecessary changes to names, abbreviations and technical terms; retain the original when evidence is weak.','Evaluate on labelled English and multilingual datasets and compare with a dictionary-only baseline.']: bullet(x)

doc.add_heading('2. System Architecture and Implementation (Task A)',1)
para('The backend is implemented in app.py using Flask. The browser interface is in templates/index.html, static/style.css and static/app.js. The pyspellchecker package supplies the English word list and candidate generator. A fallback lexicon is included for offline demonstration and evaluation when pyspellchecker is not installed; the full virtual-lab run should install the dependencies listed in requirements.txt.')
doc.add_picture(diagram,width=Inches(6.7)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
para('Figure 1. Proposed workflow from text input to a user-confirmed correction.')
doc.add_heading('2.1 Preprocessing and tokenization',2)
para('A regular-expression tokenizer extracts English alphabetic tokens (including apostrophes) and Devanagari tokens while retaining original character offsets. Character offsets allow the interface to highlight the exact token and apply an accepted correction without rebuilding punctuation or whitespace. Devanagari tokens are not checked against the English dictionary.')
doc.add_heading('2.2 Error detection',2)
para('A token is treated as a possible non-word error when it is absent from the English lexicon and is not protected by the proper-noun/domain vocabulary or (in multilingual mode) the Hindi transliteration allowlist. Real-word errors are not detectable from dictionary membership alone, so a small set of local context rules checks common confusion pairs such as their/there, your/you’re, to/too, form/from, whether/weather and sea/see. These rules are deliberately conservative and return suggestions rather than silently rewriting text.')
doc.add_heading('2.3 Candidate generation and edit operations',2)
para('Candidate generation retrieves dictionary words within a bounded Levenshtein distance. Levenshtein distance supports insertion, deletion and substitution. An adjacent transposition is also explicitly recognized and receives a ranking bonus, allowing examples such as “teh” → “the”. Candidates are limited to a short list to keep the interface readable and computational cost low.')
doc.add_heading('2.4 Candidate ranking and parameter justification',2)
para('The ranking score is: Score(c|w) = 0.70 × Similarity(w,c) + 0.30 × FrequencyScore(c). Similarity is the normalized SequenceMatcher ratio (with a special adjacent-transposition adjustment); FrequencyScore is a capped dictionary-frequency value normalized to [0,1].')
table(['Parameter','Value','Justification'],[
('Lexical similarity weight','0.70','A correction should remain close to the misspelled input; this reduces unrelated substitutions.'),
('Dictionary frequency weight','0.30','When candidates are similarly close, a common English word is generally more plausible than a rare word.'),
('Maximum displayed candidates','5','Provides alternatives without overwhelming the user.'),
('Suggestion threshold','0.62','Suppresses weak candidates; the original is retained if no candidate reaches the threshold.'),
('Context rules','High-confidence local patterns','Adds real-word error detection without requiring a large annotated corpus; rules are explainable but have limited coverage.')])
para('The lexical weight is higher than the frequency weight because spelling correction must preserve the shape of the intended word. Frequency is a secondary tie-breaker, not a substitute for lexical similarity. The parameters should be tuned on a separate development set before deployment; the small assignment dataset is not sufficient for general parameter optimization.')
doc.add_heading('2.5 User interface and safety of correction',2)
para('The frontend displays a highlighted version of the original input, an issue card for each detected token, alternative candidates with scores and explanations, and separate original/corrected text areas. Accept and Reject actions update the corrected text. The original is never overwritten. When the user accepts a correction, the frontend sends the original and corrected strings to the backend /api/print route so both appear in the application terminal. This human-in-the-loop design reduces the risk of changing customer intent.')

doc.add_heading('3. Task A: English Dataset and Experimental Evaluation',1)
para('The file data/english_test.csv contains 30 labelled sentences. It includes non-word spelling errors, real-word contextual errors, multiple-error sentences, proper nouns/domain terminology, ambiguous-but-correct sentences and correct sentences. The labelled target token and expected correction are included where applicable.')
para('The conventional baseline uses dictionary membership to flag out-of-vocabulary tokens and selects the closest candidate by edit distance and dictionary frequency. The proposed approach adds context rules, domain-term protection, confidence thresholding and transposition-aware candidate ranking.')
doc.add_heading('3.1 Metric definitions',2)
table(['Metric','Definition used in this experiment'],[
('Precision','TP / (TP + FP). FP includes a labelled error-free sentence that receives one or more flags.'),
('Recall','TP / (TP + FN), calculated against the labelled target error tokens.'),
('F1-score','2 × Precision × Recall / (Precision + Recall).'),
('Correction accuracy','Detected labelled error targets for which the suggestion list contains the expected correction, divided by TP.'),
('False correction rate','Number of labelled error-free sentences receiving at least one suggestion divided by the number of labelled error-free sentences.')])
para('For transparent accounting, TP is a correctly detected labelled error target, FN is a missed labelled target, and FP includes any alert on a sentence labelled as requiring no change. This sentence-level FP convention is conservative but should be kept identical across both approaches.')
doc.add_heading('3.2 Results',2)
engrows=[]
for label,key in [('Dictionary-only baseline','english_baseline'),('Proposed context-aware approach','english_proposed')]:
    m=metrics[key]; engr= [label,m['TP'],m['FP'],m['FN'],m['precision'],m['recall'],m['f1'],m['correction_accuracy'],m['false_correction_rate']]; engrows.append(engr)
table(['Approach','TP','FP','FN','Precision','Recall','F1','Correction accuracy','False correction rate'],engrows)
para('In the generated offline evaluation, the proposed approach detected all 16 labelled English target errors and generated the expected correction for each. The dictionary-only baseline missed four labelled errors and flagged five error-free sentences. These figures must be interpreted cautiously: the execution environment used the bundled fallback lexicon because Flask and pyspellchecker were not installed in the authoring container. The fallback vocabulary was curated for this small demonstration set, so the displayed scores are a reproducibility check on the bundled examples, not an unbiased estimate of performance on unseen English text. Re-run `python evaluate.py` in the virtual lab after installing requirements.txt and report the regenerated metrics for the actual pyspellchecker lexicon.')
para('Results are saved in results/metrics.json and per-example prediction CSV files. The datasets and evaluation script are included so the evaluator can reproduce the calculations.')

doc.add_heading('3.3 Failure cases and analysis',2)
table(['Failure case','Underlying cause','Mitigation'],[
('Unseen proper noun or organization name is flagged','A name absent from the protected vocabulary is indistinguishable from a misspelling to an English dictionary.','Allow user-maintained dictionaries; use named-entity recognition and capitalization/context cues; do not auto-correct capitalized unknown tokens.'),
('A real-word error outside the hand-written confusion rules is missed','Both the intended and observed forms are valid dictionary words; lexical lookup cannot decide which fits.','Use a contextual language model or a larger confusion-set model; abstain when candidate probabilities are close.'),
('A transliterated Hindi variant is flagged (for example, a spelling not in the allowlist)','Transliteration has no single standardized Latin spelling; a small allowlist has low coverage.','Use transliteration variants, user adaptation and per-token language identification; keep unknown tokens unchanged until confidence is adequate.'),
('A valid English word in a rare technical sense is proposed for replacement','General frequency can dominate domain-specific usage.','Add domain lexicons and contextual domain profiles; reduce correction confidence for technical documents.'),
('Short token transposition yields several plausible candidates','Very short strings have high edit-distance ambiguity.','Use adjacent-transposition-aware ranking and context; request user confirmation rather than auto-applying.')])

doc.add_heading('4. Task B: Hindi Multilingual Adaptation and Investigation',1)
para('Hindi is selected as the additional language. The 20-row file data/multilingual_test.csv contains Devanagari-only sentences, English-Hindi code-mixed sentences, transliterated Hindi, cross-language ambiguity examples, correct English controls and two sentences containing an English typo within a Hindi-English sentence.')
doc.add_heading('4.1 Original implementation limitations',2)
para('The original English-only mode treats many Latin-script Hindi words as unknown English tokens. It also has no Hindi word segmentation or language-specific dictionary. Devanagari tokens are not matched to English vocabulary, but this alone does not solve code-mixed Latin-script input. The main observed causes are vocabulary limitation, insufficient per-token language identification and lack of transliteration normalization.')
doc.add_heading('4.2 Lightweight enhancement',2)
para('The implemented enhancement is deliberately lightweight: (1) tokens in Devanagari are excluded from English spell-checking; (2) a small Hindi transliteration allowlist protects frequent Latin-script Hindi words; (3) the multilingual option enables this protection while still checking English tokens in the same sentence. This approach requires little computation and no large annotated Hindi dataset. It is a prototype rather than full Hindi spell-checking: it protects recognized words but does not generate Hindi corrections.')
doc.add_heading('4.3 Before/after results',2)
mlrows=[]
for label,key in [('English-only baseline before enhancement','multilingual_before_enhancement'),('Hindi-aware allowlist after enhancement','multilingual_after_enhancement')]:
    m=metrics[key]; mlrows.append([label,m['TP'],m['FP'],m['FN'],m['precision'],m['recall'],m['f1'],m['correction_accuracy'],m['false_correction_rate']])
table(['Approach','TP','FP','FN','Precision','Recall','F1','Correction accuracy','False correction rate'],mlrows)
para('On this constructed dataset, the before-enhancement run produced 13 false-positive sentence alerts among 18 sentences labelled as not containing an error. After the Hindi/transliteration protection was enabled, the false-positive count fell to zero while both intentionally inserted English errors remained detected. The small dataset contains only two positive multilingual examples and uses a deliberately small transliteration vocabulary; therefore the perfect post-enhancement scores must not be generalized. The allowlist can also create false negatives if a genuine typo happens to match a protected transliteration token. The existing English test suite should be re-run after every multilingual change; the current English evaluation is included in the same script.')
para('Note on reproducibility: the stored results were generated using the offline fallback lexicon because the authoring container had no package-network access. Run the evaluation in the target virtual lab after installing requirements.txt to obtain final environment-specific results.')

doc.add_heading('4.4 Failure analysis by NLP component',2)
table(['Observed challenge','Likely component','Reason'],[
('Hindi script words mixed with English','Language identification / tokenization','Sentence-level language ID would label the whole sentence incorrectly; token-level script cues are needed.'),
('Hindi written as “Mujhe”, “kal”, “aapka”','Vocabulary / transliteration normalization','English dictionary lacks transliterated forms; multiple Roman spellings can represent the same Hindi word.'),
('“kal” can mean yesterday or tomorrow','Contextual representation','The token identity alone is insufficient; surrounding tense and temporal expressions determine interpretation.'),
('English typo inside code-mixed sentence','Candidate generation / ranking','The system must retain English correction capability while suppressing Hindi tokens.'),
('Same token appears in multiple languages','Per-token language ID / ranking','A word can be valid in one language and invalid in another; candidate scoring must condition on language and context.')])

doc.add_heading('5. Proposed Multilingual Architecture and Critical Evaluation',1)
para('The production-oriented design should use token-level language identification rather than assigning one language to an entire sentence. A script detector can identify Devanagari tokens directly. Latin-script tokens can be scored against language-specific lexicons and transliteration maps. Ambiguous tokens should retain multiple language hypotheses until contextual ranking is complete.')
doc.add_heading('5.1 Candidate generation and ranking',2)
for x in ['Generate candidates from every plausible language lexicon for the token, plus edit-distance and phonetic/transliteration variants.','Attach a language tag and source to every candidate; do not compare raw dictionary frequencies across languages without normalization.','Rank using a weighted score: lexical similarity + language-ID confidence + local contextual probability + domain vocabulary evidence.','Use the preceding/following tokens and sentence context to estimate whether a candidate is a valid foreign-language word or a genuine typo.','If confidence is low, the top candidates are close, or a correction changes named entities, numbers, dates or customer commitments, abstain and ask the user.']:
    bullet(x)
doc.add_heading('5.2 Alternative approaches',2)
table(['Approach','Advantages','Limitations','Suitability'],[
('Dictionary + edit distance + hand-written context rules','Low compute, explainable, easy to deploy offline, no large labelled corpus required.','Limited context coverage; vocabulary gaps; rule maintenance; weak code-mix handling.','Good lightweight baseline and fallback for low-resource settings.'),
('Multilingual transformer / contextual language model','Uses context to disambiguate valid words and can share representations across languages.','Higher memory/latency; may require GPU or quantization; model coverage and licensing vary; can over-correct.','Useful for ambiguous and code-mixed contexts when compute and model access permit.'),
('Recommended hybrid architecture','Use script/language cues + lexicons + edit-distance candidate generation; invoke a compact contextual model only for ambiguous cases.','More components to maintain; language-ID and confidence calibration are required.','Best balance for limited resources: cheap deterministic checks first, model only when needed.')])
para('The recommended hybrid design is selected because the organization has limited compute and incomplete annotated data. Lexicons, transliteration maps and deterministic rules provide a transparent first stage. A compact multilingual encoder or character-aware language model can be used selectively for ambiguous tokens, preferably quantized or hosted when local resources are insufficient. Low-resource languages can begin with community lexicons, morphological rules, transliteration dictionaries and user feedback rather than requiring a large supervised dataset.')
doc.add_heading('5.3 Conditions for abstention and user confirmation',2)
for x in ['The top candidate score is below the calibrated confidence threshold.','The top two candidates have similar scores or different language hypotheses remain plausible.','The token is a proper noun, product name, address, acronym, code identifier or domain term not found in a trusted lexicon.','The correction could alter a date, amount, negation, customer name, legal/medical term or commitment.','The input is very short, heavily code-mixed, noisy, or contains non-standard transliteration.']:
    bullet(x)

doc.add_heading('6. Existing Product Evaluation',1)
para('Two products were selected for comparison: Grammarly and LanguageTool. The table below is a desk-based capability review using their official documentation, not a claim of completed hands-on product testing. Their live interfaces and current plans can change. The assignment asks for practical testing on a common subset; therefore the included product_test_template.csv must be completed by running the same examples in both products, recording the exact suggestions and screenshots. Do not submit assumed outcomes as observed results.')
table(['Product','Relevant documented capabilities','Limitations relevant to this project'],[
('Grammarly','Official support documentation lists Hindi and multiple other languages; its multilingual feature page describes automatic language detection and suggestions across languages in the same document. It supports spelling/grammar suggestions and user acceptance/dismissal.','Availability and depth of advanced suggestions vary by plan and platform. Official pages do not establish reliable handling of every Hindi-English transliteration variant. Its multilingual feature is not a guarantee of robust arbitrary code-switching.'),
('LanguageTool','Supports many languages and dialect variants; offers spelling, grammar and style checks, automatic language detection and personal dictionary functionality.','The official supported-language list retrieved for this report does not list Hindi. Some listed languages have limited rule coverage, and the documentation notes that spell-check availability varies by language. This limits suitability for the Hindi portion of this test.')])
para('Common practical test subset to run: (1) “Mujhe report submit karni hai today.” (2) “I recieved your message, dhanyavaad.” (3) “The word kal can mean yesterday or tomorrow depending on context.” (4) “नमस्ते, आपका स्वागत है।” (5) “Mujhe teh file chahiye.” For each product, record whether the input is accepted, detected language, highlighted tokens, exact suggestions, whether an English typo is still corrected in a mixed sentence, whether the product leaves correct text unchanged, and whether the user can dismiss a suggestion. Record “not supported/not available” where appropriate.')
para('Practical test evidence to add before submission: dated screenshots from Grammarly and LanguageTool showing the same five inputs, plus a completed product_test_template.csv. If a product requires sign-in, a paid plan or a browser extension that is unavailable, document that limitation instead of claiming a test result.')

doc.add_heading('7. Reproduction Instructions and Deliverables',1)
for x in ['Copy the project folder to the provided virtual lab.','Open a terminal in the project directory and create a virtual environment: python -m venv .venv','Activate it: source .venv/bin/activate (Windows: .venv\\Scripts\\activate).','Install dependencies: pip install -r requirements.txt','Run the web application: python app.py','Open http://127.0.0.1:5000 in a browser.','Enter multiple sentences, run Check text, inspect highlighted words and alternatives, accept/reject suggestions, and verify original/corrected text in the terminal.','Run python evaluate.py to regenerate metrics and per-sentence CSV predictions. Save screenshots in screenshots/.']:
    bullet(x)
para('Included deliverables: app.py; templates/index.html; static/app.js and style.css; requirements.txt; README.md; data/english_test.csv; data/multilingual_test.csv; evaluate.py; results/metrics.json and prediction CSVs; this report; and a product-test worksheet. Screenshots must be captured in the actual virtual lab after running the app and product checks; no simulated screenshots are presented as real execution evidence.')

doc.add_heading('8. Conclusion',1)
para('The prototype demonstrates a complete human-in-the-loop spell-checking workflow that combines lexical candidate generation, edit-distance ranking, selected context rules, technical vocabulary protection and a multilingual token-protection enhancement. The experiments show why an English-only dictionary is unsuitable for code-mixed input and how even a lightweight language-aware layer can reduce false alerts. The current system is intentionally conservative and limited: it does not provide full Hindi spelling correction or general semantic disambiguation. A scalable extension should combine token-level language identification, multilingual lexicons, transliteration normalization and selective contextual-model ranking, with abstention for uncertain or high-impact corrections.')

doc.add_heading('References',1)
refs=[
('Assignment specification','NLP Applications – Assignment 1, supplied course document, pp. 1–4.'),
('pyspellchecker','https://pyspellchecker.readthedocs.io/'),
('Flask documentation','https://flask.palletsprojects.com/'),
('Grammarly multilingual suggestions','https://support.grammarly.com/hc/en-us/articles/39345737251469-Introducing-Multilingual-Suggestions'),
('Grammarly supported languages','https://support.grammarly.com/hc/en-us/articles/115000090971-Does-Grammarly-support-languages-other-than-English'),
('LanguageTool supported languages','https://help.languagetool.org/hc/en-us/articles/39254526141463-What-languages-does-LanguageTool-support'),
('LanguageTool language coverage overview','https://dev.languagetool.org/languages')]
for name,url in refs: bullet(f'{name}: {url}')
para('Web documentation accessed on 12 December 2026. Product feature availability may change; verify the current interface and plan during the practical product test.')

out=os.path.join(BASE,'Assignment1_Technical_Report.docx'); doc.save(out); print(out)
