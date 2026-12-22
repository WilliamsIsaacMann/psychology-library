#!/usr/bin/env python3
"""Style gate for guide JSONs - enforces the wikiHow-derived voice mechanically.

Checks every editorial field of a guide against the rules in
data/style/wiki-how-voice.md and prints errors/warnings. Agents must reach
0 errors before a rewrite is considered done.

Run:  python3 tools/check_guide_style.py data/guides/<slug>.json
"""
import json
import re
import subprocess
import sys

META = re.compile(r"\b(the library|this guide|in this guide|the map|the frame)\b", re.I)
JARGON = re.compile(r"\b(thus|hence|moreover|furthermore|thereby|utilize|utilise|conceptualize|"
                    r"consequently|nevertheless|in order to|prior to|subsequently|"
                    r"aforementioned|leverage|facilitate)\b", re.I)
PROMO = re.compile(r"\b(very|really|incredibly|amazing|powerful|ultimate|life-changing)\b", re.I)
CONCRETE = re.compile(r"(\d|e\.g\.|for example|imagine|“|\"|: |[A-Z][a-z]+ (et al|says|notes|warns))")
EDITORIAL = ("intro", "subtitle", "paras", "teach", "why", "background", "examples", "list", "heading")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def walk(node, out):
    if isinstance(node, str):
        out.append(node)
    elif isinstance(node, list):
        for x in node:
            walk(x, out)


def main(path):
    g = json.load(open(path))
    errors, warnings, lens = [], [], []
    fields = [(k, g.get(k)) for k in EDITORIAL]
    for i, s in enumerate(g["sections"], 1):
        for k in EDITORIAL:
            if k in s:
                fields.append((f"#{i}.{k}", s[k]))
    for name, val in fields:
        texts = []
        walk(val, texts)
        for t in texts:
            if name.endswith("heading"):
                if len(t.split()) > 10:
                    warnings.append(f"{name}: heading longer than 10 words: {t!r}")
                continue
            run = 0
            for sent in sentences(t):
                n = len(sent.split())
                lens.append(n)
                if n > 28:
                    errors.append(f"{name}: sentence of {n} words (cap 28): {sent[:80]!r}...")
                elif n > 24:
                    warnings.append(f"{name}: long sentence ({n} words)")
                run = run + 1 if n < 9 else 0
                if run >= 3:
                    errors.append(f"{name}: {run} short sentences in a row - develop the idea: {sent[:60]!r}...")
            if ";" in t:
                errors.append(f"{name}: semicolon (split the sentence): {t[:70]!r}")
            for m in JARGON.finditer(t):
                errors.append(f"{name}: academic connector {m.group(0)!r}: {t[:70]!r}")
            for para in [t]:
                colons = para.count(":")
                dashes = para.count(" - ")
                if colons >= 2:
                    errors.append(f"{name}: {colons} colons in one paragraph")
                elif colons == 1:
                    tail = para.split(":", 1)[1]
                    if "," not in tail and "“" not in tail and "\"" not in tail:
                        warnings.append(f"{name}: colon not introducing a list or quote")
                if dashes >= 2:
                    errors.append(f"{name}: {dashes} spaced dashes in one paragraph")
                elif dashes == 1:
                    warnings.append(f"{name}: spaced dash (wikiHow rate is 0.15 per 1000 words)")
            for m in META.finditer(t):
                errors.append(f"{name}: meta phrase {m.group(0)!r} in: {t[:80]!r}")
            for m in PROMO.finditer(t):
                warnings.append(f"{name}: promo word {m.group(0)!r}")
            if name.endswith("paras") and len(t.split()) > 25 and not CONCRETE.search(t):
                warnings.append(f"{name}: abstract paragraph (no number, example, quote or name): {t[:70]!r}...")
    # idea density: each section must explain (mechanism) and should bound (limit)
    MECH = re.compile(r"\b(because|means|works|happens|so that|when you|if you|that is why|which is why)\b", re.I)
    LIMIT = re.compile(r"\b(unless|but|only if|only when|fails|doesn't work|does not work|not always|except|with limits?)\b", re.I)
    for i, s in enumerate(g["sections"], 1):
        texts = []
        for k in ("paras", "teach", "why", "background"):
            walk(s.get(k), texts)
        prose = " ".join(texts)
        if prose:
            if not MECH.search(prose):
                errors.append(f"#{i}: no mechanism sentence (why/how it works) in the explanation")
            if not LIMIT.search(prose):
                warnings.append(f"#{i}: no limit/caveat sentence (when it fails)")
    # quotes must be unchanged vs HEAD
    try:
        old = json.loads(subprocess.check_output(["git", "show", f"HEAD:{path}"]))
        for i, (o, n) in enumerate(zip(old["sections"], g["sections"]), 1):
            if o.get("quotes") != n.get("quotes"):
                errors.append(f"#{i}: quotes changed vs HEAD")
    except subprocess.CalledProcessError:
        warnings.append("could not compare with HEAD (file untracked?)")
    avg = sum(lens) / len(lens) if lens else 0
    if lens:
        targets = {"1-6": (12.2, 1, 6), "7-14": (31.7, 7, 14), "15-25": (39.3, 15, 25), "26+": (16.8, 26, 99)}
        for band_name, (target, lo, hi) in targets.items():
            share = sum(1 for l in lens if lo <= l <= hi) / len(lens) * 100
            if abs(share - target) > 10:
                errors.append(f"distribution: {share:.0f}% of sentences are {band_name} words (wikiHow: {target:.0f}%)")
        if not (14 <= avg <= 20):
            errors.append(f"distribution: average {avg:.1f} words (wikiHow: 17.3)")
    print(f"{path}: {len(lens)} sentences, avg {avg:.1f} words, max {max(lens) if lens else 0}")
    for e in errors[:25]:
        print("ERROR  ", e)
    for w in warnings[:20]:
        print("warning", w)
    print(f"-> {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
