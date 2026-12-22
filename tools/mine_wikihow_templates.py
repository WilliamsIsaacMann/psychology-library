#!/usr/bin/env python3
"""Mine the COMPLETE sentence-template inventory from the local wikiHow corpus.

Every usable sentence is generalised to a skeleton with slots
({adjective} {noun} {gerund} {adverb} {verb} {number}); the output file contains
the full inventory, not a filtered top list, organised for learning how wikiHow
explains a concept. Chrome/navigation lines are excluded.

Reads style-corpus/wiki-how/*.txt (gitignored, local only).
Writes data/style/wiki-how-templates.md.

Run from the Psychology-Library folder:  python3 tools/mine_wikihow_templates.py
"""
import collections
import glob
import os
import re

CORPUS = "style-corpus/wiki-how"
OUT = "data/style/wiki-how-templates.md"

DET = {"your", "the", "a", "an", "this", "that", "these", "those", "some", "many",
       "more", "less", "their", "his", "her", "its", "our", "my"}
FUNCTION = {"to", "on", "with", "when", "and", "or", "of", "in", "at", "for", "from",
            "by", "as", "if", "about", "into", "over", "up", "down", "out", "off",
            "someone", "people", "them", "person", "others", "other", "it", "you",
            "yourself", "you're", "not", "no", "never", "always", "also", "just",
            "really", "very", "then", "than", "so", "but", "while", "before", "after",
            "once", "again", "together", "much", "every", "each", "i", "we", "they",
            "he", "she", "who", "what", "how", "why", "where", "which", "there",
            "here", "don't", "doesn't", "isn't", "can't", "won't", "it's", "that's",
            "you'll", "you've", "i'm", "we're", "they're", "can", "will", "may",
            "might", "should", "would", "could", "do", "does", "did", "is", "are",
            "was", "were", "be", "been", "have", "has", "had", "one", "two", "three"}
NOISE = re.compile(
    r"(download pdf|not helpful|helpful$|updated:|submit a tip|^thanks|"
    r"^name$|^x$|^video$|^article$|^expert q&a$|^show more|^show less|"
    r"^part \d of \d|^section \d of \d|^co-authored|^by wikihow staff|"
    r"^there are|^this article (has|was)|wikihow|discussion|subscribe|"
    r"newsletter|cookie|privacy|terms of use|sign in|log in|advertise|"
    r"^related articles|^references|^community q&a|^article summary|"
    r"^tips$|^warnings$|^things you|^sources and citations|"
    r"glad this was helpful|your feedback|hide (reader|success)|show (reader|success)|"
    r"reader success|go to source|written by|reviewed by|fact.?checked|last updated|"
    r"\bviews\b|\bvotes?\b|article summary|categories:|image by|licensed under|"
    r"creative commons|^citation|^references|citations? (in|found)|"
    r"^[A-Z][a-z]+( [A-Z]\.)? [A-Z][a-z]+,? (BA|MA|MS|MA|PhD|MD|LPC|LMFT|PsyD|PA|CPA)|"
    r"coach|therapist|psychologist[^.]*$)", re.I)


def sentences():
    for f in sorted(glob.glob(os.path.join(CORPUS, "*.txt"))):
        text = open(f, encoding="utf-8", errors="ignore").read()
        low = text.lower()
        markers = ("references", "external links", "all rights reserved", "embed this",
                   "powered by", "about wikihow", "terms of use", "privacy policy",
                   "was this article accurate", "random article", "you might also like",
                   "trending articles", "wikihow newsletter", "discuss this article")
        cut = len(text)
        for mk in markers:
            i = low.rfind(mk)
            if i > len(text) * 0.5 and i < cut:
                cut = i
        text = text[:cut]
        for raw in re.split(r"(?<=[.!?])\s+|\n", text):
            s = re.sub(r"\s+", " ", raw).strip()
            if not (3 < len(s) < 200) or NOISE.search(s) or not re.search(r"[a-z]", s):
                continue
            words = re.findall(r"[A-Za-z']+", s)
            lower_words = [w for w in words if w[0].islower()]
            if len(words) < 3 or (len(words) >= 4 and len(lower_words) < 2):
                continue  # title-case chrome like "Ask a Question"
            if s[-1] not in ".!?": 
                continue  # headings/chrome, not sentences
            if s.endswith("?") and len(re.findall(r"\b[A-Z][a-z]+", s)) * 2 >= len(s.split()):
                continue  # title-case quiz questions
            if re.search(r"(you're all set|glad this was helpful|did this .* help|"
                         r"we're committed|even \$1|helps us in our mission|"
                         r"include your email address|cited in this article|"
                         r"nonprofit organization dedicated|in this case, \d+% of readers|"
                         r"journal archive from|bottom of the page)", s, re.I):
                continue
            yield s


def tokenize(s):
    return re.findall(r"[A-Za-z']+|\d+|[^A-Za-z'\s\d]", s)


def clean(w):
    return w.lower().strip("'")


def main():
    sents = list(sentences())

    # rough word classes from context frequency
    after_det = collections.Counter()
    after_to = collections.Counter()
    for s in sents:
        toks = [clean(t) for t in tokenize(s)]
        for i, w in enumerate(toks):
            if w in DET and i + 1 < len(toks):
                after_det[toks[i + 1]] += 1
            if w == "to" and i + 1 < len(toks):
                after_to[toks[i + 1]] += 1
    nouns = {w for w, n in after_det.items() if n >= 3}
    before_noun = collections.Counter()
    for s in sents:
        toks = [clean(t) for t in tokenize(s)]
        for i in range(len(toks) - 1):
            if toks[i + 1] in nouns:
                before_noun[toks[i]] += 1
    adjectives = {w for w, n in before_noun.items() if n >= 3 and w not in DET}

    def classify(w, nxt=""):
        if w in FUNCTION or w in DET:
            return w
        if w.isdigit():
            return "{number}"
        if w.endswith("ing") and len(w) > 5:
            return "{gerund}"
        if w.endswith("ly") and len(w) > 4:
            return "{adverb}"
        if w in nouns:
            return "{noun}"
        if (w in adjectives or nxt in nouns) and nxt not in FUNCTION:
            return "{adjective}"
        if w.endswith("s") and len(w) > 3:
            return "{noun}"
        if w in after_to:
            return "{verb}"
        return "{noun}"

    def skeleton(s):
        toks = tokenize(s)
        out = []
        for idx, t in enumerate(toks):
            w = clean(t)
            if not re.match(r"^[a-z']+$", w):
                out.append("{number}" if t.isdigit() else t)
                continue
            nxt = clean(toks[idx + 1]) if idx + 1 < len(toks) else ""
            out.append(classify(w, nxt))
        key = " ".join(out)
        return re.sub(r" ([.,!?;:])", r"\1", key)

    inv = collections.defaultdict(lambda: {"count": 0, "examples": [], "fillers": collections.defaultdict(collections.Counter)})
    for s in sents:
        key = skeleton(s)
        if key.count("{") == 0:
            continue
        e = inv[key]
        e["count"] += 1
        if len(e["examples"]) < 3 and s not in e["examples"]:
            e["examples"].append(s)
        toks = tokenize(s)
        for idx, t in enumerate(toks):
            w = clean(t)
            nxt = clean(toks[idx + 1]) if idx + 1 < len(toks) else ""
            slot = classify(w, nxt) if re.match(r"^[a-z']+$", w) else None
            m = re.match(r"\{(\w+)\}", slot or "")
            if m:
                e["fillers"][m.group(1)][w] += 1

    ranked = sorted(inv.items(), key=lambda kv: -kv[1]["count"])

    lines = [
        "# wikiHow sentence templates - complete inventory",
        "",
        f"Mined from {len(glob.glob(os.path.join(CORPUS, '*.txt')))} wikiHow pages "
        f"({len(sents)} usable sentences -> {len(inv)} distinct skeletons) with "
        "`tools/mine_wikihow_templates.py`.",
        "Slots: `{adjective}` `{noun}` `{gerund}` `{adverb}` `{verb}` `{number}`.",
        "Purpose: learn how wikiHow SPEAKS AND EXPLAINS - reuse the bones, fill with our content.",
        "",
        "## How wikiHow explains a concept (observed shape)",
        "",
        "```",
        "HOOK      -> acknowledge the reader's situation     (If you're {gerund} with {noun}, you're not alone.)",
        "PROMISE   -> what the page delivers, counted          (Keep reading for {number} {noun} you can {verb}.)",
        "DEFINE    -> plain words first                        ({noun} is {noun} that {verb}s when {noun}.)",
        "MECHANISM -> what happens and why                     (When you {verb} {noun}, {noun} {verb}s {noun}.)",
        "EXAMPLE   -> a recognisable situation                 (For example, if {noun} {verb}s, {noun} often {verb}s.)",
        "EVIDENCE  -> expert or source line                    ({noun} says {noun} is a {adjective} way to {verb}.)",
        "REASSURE  -> normalise, no overpromise                (It's {adjective} to {verb} at first. Most people {verb}.)",
        "TRANSITION-> move the reader forward                  (Once you've {verb}ed {noun}, {noun} becomes {adjective}er.)",
        "```",
        "",
        "## Top skeletons (with real examples and slot values)",
        "",
    ]
    for i, (key, data) in enumerate(ranked[:150], 1):
        lines.append(f"### {i}. `{key}`  ({data['count']} hits)")
        for e in data["examples"][:2]:
            lines.append(f"- e.g. “{e}”")
        bits = []
        for slot, vals in data["fillers"].items():
            top = [w for w, _ in vals.most_common(8)]
            if top:
                bits.append(f"`{{{slot}}}`: " + ", ".join(top))
        if bits:
            lines.append("- slots: " + " · ".join(bits))
        lines.append("")

    lines += ["## Complete inventory (every distinct skeleton, with counts)", "", "```"]
    for key, data in ranked:
        lines.append(f"{data['count']:>3} × {key}")
    lines += ["```", ""]

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w", encoding="utf-8").write("\n".join(lines))
    print(f"wrote {OUT}: {len(inv)} skeletons from {len(sents)} sentences")


if __name__ == "__main__":
    main()
