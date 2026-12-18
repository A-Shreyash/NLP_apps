"""Intelligent context-aware spell checker (Flask backend + algorithm).

Run:  python app.py        (PORT / HOST environment variables are honoured)

Pipeline
  1. Tokenise (offsets preserved) and split the text into sentences.
  2. Protect abbreviations, proper nouns, domain terms and (optionally) Romanised /
     Devanagari Hindi.
  3. Real-word errors: a table of confusion sets (their/there, than/then ...) is scored
     with class-based context cues, not with test-specific words.
  4. Non-word errors: edit-distance candidates are ranked by
         score = wL * lexical similarity + wF * log-frequency + wC * context support
     and the checker abstains when the best score is below a threshold.
  5. The user accepts or rejects every suggestion; the original text is never changed
     automatically.
"""
from __future__ import annotations

import math
import os
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple

try:
    from flask import Flask, jsonify, render_template, request
except ImportError:  # algorithm remains importable (unit tests, evaluation) without Flask
    class Flask:
        def __init__(self, *args, **kwargs): pass
        def get(self, *args, **kwargs): return lambda fn: fn
        def post(self, *args, **kwargs): return lambda fn: fn
        def run(self, *args, **kwargs):
            raise RuntimeError("Flask is not installed. Run: pip install -r requirements.txt")
    def jsonify(value): return value
    def render_template(*args, **kwargs): return ""
    class _Request:
        def get_json(self, *args, **kwargs): return {}
    request = _Request()

try:
    from spellchecker import SpellChecker
except ImportError:
    SpellChecker = None

app = Flask(__name__)

# --------------------------------------------------------------------------- lexicon
FALLBACK_WORDS = set("""
a about accuracy accept achieved algorithm alternatives an and application are at bank bat
before build by can candidate change check computers context correct correction data
deadline depending dictionary discussion doctor document email english evaluation
experiment file files fine tuned form from grammar high here helps hub i in is it join
language learning left lexical machine major meeting model models morning natural near
need not of on original patient please processing project reliable report result review
sentence service station students suggestions submitted submission technology text their
there the this time to train treated two understand using valid was weather welcome we
were window word working yesterday you your see separate received tomorrow she he has have
will meet with use used much many soon sea whether
""".lower().split())


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance (insertion, deletion, substitution)."""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def is_adjacent_transposition(a: str, b: str) -> bool:
    if len(a) != len(b):
        return False
    mism = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return (len(mism) == 2 and mism[1] == mism[0] + 1
            and a[mism[0]] == b[mism[1]] and a[mism[1]] == b[mism[0]])


class FallbackSpell:
    """Minimal offline lexicon; use pyspellchecker for any meaningful evaluation."""
    def __contains__(self, word: str) -> bool:
        return word.lower() in FALLBACK_WORDS

    def candidates(self, word: str):
        return {w for w in FALLBACK_WORDS if edit_distance(word.lower(), w) <= 2}

    @property
    def word_frequency(self):
        return self

    def __getitem__(self, word: str) -> int:
        return 5000 if word.lower() in FALLBACK_WORDS else 1


spell = SpellChecker(language="en") if SpellChecker else FallbackSpell()
USING_FALLBACK = SpellChecker is None

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['\u2019][A-Za-z]+)?|[\u0900-\u097F]+")
ENGLISH_RE = re.compile(r"^[A-Za-z]+(?:['\u2019][A-Za-z]+)?$")
BOUNDARY_RE = re.compile(r"[.!?;\n\u0964]")

# --------------------------------------------------------------------------- protection
DOMAIN_TERMS = {x.lower() for x in [
    "Python", "Flask", "NumPy", "pandas", "TensorFlow", "PyTorch", "BERT", "API", "NLP",
    "SQL", "GitHub", "Hyderabad", "OpenAI", "ChatGPT", "Jupyter", "Kubernetes",
    "JavaScript", "React", "Django", "scikit-learn", "WhatsApp", "iPhone", "Shreya",
    "BITS", "WILP", "Docker", "Salesforce", "Grammarly", "LanguageTool", "pyspellchecker",
    "tokenizer", "tokenization", "lemmatization", "embeddings", "backend", "frontend",
    "dataset", "datasets", "regex", "config", "login", "username", "email", "emails",
    "online", "website", "webpage", "metadata", "runtime", "timestamp", "chatbot",
]}
DOMAIN_COMPOUND_RE = re.compile(
    "|".join(re.escape(t) for t in sorted((t for t in DOMAIN_TERMS if "-" in t), key=len, reverse=True))
    or r"(?!x)x", re.I)
# Hyphenated compounds written with a trailing technical word are also left alone.
HYPHEN_TECH_RE = re.compile(r"\b[A-Za-z]+-(?:[A-Za-z]+)\b")

# --------------------------------------------------------------------------- Hindi support
HINDI_DEVANAGARI = re.compile(r"^[\u0900-\u097F]+$")
HINGLISH_WORDS = set("""
main mai mein hum tum aap tu yeh ye woh wo is us isko usko inko unko mujhe mujhko tumhe
tumko aapko hamein hume unhe mera meri mere tera teri tere tumhara tumhari tumhare hamara
hamari hamare aapka aapki aapke apna apni apne uska uski uske unka unki unke iska iski iske
kya kaun kab kahan kaise kyun kyon kitna kitni kitne kuch koi sab sabhi har ek do teen char
paanch das aur ya lekin par magar toh bhi hi nahi nahin na mat haan ji ho hai hain tha thi
hoon hoga hogi honge ka ki ke ko se me pe pr tak liye liya diya dena lena saath bina baad
pehle pahle phir fir abhi ab jab tab kal aaj parso subah dopahar shaam raat din hafta mahina
saal waqt samay jaldi dheere bahut bohot thoda zyada jyada kam bilkul sirf bas accha acha
achha achhi achchi theek thik sahi galat naya nayi naye purana bada badi chhota chhoti
kharab zaroori zaruri mushkil aasan asaan sundar kaam ghar paani pani khana chai paise paisa
rupaye naam log dost bhai behen beta beti mama papa maa pita dil dimaag baat sawal jawab
madad intezaar intezar kripya dhanyavaad shukriya namaste namaskar alvida maaf maafi mausam
baarish dhoop sardi garmi dukaan bazaar sadak gaadi raha rahi rahe rahenge hua hui hue gaya
gayi gaye gya isme usme inme isse usse ise use unhone maine tumne usne humne aapne kijiye
kijiyega dijiye lijiye chahiye chahta chahti chahte milna milta kabhi hamesha kahin yahan
wahan idhar udhar upar neeche andar bahar paas door jaise waise isliye kyunki agar warna
sakta sakti sakte pata lagta lagti lagte wala wali wale kaisa kaisi kaise
bhej bol dekh sun ruk chal likh padh kha baith uth rakh bata samajh soch bula khol puch
mang laga sikh bech khareed kaat jaan pahunch chah sak
""".split())
HINGLISH_PATTERN = re.compile(
    r"^(?:kar|ja|aa|de|le|bhej|bol|dekh|sun|ruk|chal|mil|likh|padh|kha|pi|so|baith|uth|rakh|"
    r"bata|samajh|soch|bula|khol|puch|mang|laga|sikh|bech|khareed|kaat|pahunch|chah|sak|ho|rah)"
    r"(?:na|ni|ne|ta|ti|te|ega|egi|enge|oge|ogi|ungi|unga|iye|ie|o|ao|a|i|e|ein|en|yega|yegi|yenge|kar|wa|wana)$")


def is_romanized_hindi(lower: str) -> bool:
    return lower in HINGLISH_WORDS or bool(HINGLISH_PATTERN.match(lower))


# --------------------------------------------------------------------------- context engine
FUNC = set("""
the a an this that these those my your his her its our their i you he she it we they me him
us them who whom what which whose in on at by for with from of to into over under between
about after before during through up down out off and but or so if because while although
though as than then not no nor very too also just only still yet even here there now when
where how why all some any each every both either neither such own same other another more
most less few many much is are was were be been being am do does did done have has had
having will would shall should can could may might must cannot can't won't don't doesn't
didn't isn't aren't wasn't weren't it's you're they're we're i'm he's she's that's there's
goes went came comes lies stands remain remains seems seem appears appear exists exist
arose arises happened happens follows used
""".split())
BE = {"is", "are", "was", "were", "be", "been", "being", "isn't", "aren't", "wasn't",
      "weren't", "has", "have", "had", "will", "would", "should", "could", "might", "must",
      "may", "can", "shall"}
THERE_VERBS = {"goes", "went", "came", "comes", "lies", "stands", "remain", "remains",
               "seems", "seem", "appears", "appear", "exists", "exist", "arose", "arises",
               "happened", "happens", "follows"}
BASE_VERBS = set("""go see be do have make get take come send review submit read write call
check find use help join meet attend finish start build run buy ask tell say show give keep
try need want let move open close pay visit""".split())
DEGREE = set("""much late early soon big small fast slow hard difficult expensive tired busy hot
cold long short far close heavy light loud quiet risky dangerous complicated""".split())


def is_content(word: str) -> bool:
    return bool(word) and word not in FUNC and not word.endswith("ly")


def _pair(a: str, b: str, a_cue: bool, b_cue: bool) -> Dict[str, float]:
    """Support for two alternatives from boolean cues; no/conflicting evidence is neutral."""
    if a_cue and not b_cue:
        return {a: 1.0, b: 0.0}
    if b_cue and not a_cue:
        return {a: 0.0, b: 1.0}
    return {a: 0.5, b: 0.5}


YOURE_AFTER = {"welcome", "going", "doing", "being", "working", "coming", "looking", "getting",
               "trying", "making", "not", "very", "so", "too", "always", "never", "just",
               "really", "all", "also", "still", "sure", "correct", "late", "early", "ready",
               "invited", "done", "free", "kind", "able", "a", "an", "the", "such"}
SEE_L = {"can", "can't", "cannot", "could", "couldn't", "will", "won't", "would", "to",
         "please", "not", "don't", "didn't", "let", "let's", "i", "we", "you", "they", "he",
         "she", "must", "should", "may", "might", "who"}
SEE_R = {"it", "this", "that", "if", "what", "how", "why", "them", "him", "her", "us", "result"}
SEA_L = {"deep", "blue", "open", "red", "black", "north", "dead", "arabian", "mediterranean",
         "calm", "rough", "the", "a"}
SEA_R = {"level", "water", "food", "shore", "side", "breeze", "gull", "creature"}
MOTION = {"travelled", "traveled", "travelling", "traveling", "come", "came", "comes", "coming",
          "away", "far", "apart", "differ", "differs", "different", "arrived", "arrive",
          "returned", "return", "escape", "escaped", "suffer", "suffering", "resulting"}
FORM_L = {"the", "a", "an", "my", "your", "his", "her", "our", "their", "application",
          "registration", "online", "blank", "tax", "consent", "feedback", "contact"}
FORM_R = {"filled", "submitted", "downloaded", "attached", "completed"}
WEATHER_L = {"the", "a", "good", "bad", "nice", "cold", "hot", "warm", "cool", "rainy", "sunny",
             "this", "great", "lovely", "wet", "dry", "fine", "beautiful", "stormy"}
WEATHER_R = {"is", "was", "looks", "forecast", "report", "conditions", "app", "station"}
WHETHER_L = {"wonder", "wondered", "ask", "asked", "know", "knew", "decide", "decided",
             "check", "unsure", "unclear", "doubt", "depends", "depend", "matter",
             "regardless", "determine", "about", "question"}
WHETHER_R = {"or", "to", "it", "we", "they", "you", "he", "she", "i", "there"}
COMPARATIVE = set("""more less rather other better worse fewer greater smaller larger higher
lower older younger easier harder faster slower bigger stronger cheaper longer shorter""".split())
COMP_STOP = set("""never after later ever whenever however together there here where answer number
water paper order remember consider further another under over other""".split())
ITS_NOUNS = {"own", "name", "value", "purpose", "size", "shape", "color", "colour", "owner",
             "use", "results", "features", "performance", "accuracy", "output", "input"}
ITS_AFTER = {"a", "an", "the", "not", "been", "very", "so", "too", "going", "also", "just",
             "always", "never", "really", "now", "time", "because", "getting", "important",
             "good", "bad", "ok", "okay", "true", "clear", "raining", "easy", "hard", "possible",
             "likely", "still", "only", "all", "my", "your", "our", "what", "how", "about"}
AFFECT_L = {"will", "would", "could", "can", "may", "might", "to", "not", "does", "did",
            "don't", "doesn't", "didn't", "adversely", "negatively", "positively", "strongly",
            "directly", "greatly"}
EFFECT_L = {"the", "an", "no", "any", "side", "its", "this", "that", "positive", "negative",
            "significant", "adverse", "lasting", "overall", "major", "little", "same", "desired"}
LOSE_L = {"to", "will", "would", "can", "could", "don't", "won't", "might", "may", "you", "we",
          "i", "they", "never", "didn't", "doesn't", "should", "must"}
LOOSE_L = {"a", "the", "too", "very", "so", "come", "came", "get", "got", "set", "quite", "is",
           "are", "was", "feels", "looks"}
ACCEPT_L = {"will", "can", "to", "cannot", "please", "we", "i", "they", "would", "could", "must",
            "don't", "didn't"}
ACCEPT_R = {"payment", "payments", "terms", "offer", "invitation", "apology", "responsibility",
            "cookies"}
EXCEPT_L = {"everyone", "everything", "all", "nobody", "nothing", "anyone", "anybody", "none",
            "always", "every", "everybody", "everywhere"}


def _comparative(w: str) -> bool:
    return w in COMPARATIVE or (w.endswith("er") and len(w) > 4 and w not in COMP_STOP)


# Each set: members, cue function -> {member: bool}, and a reason per member.
def _cues_there_their(l, r, rc):
    return {"there": r in BE or r in THERE_VERBS or r in {"and", "but", "so", "again", "now", "because", "where"} or r == "",
            "their": is_content(r)}


def _cues_your(l, r, rc):
    return {"you're": r in YOURE_AFTER,
            "your": is_content(r) and r not in YOURE_AFTER and not r.endswith(("ing", "ed"))}


def _cues_to_too(l, r, rc):
    return {"too": r in DEGREE or (r == "" and l in {"me", "you", "him", "her", "us", "them", "it", "i", "we", "they", "he", "she"}),
            "to": r in BASE_VERBS or rc or r in {"the", "a", "an", "my", "his", "her", "their", "our", "your", "this", "that", "these", "those", "me", "you", "him", "us", "them"}}


def _cues_from_form(l, r, rc):
    return {"from": l in MOTION or rc, "form": l in FORM_L or r in FORM_R}


def _cues_see_sea(l, r, rc):
    return {"see": l in SEE_L or r in SEE_R, "sea": l in SEA_L or r in SEA_R}


def _cues_weather(l, r, rc):
    return {"weather": l in WEATHER_L or r in WEATHER_R, "whether": l in WHETHER_L or r in WHETHER_R}


def _cues_than(l, r, rc):
    return {"than": _comparative(l), "then": l in {"and", "but", "so", "first", "next", "just", "until", "now"}}


def _cues_its(l, r, rc):
    return {"it's": r in ITS_AFTER, "its": r in ITS_NOUNS}


def _cues_affect(l, r, rc):
    return {"affect": l in AFFECT_L, "effect": l in EFFECT_L}


def _cues_lose(l, r, rc):
    return {"lose": l in LOSE_L, "loose": l in LOOSE_L}


def _cues_accept(l, r, rc):
    return {"accept": l in ACCEPT_L or r in ACCEPT_R, "except": l in EXCEPT_L or r == "for"}


CONFUSION_SETS = [
    (("there", "their"), _cues_there_their, {
        "there": "A verb or clause boundary follows, which indicates existence or location.",
        "their": "A content word follows, which indicates possession."}),
    (("you're", "your"), _cues_your, {
        "you're": "'you are' fits the following word.",
        "your": "A noun follows, which indicates possession."}),
    (("to", "too"), _cues_to_too, {
        "too": "'too' expresses excess before an adjective/adverb such as 'much' or 'late'.",
        "to": "'to' is the preposition/infinitive marker before a verb, determiner or place."}),
    (("from", "form"), _cues_from_form, {
        "from": "Motion/origin wording or a following place name indicates origin.",
        "form": "A determiner before it, or a document verb after it, indicates the noun 'form'."}),
    (("see", "sea"), _cues_see_sea, {
        "see": "A modal/subject before it requires the verb 'see'.",
        "sea": "A water-related modifier or determiner indicates the noun 'sea'."}),
    (("weather", "whether"), _cues_weather, {
        "weather": "Climate wording nearby indicates atmospheric conditions.",
        "whether": "An uncertainty verb or clause pronoun nearby introduces alternatives."}),
    (("than", "then"), _cues_than, {
        "than": "A comparative before it requires 'than'.",
        "then": "A sequencing word before it requires 'then' (next/at that time)."}),
    (("its", "it's"), _cues_its, {
        "it's": "A following article/adverb/adjective indicates 'it is'.",
        "its": "A following noun indicates possession."}),
    (("affect", "effect"), _cues_affect, {
        "affect": "A modal or 'to' before it requires the verb 'affect'.",
        "effect": "A determiner or modifier before it requires the noun 'effect'."}),
    (("lose", "loose"), _cues_lose, {
        "lose": "A modal, pronoun or 'to' before it requires the verb 'lose'.",
        "loose": "A determiner, 'too' or linking verb before it requires the adjective 'loose'."}),
    (("accept", "except"), _cues_accept, {
        "accept": "A modal/subject before it, or an object like 'terms', requires 'accept'.",
        "except": "A universal quantifier before it, or 'for' after it, requires 'except'."}),
]
CONFUSION_INDEX = {m: entry for entry in CONFUSION_SETS for m in entry[0]}
REAL_WORD_MARGIN = 0.5


def context_support(candidate: str, left: str = "", right: str = "", right_cap: bool = False) -> float:
    """Context support in [0,1] for a candidate; 0.5 means no contextual evidence."""
    entry = CONFUSION_INDEX.get(candidate.lower())
    if not entry:
        return 0.5
    members, cue_fn, _ = entry
    cues = cue_fn(left.lower(), right.lower(), right_cap)
    a, b = members
    return _pair(a, b, cues[a], cues[b])[candidate.lower()]


def contextual_suggestion(word: str, left: str, right: str, right_cap: bool = False) -> Optional[Tuple[str, str]]:
    """Real-word error check: does context clearly favour the other member of a confusion set?"""
    w = word.lower()
    entry = CONFUSION_INDEX.get(w)
    if not entry:
        return None
    members, cue_fn, why = entry
    a, b = members
    cues = cue_fn(left.lower(), right.lower(), right_cap)
    support = _pair(a, b, cues[a], cues[b])
    other = b if w == a else a
    if support[other] - support[w] >= REAL_WORD_MARGIN:
        return other, f"{why[other]} (context: '{left or '^'} _ {right or '$'}')"
    return None


# --------------------------------------------------------------------------- ranking
DEFAULT_WEIGHTS = (0.60, 0.25, 0.15)   # lexical, frequency, context
ABSTAIN_THRESHOLD = 0.62
CODEMIX_ABSTAIN_THRESHOLD = 0.80       # stricter when most of the sentence is not English


def _frequency_score(candidate: str) -> float:
    try:
        freq = float(spell.word_frequency[candidate])
    except Exception:
        freq = 0.0
    return min(1.0, math.log1p(max(0.0, freq)) / math.log1p(10000.0))


def rank_candidates(word: str, left: str = "", right: str = "", limit: int = 5,
                    weights: Tuple[float, float, float] = DEFAULT_WEIGHTS,
                    doc_words=frozenset(), right_cap: bool = False) -> List[dict]:
    """Rank dictionary candidates by weighted lexical, frequency and contextual evidence."""
    wl, wf, wc = weights
    lower = word.lower()
    try:
        candidates = set(spell.candidates(lower) or [])
    except Exception:
        candidates = set()
    candidates.discard(lower)
    scored = []
    for candidate in candidates:
        candidate = candidate.lower()
        distance = edit_distance(lower, candidate)
        if distance > max(2, len(lower) // 3):
            continue
        similarity = SequenceMatcher(None, lower, candidate).ratio()
        if is_adjacent_transposition(lower, candidate):
            similarity = max(similarity, 0.95)   # a transposition costs 2 in Levenshtein but is one slip
        frequency = _frequency_score(candidate)
        context = context_support(candidate, left, right, right_cap)
        if context == 0.5 and candidate in doc_words:
            context = 0.7                          # same word used correctly elsewhere in the text
        score = wl * similarity + wf * frequency + wc * context
        reason = (f"similarity={similarity:.2f}x{wl}, frequency={frequency:.2f}x{wf}, "
                  f"contextual compatibility={context:.2f}x{wc}.")
        scored.append((score, candidate, reason))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [{"word": c, "score": round(s, 3), "reason": reason} for s, c, reason in scored[:limit]]


def _preserve_case(source: str, replacement: str) -> str:
    if source.isupper() and len(source) > 1:
        return replacement.upper()
    if source[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def is_known_word(lower: str) -> bool:
    """Dictionary lookup that also accepts regular contractions and possessives."""
    if lower in spell:
        return True
    if "'" in lower:
        stem, _, suffix = lower.partition("'")
        if suffix in {"s", "re", "ve", "ll", "d", "m"} and (stem in spell or stem in {"i"}):
            return True
        if suffix == "t" and stem.endswith("n") and (stem[:-1] in spell or stem in {"can", "won", "don"}):
            return True
    return False


# --------------------------------------------------------------------------- main entry
def check_text(text: str, multilingual: bool = False,
               weights: Tuple[float, float, float] = DEFAULT_WEIGHTS) -> dict:
    tokens = list(TOKEN_RE.finditer(text))
    n = len(tokens)
    bound_before = [True] * n
    bound_after = [True] * n
    sentence_id = [0] * n
    for i, m in enumerate(tokens):
        if i:
            gap = text[tokens[i - 1].end():m.start()]
            bound_before[i] = bool(BOUNDARY_RE.search(gap))
            bound_after[i - 1] = bound_before[i]
            sentence_id[i] = sentence_id[i - 1] + (1 if bound_before[i] else 0)
    protected_spans = [(m.start(), m.end()) for m in DOMAIN_COMPOUND_RE.finditer(text)]
    for m in HYPHEN_TECH_RE.finditer(text):      # hyphenated compounds: judge parts leniently
        protected_spans.append((m.start(), m.end()))

    def in_protected(m) -> bool:
        return any(s <= m.start() and m.end() <= e for s, e in protected_spans)

    lowers = [t.group(0).lower().replace("\u2019", "'") for t in tokens]
    doc_words = {w for w in lowers if ENGLISH_RE.fullmatch(w) and is_known_word(w)}

    # Fraction of non-English tokens per sentence (token-level language evidence).
    non_english: Dict[int, int] = {}
    total: Dict[int, int] = {}
    for i, m in enumerate(tokens):
        total[sentence_id[i]] = total.get(sentence_id[i], 0) + 1
        w = m.group(0)
        if HINDI_DEVANAGARI.match(w) or (multilingual and is_romanized_hindi(lowers[i]) and not is_known_word(lowers[i])) \
                or (multilingual and lowers[i] in HINGLISH_WORDS):
            non_english[sentence_id[i]] = non_english.get(sentence_id[i], 0) + 1

    issues, retained = [], []
    for i, match in enumerate(tokens):
        word = match.group(0)
        lower = lowers[i]
        if HINDI_DEVANAGARI.match(word):
            retained.append({"word": word, "start": match.start(), "end": match.end(),
                             "reason": "Devanagari token: no Hindi spelling model, original retained."})
            continue
        if len(lower) == 1:
            continue
        left = lowers[i - 1] if i and not bound_before[i] else ""
        right = lowers[i + 1] if i + 1 < n and not bound_after[i] else ""
        right_cap = bool(right) and tokens[i + 1].group(0)[:1].isupper()
        sentence_initial = bound_before[i]

        if lower in DOMAIN_TERMS or in_protected(match):
            retained.append({"word": word, "start": match.start(), "end": match.end(),
                             "reason": "Protected domain term."})
            continue
        if len(word) > 1 and word.isupper():
            retained.append({"word": word, "start": match.start(), "end": match.end(),
                             "reason": "Abbreviation / acronym (all capitals)."})
            continue
        if any(c.isupper() for c in word[1:]) and not word.isupper():
            retained.append({"word": word, "start": match.start(), "end": match.end(),
                             "reason": "Mixed-case identifier or brand name."})
            continue
        if word[:1].isupper() and not sentence_initial and not is_known_word(lower):
            retained.append({"word": word, "start": match.start(), "end": match.end(),
                             "reason": "Capitalised unknown word inside a sentence: treated as a proper noun."})
            continue
        if multilingual and is_romanized_hindi(lower) and not (lower in CONFUSION_INDEX):
            retained.append({"word": word, "start": match.start(), "end": match.end(),
                             "reason": "Romanised Hindi (lexicon or verb-morphology match)."})
            continue

        context = contextual_suggestion(lower, left, right, right_cap)
        if context:
            suggestion, explanation = context
            issues.append({
                "word": word, "start": match.start(), "end": match.end(),
                "type": "real-word/contextual",
                "suggestions": [{"word": _preserve_case(word, suggestion), "score": 0.90,
                                 "reason": explanation}],
                "explanation": explanation})
            continue

        if not is_known_word(lower):
            sid = sentence_id[i]
            mixed = multilingual and total[sid] and non_english.get(sid, 0) / total[sid] >= 0.3
            threshold = CODEMIX_ABSTAIN_THRESHOLD if mixed else ABSTAIN_THRESHOLD
            suggestions = rank_candidates(lower, left, right, weights=weights,
                                          doc_words=doc_words, right_cap=right_cap)
            if suggestions and suggestions[0]["score"] >= threshold:
                for item in suggestions:
                    item["word"] = _preserve_case(word, item["word"])
                note = (" The sentence is code-mixed, so a stricter confidence threshold was applied."
                        if mixed else "")
                issues.append({
                    "word": word, "start": match.start(), "end": match.end(),
                    "type": "non-word", "suggestions": suggestions,
                    "explanation": ("Not in the English lexicon. Candidates are ranked by edit similarity, "
                                    "dictionary frequency and context." + note)})
            else:
                issues.append({
                    "word": word, "start": match.start(), "end": match.end(),
                    "type": "unresolved", "suggestions": [],
                    "explanation": ("No candidate met the confidence threshold "
                                    f"({threshold:.2f}); the original word is retained for your review.")})

    return {
        "original": text,
        "corrected": text,
        "issues": issues,
        "retained": retained,
        "lexicon": "pyspellchecker" if not USING_FALLBACK else "offline fallback (install requirements for evaluation)",
        "message": "Review each suggestion. Text is never changed without user approval."
    }


# --------------------------------------------------------------------------- Flask routes
@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/check")
def api_check():
    payload = request.get_json(silent=True) or {}
    text = payload.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Please enter non-empty text."}), 400
    if len(text) > 10000:
        return jsonify({"error": "Please limit input to 10,000 characters."}), 400
    result = check_text(text, multilingual=bool(payload.get("multilingual", False)))
    print("\n--- SPELL CHECK ---\nORIGINAL:", result["original"],
          "\nISSUES:", [(i["word"], i["type"], [s["word"] for s in i["suggestions"]]) for i in result["issues"]], "\n")
    return jsonify(result)


@app.post("/api/print")
def api_print():
    payload = request.get_json(silent=True) or {}
    original = payload.get("original", "")
    corrected = payload.get("corrected", "")
    if not isinstance(original, str) or not isinstance(corrected, str):
        return jsonify({"error": "Invalid text payload."}), 400
    print("\n--- USER-APPROVED RESULT ---\nORIGINAL TEXT:", original,
          "\nCORRECTED TEXT:", corrected, "\n")
    return jsonify({"status": "printed"})


if __name__ == "__main__":
    # Loopback by default so the app is not exposed on the network; set HOST=0.0.0.0 to share it.
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")), debug=False)
