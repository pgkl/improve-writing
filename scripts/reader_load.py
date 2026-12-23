#!/usr/bin/env python3
"""Score English text for grammar that is hard for people to parse.

Based on Clark, Martin and Mahowald (2026), "Why is AI-generated language so
hard to understand?" (arXiv 2610.29162). The paper found that LLM text uses
these features more than human text does:

    noun-stack        three or more nouns in a row ("test suite runtime fix")
    reduced-relative  object relative clause with no "that" ("the house the contractors built")
    long-dependency   a subject far from its verb, or another very long link
    thing-as-person   a thing doing something only people do ("the config wants")
    noun-as-verb      a noun used as a verb ("calendar it", "footnote it")
    rare-word         a word that is rare in general English
    coinage           an invented hyphen compound ("reader-patience budget")
    ai-phrase         a phrase that is common in AI text ("plays a pivotal role")

The first three are structural. The last five are candidates: a reader of the
report must judge each one, because the right answer depends on the audience.
The paper does not measure ai-phrase. The list is references/ai-phrases.txt.

In headings and table cells, the script checks only the wording: thing-as-person,
noun-as-verb and ai-phrase. A heading or a cell can be a short label, so the
script does not check its grammar.

The paper measured rare word pairs with a trigram model over a human corpus.
This script checks only single-word frequency and hyphen compounds, so it does
not catch a rare pair of common words ("patience budget").

Usage:
    reader_load.py FILE
    echo "text" | reader_load.py
    reader_load.py --json FILE
    reader_load.py --compare BEFORE AFTER
    reader_load.py --keep TERMS.txt FILE
    reader_load.py --selftest

A keep file has one term per line ("fuel pump valve", "idempotent"). Lines that
start with "#" are comments. keep-terms.txt next to this skill always applies.

The model is en_core_web_trf when it is installed, else en_core_web_sm. Set
READER_LOAD_MODEL to choose. The small model often tags a verb that ends in -s
as a plural noun, which hides reduced relatives and makes false noun stacks.

Exit 0 normally. With --compare, exit 1 when any feature count goes up.
Exit 2 on a usage error (unknown flag, unreadable file, missing spaCy model).
"""
import argparse
import importlib.util
import json
import os
import re
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_KEEP = os.path.join(SKILL_DIR, "keep-terms.txt")
PHRASES = os.path.join(SKILL_DIR, "references", "ai-phrases.txt")
# The transformer model parses reduced relatives and -s verbs ("promises",
# "passes") much better, but it needs about 2.6 GB of RAM while it runs.
DEFAULT_MODEL = os.environ.get("READER_LOAD_MODEL") or (
    "en_core_web_trf" if importlib.util.find_spec("en_core_web_trf") else "en_core_web_sm")

# Order is the report order.
FEATURES = [
    ("noun-stack", "structure"),
    ("reduced-relative", "structure"),
    ("long-dependency", "structure"),
    ("thing-as-person", "candidate"),
    ("noun-as-verb", "candidate"),
    ("rare-word", "candidate"),
    ("coinage", "candidate"),
    ("ai-phrase", "candidate"),
]
FEATURE_NAMES = [name for name, _ in FEATURES]

PLACEHOLDER = "Codeitem"  # stands in for inline code and URLs; spaCy tags it PROPN
STACK_MIN = 3             # the paper counts three or more nouns
SUBJECT_GAP = 7           # words between a subject and its verb
ARC_GAP = 12              # words across any other single link
RARE_ZIPF = 2.5           # wordfreq Zipf scale: 3 = once per million words

RELATIVIZERS = {"that", "which", "who", "whom", "whose"}
# Relative clauses on these heads fill an adverb slot, not an object slot.
ADVERBIAL_HEADS = {"way", "time", "day", "moment", "reason", "place", "year", "week",
                   "month", "point", "extent", "degree", "case", "period", "minute",
                   "second", "hour", "night", "morning", "evening", "instant"}
# Links that are long by nature and say little about parse difficulty.
# advcl covers a leading "If ..." or "When ..." clause, which readers handle well.
SKIP_ARCS = {"punct", "cc", "conj", "parataxis", "dep", "appos", "meta", "ROOT", "advcl"}

# Verbs that normally take a person (or animal) as the subject.
ANIMATE_VERBS = set("""
want wish crave yearn hope fear worry care like love hate dislike enjoy prefer
believe think know understand realize remember forget learn decide choose intend
trust doubt notice recognize admit agree disagree refuse insist complain pretend
try struggle hesitate panic forgive blame apologize promise lie cheat steal hide
sneak lurk fight bite chew eat swallow gobble devour digest choke starve sleep
wake breathe cry scream laugh smile sing dance bleed whisper shout yell beg plead
hunt chase stalk sniff see hear feel listen suffer grumble nag sulk shrug sigh
gossip judge envy dream imagine guess wonder celebrate mourn grieve whine moan
bark growl live babysit rejoice survive earn
""".split())
# A verb with one of these children links the subject to a description
# ("it feels slow"), which is normal for things.
COPULAR_CHILDREN = {"acomp", "oprd", "attr"}
PERSON_NOUNS = set("""
person people user customer client developer engineer programmer author writer
reader reviewer maintainer contributor owner admin administrator operator manager
lead team teammate colleague partner stakeholder consultant employee staff member
worker contractor student teacher doctor patient child kid man woman friend boss
founder ceo cto analyst designer tester buyer seller vendor company organization
organisation government committee board group community audience human everyone
someone anyone nobody everybody somebody agent subagent assistant model llm bot ai
claude researcher scientist expert specialist executive director leader officer
official parent family
""".split())
INANIMATE_PRONOUNS = {"it", "this", "that", "which", "these", "those"}

# Nouns that LLM and corporate prose often turns into verbs. WordNet lists
# most of them as verbs too, so the lexicon check alone misses them.
DENOMINAL_WATCH = set("""
calendar footnote bookend spotlight headline frontload timebox sunset greenlight
gate surface land ship scope bucket slot thread plumb wire bake leverage action
task message ticket dashboard workshop sandbox architect author impact gift
interface dialogue journal bullet table park ideate solution
""".split())

COMMON_HYPHENATED = set("""
end-to-end real-time open-source built-in opt-in opt-out follow-up up-to-date
read-only well-known high-level low-level long-term short-term one-time full-time
part-time step-by-step day-to-day front-end back-end e-mail self-service
third-party first-party on-premises on-prem sign-in log-in check-in add-on
plug-in pop-up drop-down set-up so-called x-ray t-shirt well-being decision-making
problem-solving fine-tune fine-tuning multi-agent in-house face-to-face peer-to-peer
user-facing customer-facing client-facing data-driven open-ended high-quality
low-cost real-world long-running hands-on year-over-year month-over-month
""".split())
HYPHEN_PREFIXES = {"re", "co", "non", "pre", "post", "multi", "sub", "self", "anti",
                   "semi", "cross", "inter", "intra", "ex", "un", "over", "under",
                   "mid", "half", "all", "well"}
HYPHEN_SUFFIXES = {"based", "like", "free", "wide", "level", "style", "specific", "aware",
                   "friendly", "only", "ready", "driven", "facing", "related", "sized",
                   "scale", "safe", "proof", "first", "heavy", "time", "term"}

_NLP = {}
_LEXICON = {}


class UsageError(Exception):
    pass


def load_nlp(model=DEFAULT_MODEL):
    if model not in _NLP:
        # spacy-transformers pulls in torch, which warns on import.
        import warnings
        warnings.filterwarnings("ignore", category=FutureWarning)
        try:
            import spacy
        except ImportError as e:
            raise UsageError("spaCy is not installed. Run scripts/setup.sh.") from e
        try:
            _NLP[model] = spacy.load(model)
        except OSError as e:
            raise UsageError(f"spaCy model {model!r} is not installed. Run scripts/setup.sh.") from e
    return _NLP[model]


def lexicon(nlp):
    """WordNet lemmas by part of speech. They ship inside the spaCy English model."""
    key = id(nlp)
    if key not in _LEXICON:
        lex = {"noun": set(), "verb": set(), "adj": set(), "adv": set()}
        try:
            index = nlp.get_pipe("lemmatizer").lookups.get_table("lemma_index")
            for pos in lex:
                lex[pos] = set(index.get(pos, []))
        except (KeyError, ValueError):
            pass
        _LEXICON[key] = lex
    return _LEXICON[key]


def zipf(word):
    from wordfreq import zipf_frequency
    return zipf_frequency(word, "en")


# ---------------------------------------------------------------- markdown

FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
TABLE = re.compile(r"^\s*\|")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
QUOTE = re.compile(r"^\s*(?:>\s?)+")
INLINE_CODE = re.compile(r"`+[^`\n]*`+")
URL = re.compile(r"https?://\S+")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
EMPHASIS = re.compile(r"(\*\*|__)")
SINGLE_EMPHASIS = re.compile(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])")
HTML_TAG = re.compile(r"<[^>\n]+>")
SENTINEL = re.compile("\x00(\\d+)\x00")
# "Root cause: the wrapper ..." or "Next: release ...". The parser takes the
# label for the subject, so drop a label of four words or fewer.
LABEL = re.compile(r"^\s*(?:[\w'/-]+\s){0,3}[\w'/-]+:\s+(?=\S)")


def clean_line(line):
    """Strip markdown from one line. Return (text, placeholder positions, originals)."""
    originals = []

    def stash(m):
        originals.append(m.group(0))
        return f"\x00{len(originals) - 1}\x00"

    line = INLINE_CODE.sub(stash, line)
    line = IMAGE.sub("", line)
    line = LINK.sub(r"\1", line)
    line = URL.sub(stash, line)
    line = HTML_TAG.sub("", line)
    line = EMPHASIS.sub("", line)
    line = SINGLE_EMPHASIS.sub(r"\1", line)
    line = LABEL.sub("", line)

    out, positions, kept = [], [], []
    last = 0
    for m in SENTINEL.finditer(line):
        out.append(line[last:m.start()])
        positions.append(sum(len(p) for p in out))
        kept.append(originals[int(m.group(1))])
        out.append(PLACEHOLDER)
        last = m.end()
    out.append(line[last:])
    return "".join(out), positions, kept


def blocks(text):
    """Split markdown into prose blocks. Each block keeps its first source line number."""
    result, current = [], None
    in_fence = in_front = False
    lines = text.split("\n")

    def close():
        nonlocal current
        if current and current["text"].strip():
            result.append(current)
        current = None

    for n, raw in enumerate(lines, start=1):
        if n == 1 and raw.strip() == "---":
            in_front = True
            continue
        if in_front:
            in_front = raw.strip() != "---"
            continue
        if FENCE.match(raw):
            in_fence = not in_fence
            close()
            continue
        if in_fence or not raw.strip():
            close()
            continue
        if HEADING.match(raw) or TABLE.match(raw):
            close()
            cells = raw.strip().strip("|").split("|") if TABLE.match(raw) else [raw.lstrip(" #")]
            for cell in cells:
                cell_text, positions, originals = clean_line(cell.strip())
                if any(c.isalpha() for c in cell_text):
                    result.append({"line": n, "text": cell_text, "label": True,
                                   "placeholders": list(zip(positions, originals))})
            continue
        line = QUOTE.sub("", raw)
        if LIST_ITEM.match(line):
            close()
            line = LIST_ITEM.sub("", line)
        text_part, positions, originals = clean_line(line)
        if current is None:
            current = {"line": n, "text": "", "placeholders": []}
        else:
            current["text"] += "\n"
        offset = len(current["text"])
        current["text"] += text_part
        current["placeholders"] += [(offset + p, o) for p, o in zip(positions, originals)]
    close()
    return result


def render(block, start, end):
    """Text of block[start:end] with inline code and URLs put back."""
    text = block["text"][start:end]
    for pos, original in sorted(block["placeholders"], reverse=True):
        if start <= pos < end:
            rel = pos - start
            text = text[:rel] + original + text[rel + len(PLACEHOLDER):]
    return " ".join(text.split())


# ---------------------------------------------------------------- features

def is_placeholder(tok):
    return tok.text == PLACEHOLDER


def kept(text, keep):
    """True when the whole text is a keep term, or the plural of one."""
    norm = " ".join(text.lower().replace("-", " ").split())
    return norm in keep or (norm.endswith("s") and norm[:-1] in keep)


def stack_size(span, nouns, keep):
    """Count the nouns in a stack. A keep term inside the stack counts as one noun."""
    toks = [t for t in span if t.text != "-"]
    noun_ids = {t.i for t in nouns}
    size, i = len(nouns), 0
    longest = max((len(term.split()) for term in keep), default=0)
    while i < len(toks):
        for n in range(min(longest, len(toks) - i), 1, -1):
            part = toks[i:i + n]
            if kept(" ".join(t.lower_ for t in part), keep):
                size -= max(sum(t.i in noun_ids for t in part) - 1, 0)
                i += n
                break
        else:
            i += 1
    return size


def word_gap(a, b):
    lo, hi = sorted((a.i, b.i))
    return sum(1 for t in a.doc[lo + 1:hi] if not t.is_punct) + 1


def noun_stacks(sent, keep):
    nounish = {"NOUN", "PROPN"}

    def members(tok):
        for child in tok.children:
            if child.dep_ == "compound" and child.pos_ in nounish:
                yield child
                yield from members(child)

    for tok in sent:
        if tok.pos_ not in nounish or (tok.dep_ == "compound" and tok.head.pos_ in nounish):
            continue
        group = [tok, *members(tok)]
        nouns = [t for t in group if not is_placeholder(t)]
        common = [t for t in nouns if t.pos_ == "NOUN"]
        if len(nouns) < STACK_MIN or len(common) < 2:
            continue
        lo, hi = min(t.i for t in group), max(t.i for t in group)
        span = sent.doc[lo:hi + 1]
        if stack_size(span, nouns, keep) >= STACK_MIN:
            yield span, f"{len(nouns)} nouns in a row"


def reduced_relatives(sent, info):
    for tok in sent:
        if tok.dep_ != "relcl" or tok.pos_ not in ("VERB", "AUX"):
            continue
        children = list(tok.children)
        rel = [c for c in children if c.lower_ in RELATIVIZERS or c.tag_ in ("WDT", "WP", "WP$")]
        subject = [c for c in children if c.dep_ == "nsubj" and c not in rel]
        has_object = any(c.dep_ == "dobj" and c not in rel for c in children)
        head = tok.head
        if not subject or has_object or head.lemma_.lower() in ADVERBIAL_HEADS:
            continue
        if rel:
            info["object-relative-with-that"] += 1
            continue
        yield sent.doc[head.i:tok.i + 1], 'object relative clause with no "that"'


def long_dependency(sent):
    worst = None
    for tok in sent:
        if tok.dep_ in SKIP_ARCS or tok.is_punct:
            continue
        gap = word_gap(tok, tok.head)
        is_subject = tok.dep_ in ("nsubj", "nsubjpass", "csubj")
        limit = SUBJECT_GAP if is_subject else ARC_GAP
        if gap >= limit and (worst is None or gap - limit > worst[0]):
            what = "subject" if is_subject else "word"
            worst = (gap - limit, tok, f"{what} '{tok.text}' is {gap} words from '{tok.head.text}'")
    if worst:
        _, tok, detail = worst
        lo, hi = sorted((tok.i, tok.head.i))
        yield sent.doc[lo:hi + 1], detail


def subject_of(verb):
    for child in verb.children:
        if child.dep_ == "nsubj":
            if (child.lower_ in RELATIVIZERS or child.tag_ in ("WDT", "WP")) and verb.dep_ == "relcl":
                return verb.head
            return child
    if verb.dep_ == "conj" and verb.head.pos_ == "VERB":
        return subject_of(verb.head)
    return None


def is_thing(tok):
    if is_placeholder(tok):
        return True
    if tok.pos_ == "PRON":
        return tok.lower_ in INANIMATE_PRONOUNS
    if tok.ent_type_ in ("PERSON", "NORP", "ORG", "GPE"):
        return False
    if tok.lemma_.lower() in PERSON_NOUNS or tok.lower_ in PERSON_NOUNS:
        return False
    return tok.pos_ == "NOUN"


def things_as_people(sent):
    for tok in sent:
        if tok.pos_ != "VERB" or tok.lemma_.lower() not in ANIMATE_VERBS:
            continue
        if any(c.dep_ in COPULAR_CHILDREN for c in tok.children):
            continue
        subject = subject_of(tok)
        if subject is not None and is_thing(subject):
            yield tok, f"'{render_token(subject)}' {tok.text}"


def nouns_as_verbs(sent, keep, lex):
    nouns, verbs = lex["noun"], lex["verb"]
    # A word that WordNet knows as an adjective or adverb is more likely a tagger
    # error ("needlessly verbose") than a new verb.
    other = lex["adj"] | lex["adv"]
    for tok in sent:
        if tok.pos_ != "VERB" or not tok.is_alpha or is_placeholder(tok):
            continue
        lemma, word = tok.lemma_.lower(), tok.lower_
        if len(lemma) < 3 or kept(lemma, keep) or not nouns:
            continue
        if lemma in DENOMINAL_WATCH:
            yield tok, f"'{lemma}' is mainly a noun"
        elif lemma in verbs or lemma in other or word in other:
            continue
        elif lemma in nouns:
            yield tok, f"'{lemma}' is a noun in WordNet, not a verb"
        elif zipf(lemma) < 3.5:
            yield tok, f"'{lemma}' is not in WordNet"


CAMEL = re.compile(r"[a-z][A-Z]")


def rare_words(sent, keep):
    for tok in sent:
        if (not tok.is_alpha or is_placeholder(tok) or len(tok) < 3 or tok.is_upper
                or tok.pos_ in ("PROPN", "NUM", "SYM", "X") or tok.ent_type_
                or CAMEL.search(tok.text)):
            continue
        word = tok.lower_
        if kept(word, keep) or kept(tok.lemma_, keep):
            continue
        score = max(zipf(word), zipf(tok.lemma_.lower()))
        if score < RARE_ZIPF:
            yield tok, f"'{tok.text}' has Zipf frequency {score:.2f}"


def coinages(sent, keep, lex):
    nouns, verbs = lex["noun"], lex["verb"]
    doc, i, end = sent.doc, sent.start, sent.end
    while i < end:
        j = i
        parts = [doc[i]]
        while j + 2 < end and doc[j].whitespace_ == "" and doc[j + 1].text == "-" \
                and doc[j + 1].whitespace_ == "":
            parts.append(doc[j + 2])
            j += 2
        if len(parts) > 1 and all(p.is_alpha for p in parts):
            compound = "-".join(p.lower_ for p in parts)
            joined = compound.replace("-", "_")
            known = (compound in COMMON_HYPHENATED or joined in nouns or joined in verbs
                     or compound in nouns or compound in verbs
                     or parts[0].lower_ in HYPHEN_PREFIXES
                     or parts[-1].lower_ in HYPHEN_SUFFIXES)
            if not known and not kept(compound, keep):
                yield doc[i:j + 1], f"'{compound}' is not a common compound"
        i = j + 1


def load_phrases(path=PHRASES):
    """Read the phrase list. Return (type, phrase, compiled pattern) for each line.

    "a/b" matches either word, "word*" matches any ending, and "..." matches up
    to six words.
    """
    phrases, kind = [], ""
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("## "):
                kind = line[3:]
            if not line or line.startswith("#"):
                continue
            parts = []
            for word in line.lower().split():
                if word == "...":
                    parts.append(r"(?:[^\s]+\s+){0,6}?")
                    continue
                options = "|".join(re.escape(w).replace(r"\*", r"[\w']*") for w in word.split("/"))
                parts.append(f"(?:{options})" + r"[,:;]?\s+")
            pattern = "".join(parts)
            if pattern.endswith(r"[,:;]?\s+"):
                pattern = pattern[:-len(r"[,:;]?\s+")]
            phrases.append((kind, line, re.compile(r"(?<![\w-])" + pattern + r"(?![\w-])")))
    return phrases


def ai_phrases(sent, phrases, keep):
    """Yield each listed phrase once. A longer match hides a shorter one inside it."""
    text = sent.text.lower().replace("\u2019", "'")
    hits = [(m.start(), m.end(), kind) for kind, _, rx in phrases for m in rx.finditer(text)]
    taken = []
    for start, end, kind in sorted(hits, key=lambda h: (h[0] - h[1], h[0])):
        if any(start < e and s < end for s, e in taken) or kept(text[start:end], keep):
            continue
        taken.append((start, end))
        span = sent.doc.char_span(sent.start_char + start, sent.start_char + end,
                                  alignment_mode="expand")
        if span is not None:
            yield span, kind


def render_token(tok):
    return "code" if is_placeholder(tok) else tok.text


# ---------------------------------------------------------------- analysis

def analyze(text, keep=None, model=DEFAULT_MODEL):
    keep = {" ".join(k.lower().replace("-", " ").split()) for k in (keep or set())}
    nlp = load_nlp(model)
    lex = lexicon(nlp)
    findings, counts = [], {name: 0 for name in FEATURE_NAMES}
    info = {"object-relative-with-that": 0}
    words = sentences = 0
    phrases = load_phrases()
    parts = blocks(text)
    for block, doc in zip(parts, nlp.pipe(b["text"] for b in parts)):
        for sent in doc.sents:
            if not any(t.is_alpha for t in sent):
                continue
            sentences += 1
            words += sum(1 for t in sent if t.is_alpha)
            line = block["line"] + block["text"].count("\n", 0, sent.start_char)
            found = []
            label = block.get("label", False)
            if not label:
                for span, detail in noun_stacks(sent, keep):
                    found.append(("noun-stack", span, detail))
                for span, detail in reduced_relatives(sent, info):
                    found.append(("reduced-relative", span, detail))
                for span, detail in long_dependency(sent):
                    found.append(("long-dependency", span, detail))
            for tok, detail in things_as_people(sent):
                found.append(("thing-as-person", doc[tok.i:tok.i + 1], detail))
            as_verb = set()
            for tok, detail in nouns_as_verbs(sent, keep, lex):
                as_verb.add(tok.i)
                found.append(("noun-as-verb", doc[tok.i:tok.i + 1], detail))
            if not label:
                for tok, detail in rare_words(sent, keep):
                    if tok.i not in as_verb:
                        found.append(("rare-word", doc[tok.i:tok.i + 1], detail))
                for span, detail in coinages(sent, keep, lex):
                    found.append(("coinage", span, detail))
            for span, kind in ai_phrases(sent, phrases, keep):
                found.append(("ai-phrase", span, kind))
            for feature, span, detail in found:
                counts[feature] += 1
                findings.append({
                    "feature": feature,
                    "line": line,
                    "sentence": render(block, sent.start_char, sent.end_char),
                    "span": render(block, span.start_char, span.end_char),
                    "detail": detail,
                })
    return {"words": words, "sentences": sentences, "counts": counts,
            "findings": findings, "info": info, "model": model}


def per_k(count, words):
    return 1000.0 * count / words if words else 0.0


def print_report(report, label):
    total = sum(report["counts"].values())
    flagged = len({(f["line"], f["sentence"]) for f in report["findings"]})
    print(f"reader-load: {label}: {total} findings in {flagged} of {report['sentences']} "
          f"sentences ({report['words']} words)")
    last = None
    for f in report["findings"]:
        key = (f["line"], f["sentence"])
        if key != last:
            print(f"\nL{f['line']}  {f['sentence']}")
            last = key
        print(f"    {f['feature']:<17} \"{f['span']}\" ({f['detail']})")
    print(f"\n{'Feature':<18}{'Count':>6}{'Per 1k':>8}  Kind")
    for name, kind in FEATURES:
        c = report["counts"][name]
        print(f"{name:<18}{c:>6}{per_k(c, report['words']):>8.1f}  {kind}")
    print(f"{'TOTAL':<18}{total:>6}{per_k(total, report['words']):>8.1f}")


def compare(before, after):
    rows, worse = [], []
    for name in FEATURE_NAMES:
        b, a = before["counts"][name], after["counts"][name]
        rows.append((name, b, a))
        if a > b:
            worse.append(name)
    tb, ta = sum(before["counts"].values()), sum(after["counts"].values())
    if worse:
        result = f"WORSE ({', '.join(worse)} went up)"
    elif ta < tb:
        result = f"BETTER (total {tb} -> {ta})"
    else:
        result = f"SAME (total {tb} -> {ta})"
    return rows, (tb, ta), result, bool(worse)


def read_keep(paths):
    terms = set()
    for path in paths:
        if not os.path.exists(path):
            if path == DEFAULT_KEEP:
                continue
            raise UsageError(f"keep file not found: {path}")
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    terms.add(line)
    return terms


def read_text(path):
    if path == "-":
        return sys.stdin.read()
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise UsageError(f"cannot read {path}: {e.strerror}") from e


def selftest():
    import unittest
    tests = os.path.join(SKILL_DIR, "tests")
    suite = unittest.defaultTestLoader.discover(tests)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def main(argv):
    parser = argparse.ArgumentParser(description="Score text for grammar that is hard to parse.")
    parser.add_argument("path", nargs="?", default="-", metavar="FILE")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"),
                        help="score two versions and show the change per feature")
    parser.add_argument("--keep", action="append", default=[], metavar="FILE",
                        help="file of approved terms, one per line (repeatable)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="spaCy model name")
    parser.add_argument("--selftest", action="store_true", help="run the tests")
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if args.selftest:
        return selftest()
    try:
        keep = read_keep([DEFAULT_KEEP, *args.keep])
        if args.compare:
            before = analyze(read_text(args.compare[0]), keep, args.model)
            after = analyze(read_text(args.compare[1]), keep, args.model)
            rows, totals, result, worse = compare(before, after)
            if args.json:
                print(json.dumps({"before": before, "after": after, "result": result,
                                  "worse": worse}, indent=2))
            else:
                print(f"model: {args.model}")
                print(f"{'Feature':<18}{'Before':>7}{'After':>7}{'Change':>8}")
                for name, b, a in rows:
                    print(f"{name:<18}{b:>7}{a:>7}{a - b:>+8}")
                print(f"{'TOTAL':<18}{totals[0]:>7}{totals[1]:>7}{totals[1] - totals[0]:>+8}")
                print(f"{'words':<18}{before['words']:>7}{after['words']:>7}"
                      f"{after['words'] - before['words']:>+8}")
                if after["findings"]:
                    print("\nStill flagged in AFTER:")
                    for f in after["findings"]:
                        print(f"  L{f['line']} {f['feature']}: \"{f['span']}\" ({f['detail']})")
                print(f"\nRESULT: {result}")
            return 1 if worse else 0
        report = analyze(read_text(args.path), keep, args.model)
    except UsageError as e:
        print(f"reader-load: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"model: {args.model}")
        print_report(report, "stdin" if args.path == "-" else args.path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
