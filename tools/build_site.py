#!/usr/bin/env python3
"""Build the local Psychology Concept Library site from the research corpus.

Usage:  python3 tools/build_site.py

Reads:
  data/concepts/<channel-slug>.json   hand-extracted concept entries (appendable)
  research/_manifest/channels.tsv    the 50 channels (folder, name, channelId, category)
  research/_manifest/<channel>.videos.tsv   videoID -> title
  research/<channel>/*.txt           saved transcripts

Writes:
  site/index.html                    the library (concepts + channel directory)
  site/channels/<slug>.html          one page per channel
  site/concepts/<id>.html            one page per concept
  site/assets/style.css, app.js      (written once from templates in this script if absent)
  site/assets/thumbs/<video>.jpg     YouTube thumbnails for featured videos
"""
import json
import re
import sys
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESEARCH = ROOT / "research"
MANIFEST = RESEARCH / "_manifest"
SITE = ROOT / "site"
CONCEPT_DIR = ROOT / "data" / "concepts"
THUMBS = SITE / "assets" / "thumbs"

PALETTE = ["#7d2e20", "#3c5647", "#b98a2e", "#3d5166", "#5c3a5e", "#8a4b2a"]

THEMES = [
    ("smart", "Become sharper"),
    ("communication", "Communicate well"),
    ("attractiveness", "Be attractive"),
    ("confidence", "Be confident"),
    ("strength", "Be strong"),
    ("power", "Hold power in a room"),
    ("social-reading", "Read people"),
]

# (id, label, group)
TAXONOMY = [
    ("intelligence", "Intelligence & Thinking", "Thinking"),
    ("learning", "Learning & Memory", "Thinking"),
    ("focus", "Attention & Focus", "Thinking"),
    ("decisions", "Decisions & Judgment", "Thinking"),
    ("biases", "Cognitive Biases", "Thinking"),
    ("confidence", "Confidence & Self-Esteem", "Self"),
    ("discipline", "Discipline & Self-Control", "Self"),
    ("habits", "Habits & Growth", "Self"),
    ("motivation", "Motivation & Ambition", "Self"),
    ("identity", "Identity & Self-Understanding", "Self"),
    ("resilience", "Resilience & Mental Toughness", "Self"),
    ("strength", "Physical Strength & Performance", "Self"),
    ("emotions", "Emotional Intelligence", "Emotions"),
    ("regulation", "Emotional Regulation", "Emotions"),
    ("reading-people", "Reading People & Emotions", "Emotions"),
    ("mental-health", "Mental Health & Wellbeing", "Emotions"),
    ("self-awareness", "Self-Awareness & Mindfulness", "Emotions"),
    ("communication", "Communication Skills", "Social"),
    ("charisma", "Social Skills & Charisma", "Social"),
    ("body-language", "Body Language & Nonverbal", "Social"),
    ("relationships", "Relationships & Dating", "Social"),
    ("friendship", "Friendship & Connection", "Social"),
    ("boundaries", "Conflict & Boundaries", "Social"),
    ("persuasion", "Persuasion & Influence", "Influence"),
    ("leadership", "Leadership & Authority", "Influence"),
    ("power", "Power & Social Dynamics", "Influence"),
    ("presence", "Presence & Impact", "Influence"),
    ("attractiveness", "Attractiveness & Appearance", "Life"),
    ("human-nature", "Human Nature & Psychology", "Life"),
    ("therapy", "Therapy & Healing", "Life"),
    ("trauma", "Trauma & Recovery", "Life"),
    ("adhd", "ADHD & Neurodiversity", "Life"),
    ("narcissism", "Narcissism & Toxic Relationships", "Life"),
    ("parenting", "Parenting & Childhood", "Life"),
]

CATEGORY_LABEL = {cid: label for cid, label, _ in TAXONOMY}

SCOPES = {
    "intelligence": "Becoming smarter: reasoning, problem solving and independent thought.",
    "learning": "Learning faster, remembering more, studying well.",
    "focus": "Attention, distraction, deep work and mental overload.",
    "decisions": "Choosing well, judging risk and learning from mistakes.",
    "biases": "The shortcuts and distortions in how everyone thinks.",
    "confidence": "Self-belief, self-worth, insecurity and self-respect.",
    "discipline": "Willpower, temptation, impulse control and consistency.",
    "habits": "Building good habits, breaking bad ones, routines.",
    "motivation": "Drive, goals, ambition, procrastination and persistence.",
    "identity": "Who you are: personality, values and self-image.",
    "resilience": "Handling adversity, discomfort, failure and recovery.",
    "strength": "The body and the psychology of physical performance.",
    "emotions": "Understanding and working with emotions.",
    "regulation": "Managing reactions: anger, anxiety, stress, composure.",
    "reading-people": "Faces, bodies, cues and other people's states.",
    "mental-health": "Stress, anxiety, depression and psychological wellbeing.",
    "self-awareness": "Observing your own thoughts, patterns and attention.",
    "communication": "Saying things clearly, listening, and being understood.",
    "charisma": "Social ease, charm, connection and social skill.",
    "body-language": "Posture, gestures, eye contact and nonverbals.",
    "relationships": "Love, dating, intimacy and partnership.",
    "friendship": "Friends, belonging, loneliness and community.",
    "boundaries": "Disagreements, limits, difficult people and repair.",
    "persuasion": "Convincing, negotiating, rhetoric and influence.",
    "leadership": "Leading, authority, respect and responsibility.",
    "power": "Status, dominance, hierarchy and social positioning.",
    "presence": "Commanding a room, first impressions and impact.",
    "attractiveness": "Looks, style and the psychology of attraction.",
    "human-nature": "Why people behave the way they do.",
    "therapy": "Therapists, methods and the healing process.",
    "trauma": "Trauma, abuse, neglect and recovery.",
    "adhd": "ADHD, autism and neurodivergence.",
    "narcissism": "Narcissism, manipulation and toxic relationships.",
    "parenting": "Parents, children, family and childhood.",
}

# legacy theme -> category
THEME_TO_CATEGORY = {
    "smart": "intelligence",
    "communication": "communication",
    "attractiveness": "attractiveness",
    "confidence": "confidence",
    "strength": "resilience",
    "power": "power",
    "social-reading": "reading-people",
}

# title auto-classification, most specific categories first
CLASSIFY_ORDER = [
    "narcissism", "trauma", "adhd", "therapy", "mental-health", "reading-people",
    "boundaries", "power", "attractiveness", "relationships", "charisma",
    "communication", "body-language", "persuasion", "leadership", "presence",
    "confidence", "regulation", "emotions", "resilience", "focus", "habits",
    "discipline", "motivation", "identity", "self-awareness", "learning",
    "intelligence", "biases", "decisions", "friendship", "parenting", "strength",
    "human-nature",
]
CLASSIFY_RULES = {
    "narcissism": ["narciss", "gaslight", "psychopath", "sociopath", "emotional abuse", "toxic"],
    "trauma": ["trauma", "ptsd", "childhood", "inner child", "neglect", "survivor"],
    "adhd": ["adhd", "autism", "neurodiv", "neurodiver", "attention deficit"],
    "therapy": ["therapy", "therapist", "counsel", "cbt", "dbt", "healing", "treatment"],
    "mental-health": ["depression", "bipolar", "borderline", "ocd", "schizophren", "mental health", "disorder", "psychiatr", "medication", "antidepressant", "burnout", "addiction", "recovery"],
    "reading-people": ["body language", "read people", "lying", "lie ", "detect", "facial", "microexpression", "manipulat", "dark psychology", "empath"],
    "boundaries": ["boundar", "conflict", "difficult people", "assert", "disrespect", "disagree", "abuse"],
    "power": ["power", "dominance", "status", "hierarchy", "politics", "control", "respect"],
    "attractiveness": ["attract", "looks", "ugly", "beautiful", "glow up", "appearance", "style", "how to look", "sex appeal"],
    "relationships": ["dating", "date", "girlfriend", "boyfriend", " love", "romance", "marriage", "breakup", "heartbreak", "flirt", "kiss", "intimacy", " sex", "partner", "relationship"],
    "charisma": ["charisma", "likeab", "charm", "social skill", "social", "make friends", "networking"],
    "communication": ["communicat", "conversation", "listen", "small talk", "talk to", "speak", "public speaking", "assertive", "say what"],
    "body-language": ["body language", "posture", "eye contact", "gesture", "tone of voice"],
    "persuasion": ["persuas", "influence", "negotiat", "debate", "rhetoric", "convince", "advertis"],
    "leadership": ["leader", "authority", "boss", "manage", "workplace", "career", " job"],
    "presence": ["presence", "command", "first impression", "impact"],
    "confidence": ["confiden", "self-esteem", "self esteem", "insecure", "shy", "self-worth", "self worth", "believe in yourself"],
    "regulation": ["anxiety", "panic", "anger", "stress", "calm", "overwhelm", "cope", "regulat", "reactiv"],
    "emotions": ["emotion", "feelings", "emotional"],
    "resilience": ["resilien", "overcome", "hardship", "grit", "strength", "heal", "recover", "survive", "tough", "grief"],
    "focus": ["focus", "distract", "procrastinat", "attention", "deep work", "concentrat", "productiv"],
    "habits": ["habit", "routine", "morning", "system"],
    "discipline": ["discipline", "willpower", "self-control", "temptation", "impulse"],
    "motivation": ["motivat", "goal", "ambition", "succeed", "success", "hustle"],
    "identity": ["identity", "who am i", "who are you", "values", "purpose", "meaning of life", "find yourself"],
    "self-awareness": ["mindful", "meditation", "self-aware", "journal", "reflect", "inner"],
    "learning": ["learn", "study", "memory", "remember", "exam", "school", "college", "university", "student", "lecture", "how to read"],
    "intelligence": ["intelligence", " iq", "iq ", "smart", "genius", "critical thinking", "reasoning"],
    "biases": ["bias", "heuristic", "fallacy", "illusion", "paradox", "cognitive"],
    "decisions": ["decision", "choose", "choice", "judgment", " risk", "mistake"],
    "friendship": ["friend", "lonely", "loneliness", "belong", "connection", "community"],
    "parenting": ["parent", "child", "kid", "family", "mother", "father", "raising"],
    "strength": ["muscle", "gym", "workout", "body fat", "physical", "training", "athlete", "fitness"],
    "human-nature": ["psychology of", "human nature", "evolution", "why do", "why we", "philosophy", "archetype", "jung", "freud"],
}


def classify_title(title):
    """Provisional, title-only categories. Never presented as verified."""
    text = " " + title.lower() + " "
    hits = []
    for cid in CLASSIFY_ORDER:
        if any(rule in text for rule in CLASSIFY_RULES.get(cid, [])):
            hits.append(cid)
        if len(hits) == 3:
            break
    return hits


def concept_categories(c):
    cats = c.get("categories")
    if cats:
        return [x for x in cats if x in CATEGORY_LABEL]
    theme = c.get("theme")
    mapped = THEME_TO_CATEGORY.get(theme)
    return [mapped] if mapped else []

# ----------------------------------------------------------------- helpers

def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "channel"


COVERS = SITE / "assets" / "covers"


def cover_for(slug, prefix=""):
    for ext in (".jpg", ".jpeg", ".png"):
        if (COVERS / f"{slug}{ext}").exists():
            return f"{prefix}assets/covers/{slug}{ext}"
    return None


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def monogram(name: str) -> str:
    words = [w for w in re.split(r"\s+", name) if w]
    letters = "".join(w[0] for w in words[:2]).upper()
    return letters or "?"


def color_for(name: str) -> str:
    return PALETTE[sum(ord(c) for c in name) % len(PALETTE)]


def badge(name: str) -> str:
    return (
        f'<span class="badge" style="--badge:{color_for(name)}">'
        f'{escape(monogram(name))}</span>'
    )

# ----------------------------------------------------------------- diagrams

INK = "#201c17"
PAPER = "#fbf7ee"
MUTED = "#8a8172"


def _arrow(x1, y1, x2, y2):
    """Straight line with a hand-drawn style arrowhead."""
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    tip = (x2, y2)
    back = 9
    p1 = (x2 - back * math.cos(ang - 0.42), y2 - back * math.sin(ang - 0.42))
    p2 = (x2 - back * math.cos(ang + 0.42), y2 - back * math.sin(ang + 0.42))
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2 - 7 * math.cos(ang):.1f}" '
        f'y2="{y2 - 7 * math.sin(ang):.1f}" stroke="{INK}" stroke-width="1.3"/>'
        f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{INK}"/>'
    )


def svg_flow(labels):
    n = max(2, min(4, len(labels)))
    labels = labels[:n]
    w, h = 480, 200
    pad, gap, bh = 26, 34, 66
    bw = (w - 2 * pad - (n - 1) * gap) / n
    y = h / 2 - bh / 2
    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img">']
    for i, label in enumerate(labels):
        x = pad + i * (bw + gap)
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh}" rx="3" '
            f'fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/>'
        )
        parts.append(
            f'<text x="{x + bw / 2:.1f}" y="{y + bh / 2 + 4:.1f}" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(label)}</text>'
        )
        if i < n - 1:
            ax1 = x + bw + 4
            ax2 = x + bw + gap - 4
            parts.append(_arrow(ax1, h / 2, ax2, h / 2))
    parts.append("</svg>")
    return "".join(parts)


def svg_cycle(labels):
    import math
    labels = labels[:5] or ["one", "two", "three"]
    n = len(labels)
    w, h = 480, 300
    cx, cy, r = w / 2, h / 2, 92
    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img">',
             f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{MUTED}" '
             f'stroke-width="1.1" stroke-dasharray="3 5"/>']
    pts = []
    for i in range(n):
        ang = -math.pi / 2 + i * 2 * math.pi / n
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    for i, (x, y) in enumerate(pts):
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{INK}"/>')
        anchor = "middle" if abs(x - cx) < 30 else ("start" if x > cx else "end")
        lx = x + (16 if x > cx else (-16 if x < cx else 0))
        ly = y - 14 if y < cy else (y + 24 if y > cy else 5)
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
            f'font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(labels[i])}</text>'
        )
        # arrowhead toward the next node
        nxt = pts[(i + 1) % n]
        ang = math.atan2(nxt[1] - y, nxt[0] - x)
        mid_ang = ang
        mx = x + (r * 0.5) * math.cos(mid_ang)  # not exact on circle; use chord midpoint
        mx, my = (x + nxt[0]) / 2, (y + nxt[1]) / 2
        # place a small arrow on the chord midpoint pointing to next
        a2 = math.atan2(nxt[1] - my, nxt[0] - mx)
        L = 8
        p1 = (mx - L * math.cos(a2 - 0.5), my - L * math.sin(a2 - 0.5))
        p2 = (mx - L * math.cos(a2 + 0.5), my - L * math.sin(a2 + 0.5))
        parts.append(
            f'<polygon points="{mx + L * math.cos(a2):.1f},{my + L * math.sin(a2):.1f} '
            f'{p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{INK}"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


def svg_layers(labels):
    labels = labels[:5] or ["top", "middle", "bottom"]
    n = len(labels)
    w, h = 480, 260
    pad, bh = 60, 44
    bw = w - 2 * pad
    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img">']
    top = (h - n * bh) / 2 + 6
    for i, label in enumerate(labels):
        y = top + i * bh
        shade = PAPER if i % 2 == 0 else "#f1e9d8"
        parts.append(
            f'<rect x="{pad}" y="{y:.1f}" width="{bw}" height="{bh - 6}" rx="2" '
            f'fill="{shade}" stroke="{INK}" stroke-width="1.2"/>'
        )
        parts.append(
            f'<text x="{w / 2}" y="{y + (bh - 6) / 2 + 5:.1f}" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(label)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def svg_pyramid(labels):
    labels = labels[:4] or ["top", "base"]
    n = len(labels)
    w, h = 480, 260
    apex_y, base_y = 24, h - 24
    cx = w / 2
    half = (w - 120) / 2
    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img">']
    band_h = (base_y - apex_y) / n
    for i in range(n):
        y1 = apex_y + i * band_h
        y2 = y1 + band_h
        frac1 = (y1 - apex_y) / (base_y - apex_y)
        frac2 = (y2 - apex_y) / (base_y - apex_y)
        x1 = cx - half * frac1
        x2 = cx - half * frac2
        pts = f"{cx:.1f},{y1:.1f} {cx + half * frac1:.1f},{y1:.1f} {cx + half * frac2:.1f},{y2:.1f} {cx - half * frac2:.1f},{y2:.1f}"
        shade = PAPER if i % 2 == 0 else "#f1e9d8"
        parts.append(f'<polygon points="{pts}" fill="{shade}" stroke="{INK}" stroke-width="1.2"/>')
        mid_y = (y1 + y2) / 2
        fracm = (mid_y - apex_y) / (base_y - apex_y)
        parts.append(
            f'<text x="{cx}" y="{mid_y + 5:.1f}" text-anchor="middle" '
            f'font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(labels[i])}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def svg_spectrum(labels):
    left = labels[0] if labels else "low"
    right = labels[1] if len(labels) > 1 else "high"
    marker = labels[2] if len(labels) > 2 else None
    w, h = 480, 170
    x1, x2, y = 50, w - 50, 96
    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img">',
             f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{INK}" stroke-width="1.4"/>',
             f'<line x1="{x1}" y1="{y - 8}" x2="{x1}" y2="{y + 8}" stroke="{INK}" stroke-width="1.4"/>',
             f'<line x1="{x2}" y1="{y - 8}" x2="{x2}" y2="{y + 8}" stroke="{INK}" stroke-width="1.4"/>',
             f'<text x="{x1}" y="{y + 32}" text-anchor="middle" font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(left)}</text>',
             f'<text x="{x2}" y="{y + 32}" text-anchor="middle" font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(right)}</text>']
    # tick marks
    for i in range(1, 10):
        tx = x1 + (x2 - x1) * i / 10
        parts.append(f'<line x1="{tx:.1f}" y1="{y - 3}" x2="{tx:.1f}" y2="{y + 3}" stroke="{MUTED}" stroke-width="1"/>')
    if marker:
        mx = (x1 + x2) / 2
        parts.append(f'<polygon points="{mx},{y - 26} {mx - 8},{y - 12} {mx + 8},{y - 12}" fill="{INK}"/>')
        parts.append(f'<text x="{mx}" y="{y - 36}" text-anchor="middle" font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(marker)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_triangle(labels):
    labels = labels[:3] + ["", "", ""][: max(0, 3 - len(labels))]
    w, h = 480, 300
    pts = [(w / 2, 44), (62, h - 48), (w - 62, h - 48)]
    parts = [f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img">']
    for i in range(3):
        a, b = pts[i], pts[(i + 1) % 3]
        parts.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{INK}" stroke-width="1.2"/>')
    for (x, y), label in zip(pts, labels):
        if not label:
            continue
        bw, bh = 150, 40
        parts.append(f'<rect x="{x - bw / 2}" y="{y - bh / 2}" width="{bw}" height="{bh}" rx="3" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/>')
        parts.append(f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-family="Georgia, serif" font-size="13" fill="{INK}">{escape(label)}</text>')
    parts.append("</svg>")
    return "".join(parts)


DIAGRAMS = {
    "flow": svg_flow,
    "cycle": svg_cycle,
    "layers": svg_layers,
    "pyramid": svg_pyramid,
    "spectrum": svg_spectrum,
    "triangle": svg_triangle,
}


def render_diagram(spec):
    if not spec:
        return ""
    kind = spec.get("kind", "flow")
    labels = [str(x) for x in spec.get("labels", [])]
    fn = DIAGRAMS.get(kind, svg_flow)
    svg = fn(labels)
    caption = spec.get("caption")
    cap = f'<figcaption>{escape(caption)}</figcaption>' if caption else ""
    return f'<figure class="diagram">{svg}{cap}</figure>'

# ----------------------------------------------------------------- data


def load_channels():
    rows = []
    path = MANIFEST / "channels.tsv"
    if not path.exists():
        return rows
    lines = path.read_text().splitlines()[1:]
    for line in lines:
        cols = line.split("\t")
        if len(cols) >= 4:
            rows.append({"folder": cols[0], "name": cols[1], "cid": cols[2], "category": cols[3]})
    return rows


def load_videos(folder):
    path = MANIFEST / f"{folder}.videos.tsv"
    videos = []
    if path.exists():
        for line in path.read_text(errors="replace").splitlines():
            if "\t" in line:
                vid, title = line.split("\t", 1)
                videos.append({"id": vid.strip(), "title": title.strip()})
    return videos


def load_concepts():
    concepts = []
    if not CONCEPT_DIR.exists():
        return concepts
    for path in sorted(CONCEPT_DIR.glob("*.json")):
        try:
            items = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            print(f"!! skipping {path.name}: {exc}", file=sys.stderr)
            continue
        for item in items:
            item.setdefault("channel", path.stem)
            concepts.append(item)
    # stable ids: <videoId>-<index within that video>
    seen = {}
    for c in concepts:
        key = c.get("videoId", "novideo")
        seen[key] = seen.get(key, 0) + 1
        c["id"] = f"{key}-{seen[key]}"
    return concepts


def saved_transcripts(folder, videos):
    """Saved .txt files in the channel folder, mapped to video ids where possible."""
    folder_path = RESEARCH / folder
    if not folder_path.exists():
        return []
    by_id = {v["id"]: v for v in videos}
    by_title = {norm(v["title"]): v for v in videos}
    rows = []
    for f in sorted(folder_path.glob("*.txt")):
        stem = f.stem
        video = by_id.get(stem) or by_title.get(norm(stem))
        rows.append({
            "file": f.name,
            "id": video["id"] if video else "",
            "title": video["title"] if video else stem,
        })
    return rows


def transcript_lookup(ch):
    by_id, by_title = {}, {}
    for t in (ch.get("transcripts") or []):
        if t["id"]:
            by_id[t["id"]] = t["file"]
        by_title[norm(t["title"])] = t["file"]
    return by_id, by_title


def transcript_excerpt(ch, video_id, video_title, limit=900):
    """Verbatim excerpt from the saved transcript, cut at a sentence boundary."""
    if not ch:
        return ""
    by_id, by_title = transcript_lookup(ch)
    name = by_id.get(video_id) or by_title.get(norm(video_title or ""))
    if not name:
        return ""
    path = RESEARCH / ch["folder"] / name
    if not path.exists():
        return ""
    text = " ".join(path.read_text(errors="replace").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    if end > 200:
        cut = cut[: end + 1]
    return cut + " […]"


def concept_sections(c, ch):
    """Multi-paragraph chapter body: hand-written verbatim sections or a fallback."""
    parts = []
    sections = c.get("sections") or []
    if sections:
        for s in sections:
            paras = "".join(f'<p class="verbatim">{escape(p)}</p>' for p in s.get("paras", []))
            parts.append(
                f'<section class="chapter-section"><h2>{escape(s.get("heading", ""))}</h2>{paras}</section>'
            )
        return "".join(parts)
    paras = [p for p in [c.get("quote", "")] + c.get("more", []) if p]
    if paras:
        body = "".join(f'<p class="verbatim">{escape(p)}</p>' for p in paras)
        parts.append(f'<section class="chapter-section"><h2>In the channel&rsquo;s words</h2>{body}</section>')
    excerpt = transcript_excerpt(ch, c.get("videoId", ""), c.get("videoTitle", ""))
    if excerpt:
        parts.append(
            '<section class="chapter-section"><h2>From the transcript</h2>'
            '<p class="excerpt-note">An excerpt, in the channel&rsquo;s words:</p>'
            f'<p class="excerpt">{escape(excerpt)}</p></section>'
        )
    return "".join(parts)


# ----------------------------------------------------------------- thumbnails

def fetch_thumb(video_id):
    if not video_id:
        return None
    dest = THUMBS / f"{video_id}.jpg"
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
        if len(data) > 1000:
            dest.write_bytes(data)
            return dest
    except Exception as exc:  # noqa: BLE001 - best effort
        print(f"   (thumbnail failed for {video_id}: {exc})", file=sys.stderr)
    return None


def thumb_tag(video_id, alt, cls="thumb"):
    rel = f"assets/thumbs/{video_id}.jpg"
    if video_id and (THUMBS / f"{video_id}.jpg").exists():
        return f'<img class="{cls}" src="{rel}" alt="{escape(alt)}" loading="lazy">'
    return f'<div class="{cls} thumb-fallback" aria-hidden="true"><span>{escape(monogram(alt))}</span></div>'

# ----------------------------------------------------------------- pages

STYLE_LINK = '<link rel="stylesheet" href="{prefix}assets/style.css">'

SITE_URL = "https://williamsisaacmann.github.io/psychology-library/"
SITE_NAME = "Psycology Lectures"

# GoatCounter site code (account: asd1281yss.goatcounter.com, owner itamioa743@gmail.com).
GOATCOUNTER_CODE = "asd1281yss"


def analytics_tag():
    if not GOATCOUNTER_CODE:
        return ""
    return (
        f'<script data-goatcounter="https://{GOATCOUNTER_CODE}.goatcounter.com/count" '
        'async src="//gc.zgo.at/count.js"></script>'
    )


def page(title, body, prefix="", description="A local library of psychology concepts. The channels that teach them speak in their own words.",
         url_path="", og_image="assets/covers/library.jpg"):
    title = title.replace("The Concept Library", SITE_NAME)
    og_url = SITE_URL + url_path
    og_img = SITE_URL + og_image.lstrip("/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{escape(og_url)}">
<meta property="og:image" content="{escape(og_img)}">
<meta property="og:site_name" content="{escape(SITE_NAME)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<header class="masthead">
  <div class="masthead-inner">
    <a class="wordmark" href="{prefix}index.html">{SITE_NAME}</a>
    <nav>
      <a href="{prefix}index.html">Home</a>
      <a href="{prefix}guides/index.html">Guides</a>
      <a href="{prefix}library.html">Library</a>
      <a href="{prefix}topics.html">Topics</a>
      <a href="{prefix}grammar.html">Grammar</a>
      <a href="{prefix}search.html">Search</a>
      <a href="{prefix}about.html">About</a>
    </nav>
  </div>
</header>
<main>
{body}
</main>
<footer class="colophon">
  <p>Transcripts were collected with the IDE's <code>youtube</code> tool.
  Quotes are verbatim from the channels' captions. I cleaned punctuation, nothing else. Auto-captions may contain errors.
  Every sentence in a concept entry names its channel. If a claim has no channel, it is mine, and I say so.</p>
  <p><strong>This is education, not therapy.</strong> Nothing here replaces a licensed professional.
  If you own this content and want it corrected or removed, open an issue at
  <a href="https://github.com/WilliamsIsaacMann/psychology-library/issues">github.com/WilliamsIsaacMann/psychology-library</a> and it will be handled promptly.</p>
</footer>
<script src="{prefix}assets/app.js"></script>
{analytics_tag()}
</body>
</html>
"""


def cat_chip(cid):
    label = CATEGORY_LABEL.get(cid)
    if not label:
        return ""
    return f'<span class="theme-chip">{escape(label)}</span>'


def concept_card(c, prefix):
    cats = concept_categories(c)
    chips = "".join(cat_chip(x) for x in cats[:1])
    return f"""<article class="concept-card" data-channel="{escape(c['channel'])}" data-cats="{escape(' '.join(cats))}"
  data-hay="{escape(' '.join([c.get('title',''), c.get('quote',''), c['channel'], ' '.join(c.get('tags', [])), ' '.join(CATEGORY_LABEL.get(x, '') for x in cats)]).lower())}">
  <a class="card-link" href="{prefix}concepts/{escape(c['id'])}.html">
    {thumb_tag(c.get('videoId',''), c.get('videoTitle') or c['channel'])}
    <div class="card-body">
      <h3>{escape(c.get('title','Untitled concept'))}</h3>
      <blockquote>&ldquo;{escape(shorten(c.get('quote',''), 150))}&rdquo;</blockquote>
      <div class="card-meta">{badge(c['channel'])}<span>{escape(c['channel'])}</span>{chips}</div>
    </div>
  </a>
</article>"""


def shorten(text, n):
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def build_index(channels, concepts, stats):
    cards = "\n".join(concept_card(c, "") for c in concepts)
    opts = "\n".join(
        f'<option value="{escape(ch["folder"])}">{escape(ch["folder"])}</option>'
        for ch in channels
    )
    theme_opts = "\n".join(
        f'<option value="{cid}">{escape(label)}</option>'
        for cid, label, _ in TAXONOMY
    )
    tiles = []
    for ch in channels:
        slug = slugify(ch["folder"])
        n_concepts = sum(1 for c in concepts if c["channel"] == ch["folder"])
        tile_stats = f'{ch["saved"]} transcripts'
        if n_concepts:
            tile_stats += f' &middot; {n_concepts} concept' + ("s" if n_concepts != 1 else "")
        tiles.append(f"""<a class="channel-tile" href="channels/{slug}.html">
  {badge(ch['folder'])}
  <span class="tile-name">{escape(ch['folder'])}</span>
  <span class="tile-cat">{escape(ch['category'])}</span>
  <span class="tile-stats">{tile_stats}</span>
</a>""")
    body = f"""
<section class="hero">
  <p class="eyebrow">Psychology, in the channels' own words</p>
  <h1>The Library</h1>
  <p class="lede">I collected notes from <strong>{stats['channels']} psychology channels</strong>. There are {stats['concepts']} concepts so far.
  Each one is quoted from <strong>{stats['saved']} saved transcripts</strong>, and the channel is named next to it.</p>
</section>

<div class="entry-cards">
  <a class="entry-card" href="topics.html">
    <span class="entry-kicker">Start here</span>
    <h2>Read by topic</h2>
    <p>There are 34 subjects, from confidence to trauma. Open one, and it reads like a chapter with a table of contents.</p>
  </a>
  <a class="entry-card" href="catalog.html">
    <span class="entry-kicker">Everything</span>
    <h2>Browse every video</h2>
    <p>Here are all {stats['saved']} saved transcripts, grouped by subject. If I have not read a video yet, the page says so.</p>
  </a>
  <a class="entry-card" href="index.html">
    <span class="entry-kicker">Long reads</span>
    <h2>Practical guides</h2>
    <p>These pages are longer: getting a girl, making friends, manners, and how to study. I built each one from the library.</p>
  </a>
</div>

<section id="library" class="library">
  <div class="toolbar">
    <label class="search">
      <span class="sr">Search concepts</span>
      <input id="q" type="search" placeholder="Search concepts, channels, tags&hellip;" autocomplete="off">
    </label>
    <label class="chan-filter">
      <span class="sr">Filter by channel</span>
      <select id="chan"><option value="">All channels</option>{opts}</select>
    </label>
    <label class="chan-filter">
      <span class="sr">Filter by category</span>
      <select id="cat"><option value="">All categories</option>{theme_opts}</select>
    </label>
    <span id="count" class="count">{len(concepts)} concepts</span>
  </div>
  <div class="concept-grid" id="concept-grid">
{cards}
  </div>
  <p id="empty" class="empty" hidden>Nothing matches &mdash; try another word.</p>
</section>

<section id="channels" class="directory">
  <h2>Channel directory</h2>
  <p class="section-note">These are the 50 channels. Each one has a folder in <code>research/</code>. Click a tile, and you see its transcripts and concepts.</p>
  <div class="channel-grid">
{chr(10).join(tiles)}
  </div>
</section>
"""
    return page("The Concept Library", body)


def build_catalog(channels, concepts):
    entries = {cid: {"videos": [], "concepts": []} for cid, _, _ in TAXONOMY}
    for ch in channels:
        for t in ch["transcripts"]:
            for cid in classify_title(t["title"]):
                entries[cid]["videos"].append({"channel": ch["folder"], "title": t["title"], "id": t["id"]})
    for c in concepts:
        for cid in concept_categories(c):
            entries[cid]["concepts"].append(c)
    sections = []
    used = 0
    for cid, label, group in TAXONOMY:
        data = entries[cid]
        if not data["videos"] and not data["concepts"]:
            continue
        used += 1
        concept_items = "".join(
            f'<li><a href="concepts/{c["id"]}.html">{escape(c.get("title",""))}</a> '
            f'<span class="muted">{escape(c["channel"])}</span> '
            f'<span class="curated-badge">read</span></li>'
            for c in data["concepts"]
        )
        video_items = "".join(
            (
                f'<li><a href="https://www.youtube.com/watch?v={t["id"]}" target="_blank" rel="noopener">{escape(t["title"])}</a> '
                f'<span class="muted">{escape(t["channel"])}</span> <span class="auto-badge">not read yet</span></li>'
            ) if t["id"] else f'<li>{escape(t["title"])} <span class="muted">{escape(t["channel"])}</span></li>'
            for t in data["videos"]
        )
        sections.append(f"""<section class="catalog-cat" id="cat-{cid}">
  <h2><a href="categories/{cid}.html">{escape(label)}</a> <span class="cat-count">{len(data["concepts"])} curated &middot; {len(data["videos"])} auto</span></h2>
  {f'<ul class="cat-list">{concept_items}</ul>' if concept_items else ''}
  {f'<ul class="cat-list auto">{video_items}</ul>' if video_items else ''}
</section>""")
    body = f"""
<section class="hero">
  <p class="eyebrow">Everything saved so far</p>
  <h1>Videos</h1>
  <p class="lede">All saved transcripts are filed under {used} subjects. <strong>Read</strong> means I opened the video and quoted it.
  <strong>Not read yet</strong> means I only saw the title. Treat a title as a shelf label, not a summary.
  Click a subject name, and it opens as a chapter.</p>
</section>
{chr(10).join(sections)}
"""
    return page("Catalog - The Concept Library", body)


def build_topics(channels, concepts):
    cards = []
    for cid, label, group in TAXONOMY:
        n_con = sum(1 for c in concepts if cid in concept_categories(c))
        n_vid = sum(1 for ch in channels for t in ch["transcripts"] if cid in classify_title(t["title"]))
        cards.append(
            f"""<a class="topic-card" href="categories/{cid}.html">
  <span class="topic-group">{escape(group)}</span>
  <h2>{escape(label)}</h2>
  <p>{escape(SCOPES.get(cid, ""))}</p>
  <span class="topic-counts">{n_con} read {'chapter' if n_con == 1 else 'chapters'} &middot; {n_vid} videos</span>
</a>"""
        )
    body = f"""
<section class="hero">
  <p class="eyebrow">The whole library, by subject</p>
  <h1>Topics</h1>
  <p class="lede">Here is every subject the library covers, from confidence to trauma. Open one, and you read it as a chapter.
  The concepts I have read and quoted come first. The videos that belong to the subject follow.</p>
</section>
<div class="topic-grid">
{chr(10).join(cards)}
</div>
"""
    return page("Topics - The Concept Library", body)


def build_category_page(cid, label, group, channels, concepts):
    scope = SCOPES.get(cid, "")
    mine = [c for c in concepts if cid in concept_categories(c)]
    by_folder = {ch["folder"]: ch for ch in channels}
    entries = []
    for c in mine:
        ch = by_folder.get(c["channel"]) or {"folder": c["channel"]}
        source = ""
        if c.get("videoId"):
            source = (
                f'<p class="source">From <a href="https://www.youtube.com/watch?v={escape(c["videoId"])}" '
                f'target="_blank" rel="noopener">{escape(c.get("videoTitle") or "the source video")}</a>'
                f' on <a href="../channels/{slugify(ch["folder"])}.html">{escape(c["channel"])}</a>.</p>'
            )
        entries.append(
            f'<article class="book-entry" id="{c["id"]}">'
            f'<p class="book-kicker">{badge(c["channel"])} {escape(c["channel"])}</p>'
            f'<h2>{escape(c.get("title", ""))}</h2>'
            f'{concept_sections(c, ch)}'
            f'{render_diagram(c.get("diagram"))}'
            f'{source}</article>'
        )
    vids = []
    for ch in channels:
        for t in ch["transcripts"]:
            if cid in classify_title(t["title"]):
                vids.append({"channel": ch["folder"], **t})
    seen = set()
    vid_items = []
    for t in vids:
        key = t["id"] or norm(t["title"])
        if key in seen:
            continue
        seen.add(key)
        link = (
            f'<a href="https://www.youtube.com/watch?v={t["id"]}" target="_blank" rel="noopener">{escape(t["title"])}</a>'
            if t["id"] else escape(t["title"])
        )
        vid_items.append(f'<li>{link} <span class="muted">{escape(t["channel"])}</span></li>')
    toc = "".join(
        f'<li><a href="#{c["id"]}">{escape(c.get("title", ""))}</a></li>' for c in mine
    )
    body = f"""
<section class="hero">
  <p class="eyebrow"><a href="../catalog.html">Catalog</a> &middot; {escape(group)}</p>
  <h1>{escape(label)}</h1>
  <p class="lede">{escape(scope)}</p>
  <p class="lede">I have written {len(mine)} chapter{'s' if len(mine) != 1 else ''} here. {len(vid_items)} videos are filed by title.
  Every quoted sentence is the channel's own wording from its captions.</p>
</section>
{f'<nav class="toc"><h2>Contents</h2><ol>{toc}</ol></nav>' if mine else ''}
{chr(10).join(entries) if entries else '<p class="section-note">No curated chapter in this category yet.</p>'}
<details class="appendix"><summary>Videos filed here by title only ({len(vid_items)}) &mdash; not read yet</summary>
<ul class="cat-list auto">{''.join(vid_items)}</ul>
<p class="excerpt-note">I sorted these by title. I have not checked them against the transcript.</p>
</details>
"""
    return page(f"{label} - The Concept Library", body, prefix="../")


# ----------------------------------------------------------------- guides

GUIDE_DIR = ROOT / "data" / "guides"


def load_guides():
    guides = []
    if GUIDE_DIR.exists():
        for path in sorted(GUIDE_DIR.glob("*.json")):
            try:
                guides.append(json.loads(path.read_text()))
            except json.JSONDecodeError as exc:
                print(f"!! skipping guide {path.name}: {exc}", file=sys.stderr)
    return guides


def guide_quote(q):
    channel = q.get("channel", "")
    return (
        f'<blockquote class="guide-quote">&ldquo;{escape(q.get("text", ""))}&rdquo;'
        f'<footer>{badge(channel)} <span>{escape(channel)}</span></footer></blockquote>'
    )


def build_guide_page(g, guides):
    sections, toc_items = [], []
    for i, s in enumerate(g.get("sections", []), 1):
        heading = s.get("heading", "")
        toc_items.append(f'<li><a href="#s{i}">{escape(heading)}</a></li>')
        parts = [f'<section class="guide-section" id="s{i}"><h2><span class="step-num">{i}</span>{escape(heading)}</h2>']
        for p in s.get("teach", []) + s.get("paras", []):
            parts.append(f"<p>{escape(p)}</p>")
        img = s.get("image")
        if img and img.get("videoId"):
            fetch_thumb(img["videoId"])
            cap = f'<figcaption>{escape(img.get("caption", ""))}</figcaption>' if img.get("caption") else ""
            parts.append(
                f'<figure class="guide-image"><img src="../assets/thumbs/{escape(img["videoId"])}.jpg" '
                f'alt="{escape(img.get("caption", img["videoId"]))}" loading="lazy">{cap}</figure>'
            )
        for q in s.get("quotes", []):
            parts.append(guide_quote(q))
        cover = s.get("cover")
        if cover:
            parts.append(
                f'<figure class="guide-image"><img src="../{escape(cover)}" alt="" loading="lazy"></figure>'
            )
        if s.get("examples"):
            items = "".join(f"<li>{escape(x)}</li>" for x in s["examples"])
            parts.append(f'<div class="tips"><h3>Tips &amp; examples</h3><ul>{items}</ul></div>')
        if s.get("why"):
            parts.append("<h3>Why it works</h3>" + "".join(f"<p>{escape(p)}</p>" for p in s["why"]))
        if s.get("background"):
            parts.append("<h3>Background &amp; theory</h3>" + "".join(f"<p>{escape(p)}</p>" for p in s["background"]))
        if s.get("table"):
            tb = s["table"]
            head = "".join(f"<th>{escape(h)}</th>" for h in tb.get("head", []))
            rows = "".join(
                "<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>"
                for row in tb.get("rows", [])
            )
            parts.append(f'<table class="guide-table"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>')
        if s.get("list"):
            parts.append("<ul>" + "".join(f"<li>{escape(x)}</li>" for x in s["list"]) + "</ul>")
        if s.get("diagram"):
            parts.append(render_diagram(s["diagram"]))
        vids = s.get("videos") or []
        if vids:
            embeds = "".join(
                f'<div class="video-embed"><iframe src="https://www.youtube-nocookie.com/embed/{escape(v["videoId"])}" '
                f'title="{escape(v.get("title") or v.get("channel") or "source video")}" loading="lazy" '
                f'allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>'
                f'<p class="video-credit">{badge(v.get("channel", ""))} <span>{escape(v.get("channel", ""))}</span></p></div>'
                for v in vids
            )
            parts.append(
                f'<details class="source-videos"><summary>Watch the sources ({len(vids)})</summary>'
                f'<div class="video-grid">{embeds}</div></details>'
            )
        parts.append("</section>")
        sections.append("".join(parts))
    others = "".join(
        f'<li><a href="{escape(o["slug"])}.html">{escape(o["title"])}</a></li>'
        for o in guides if o.get("slug") != g.get("slug")
    )
    cover = cover_for(g.get("slug", ""), "../")
    cover_img = f'<img class="guide-hero-cover" src="{cover}" alt="">' if cover else ""
    body = f"""
<section class="hero">
  <p class="eyebrow"><a href="index.html">Guides</a> &middot; {escape(g.get("kicker", ""))}</p>
  <h1>{escape(g.get("title", ""))}</h1>
  <p class="lede">{escape(g.get("subtitle", ""))}</p>
  <p class="lede">{escape(g.get("intro", ""))}</p>
  {cover_img}
</section>
<nav class="toc"><h2>Contents</h2><ol>{''.join(toc_items)}</ol></nav>
{''.join(sections)}
<nav class="toc"><h2>More guides</h2><ul>{others}</ul></nav>
"""
    return page(
        f'{g.get("title", "Guide")} - The Concept Library',
        body,
        prefix="../",
        description=(g.get("subtitle") or g.get("intro") or "")[:300],
        url_path=f'guides/{g.get("slug", "")}.html',
        og_image=(cover.replace("../", "") if cover else "assets/covers/library.jpg"),
    )


def build_guides_index(guides, at_root=False):
    prefix = "" if at_root else "../"
    href = (lambda g: f'guides/{g["slug"]}.html') if at_root else (lambda g: f'{g["slug"]}.html')
    cards = ""
    for g in guides:
        cover = cover_for(g["slug"], prefix)
        img = f'<img class="cover" src="{cover}" alt="" loading="lazy">' if cover else ""
        cards += f"""<a class="guide-card" href="{href(g)}">
  {img}
  <h2>{escape(g.get("title", ""))}</h2>
  <p>{escape(g.get("subtitle", ""))}</p>
  <span class="theme-chip">{len(g.get("sections", []))} chapters</span>
</a>"""
    sections = ""
    if at_root:
        tiles = ""
        for slug, label, url in (
            ("library", "Library", "library.html"),
            ("topics", "Topics", "topics.html"),
            ("videos", "Videos", "catalog.html"),
            ("guides", "Guides", "index.html"),
            ("grammar", "Grammar", "grammar.html"),
        ):
            cover = cover_for(slug, "")
            img = f'<img src="{cover}" alt="" loading="lazy">' if cover else ""
            tiles += f'<a class="section-tile" href="{url}">{img}<span>{escape(label)}</span></a>'
        sections = f'<div class="section-tiles">{tiles}</div>'
    body = f"""
<section class="hero">
  <p class="eyebrow">Long-form guides</p>
  <h1>Guides</h1>
  <p class="lede">These pages are longer. I assembled them from the library. Quotes are the channels&rsquo; verbatim wording.
  The connecting text is mine, and I never put it in a channel&rsquo;s mouth.</p>
  {sections}
</section>
<div class="guide-grid">{cards}</div>
"""
    return page(
        "Guides - The Concept Library",
        body,
        prefix=prefix,
        url_path="" if at_root else "guides/index.html",
        og_image="assets/covers/guides.jpg",
    )


# ----------------------------------------------------------------- grammar book

_STOP_VERBS = (
    "take", "stop", "keep", "try", "do", "don't", "remember", "imagine", "look", "go",
    "let", "notice", "think", "ask", "put", "make", "write", "read", "start", "use",
    "avoid", "never", "always", "consider", "pay", "focus", "listen", "say", "tell",
)


def _pattern_defs():
    lower = lambda s: s.lower()  # noqa: E731
    return [
        ("question", "The direct question", "Auxiliary + subject + verb + ... ?",
         lambda s: s.endswith("?")),
        ("imperative", "The instruction", "Verb + the rest.",
         lambda s: s.split(" ", 1)[0].lower().strip(",.!") in _STOP_VERBS),
        ("address", "The direct address", "You + ...",
         lambda s: " you " in lower(s) or lower(s).startswith("you ")),
        ("definition", "The definition", "X + is / means + what it is.",
         lambda s: any(k in lower(s) for k in (" is the ", " is a ", " is an ", " is when ", " are the ", " means "))),
        ("conditional", "The condition", "If + condition, + result.",
         lambda s: lower(s).startswith("if ") or ", if " in lower(s)),
        ("causal", "The reason", "Claim + because + cause.",
         lambda s: " because " in lower(s)),
        ("contrast", "The turn", "One thing + but + another.",
         lambda s: " but " in lower(s)),
        ("result", "The result", "X, so Y.",
         lambda s: ", so " in lower(s)),
        ("sequence", "The sequence", "When / after / once + X, + Y.",
         lambda s: any(lower(s).startswith(p) for p in ("when ", "after ", "before ", "once ", "first ", "then "))
         or " and then " in lower(s)),
        ("comparison", "The comparison", "The more / less + X, the more / less + Y.",
         lambda s: any(k in lower(s) for k in (" more than ", " less than ", " better than ", " worse than ", " the more ", " the less "))),
        ("hedge", "The hedge", "Subject + tends to / often / might + verb.",
         lambda s: any(k in lower(s) for k in (" tends to ", " usually ", " often ", " might ", " probably "))),
        ("concession", "The concession", "Even though / although + X, + Y.",
         lambda s: " even though " in lower(s) or " although " in lower(s)),
        ("analogy", "The comparison image", "X is like Y.",
         lambda s: any(k in lower(s) for k in (" is like ", " it's like ", " it is like ", " think of ", " imagine "))),
        ("enumeration", "The list", "Number one / first ... Number two / second ...",
         lambda s: any(k in lower(s) for k in ("number one", "number two", "number three", "first, ", "second, ", "third, "))),
    ]


def collect_sentences():
    """Real spoken sentences from every transcript in both corpora."""
    pool = []
    for path in sorted(RESEARCH.rglob("*.txt")):
        if "_manifest" in path.parts:
            continue
        channel = path.parent.name
        text = path.read_text(errors="replace")
        for raw in re.split(r"(?<=[.!?])\s+", text):
            s = " ".join(raw.split())
            if not (30 <= len(s) <= 220):
                continue
            if not s[0].isupper():
                continue
            if any(bad in s for bad in ("[", ">>", " um ", " uh ", "http", "www.", "&gt;", "♪")):
                continue
            if s.count(" ") < 4:
                continue
            pool.append({"s": s, "ch": channel})
    return pool


def _pick(pool, test, used, cap=8, per_channel=2):
    picked, counts, seen = [], {}, set()
    for e in pool:
        key = norm(e["s"])
        if key in seen or used.get(key, 0) >= 2:
            continue
        try:
            if not test(e["s"]):
                continue
        except Exception:  # noqa: BLE001 - a malformed sentence is skipped, not fatal
            continue
        if counts.get(e["ch"], 0) >= per_channel:
            continue
        picked.append(e)
        seen.add(key)
        counts[e["ch"]] = counts.get(e["ch"], 0) + 1
        if len(picked) >= cap:
            break
    for e in picked:
        used[norm(e["s"])] = used.get(norm(e["s"]), 0) + 1
    return picked


def build_grammar():
    import hashlib
    pool = collect_sentences()
    pool.sort(key=lambda e: hashlib.md5(norm(e["s"]).encode()).hexdigest())
    used, chapters, toc = {}, [], []
    for pid, name, shape, test in _pattern_defs():
        picked = _pick(pool, test, used)
        if not picked:
            continue
        toc.append(f'<li><a href="#g-{pid}">{escape(name)}</a></li>')
        items = "".join(
            f'<li><span class="ex-sentence">{escape(e["s"])}</span>'
            f'<span class="ex-source">{escape(e["ch"])}</span></li>'
            for e in picked
        )
        chapters.append(f"""<section class="grammar-chapter" id="g-{pid}">
  <h2>{escape(name)}</h2>
  <p class="shape">{escape(shape)}</p>
  <ol class="examples">{items}</ol>
</section>""")
    body = f"""
<section class="hero">
  <p class="eyebrow">A grammar book made only of real sentences</p>
  <h1>The Grammar Book</h1>
  <p class="lede">Every example here is a sentence a human actually said. I copied it verbatim from the library transcripts
  ({len(pool)} usable sentences scanned). The patterns are found by rule in those sentences, so no example sentence is written by me.
  The book rebuilds itself each time the site is built, so it grows as the corpus grows.</p>
</section>
<nav class="toc"><h2>Contents</h2><ol>{''.join(toc)}</ol></nav>
{''.join(chapters)}
"""
    return page("Grammar - The Concept Library", body)


def build_channel_page(ch, concepts, transcripts):
    slug = slugify(ch["folder"])
    mine = [c for c in concepts if c["channel"] == ch["folder"]]
    cards = "\n".join(concept_card(c, "../") for c in mine)
    rows = []
    for t in transcripts:
        yt = f'https://www.youtube.com/watch?v={t["id"]}' if t["id"] else ""
        yt_link = f'<a href="{yt}" target="_blank" rel="noopener">watch</a>' if yt else ""
        local = f'<a href="../../research/{escape(ch["folder"])}/{escape(t["file"])}" target="_blank">transcript</a>'
        rows.append(
            f'<li><span class="row-title">{escape(t["title"])}</span>'
            f'<span class="dots"></span>{yt_link}{local}</li>'
        )
    body = f"""
<section class="channel-head">
  <p class="eyebrow"><a href="../index.html#channels">Channels</a> &middot; {escape(ch['category'])}</p>
  <h1>{badge(ch['folder'])} {escape(ch['folder'])}</h1>
  <p class="lede">This channel has {len(transcripts)} saved transcripts and {len(mine)} concept{'s' if len(mine) != 1 else ''} in the library.
  <a href="https://www.youtube.com/channel/{escape(ch['cid'])}" target="_blank" rel="noopener">Open it on YouTube</a></p>
</section>
<section class="channel-concepts">
  <h2>Concepts</h2>
  {f'<div class="concept-grid">{cards}</div>' if mine else '<p class="section-note">No concepts extracted from this channel yet.</p>'}
</section>
<section class="channel-videos">
  <h2>Saved transcripts</h2>
  <ul class="video-list">
    {chr(10).join(rows) if rows else '<li>No transcripts saved yet.</li>'}
  </ul>
</section>
"""
    return page(f"{ch['folder']} - The Concept Library", body, prefix="../")


def build_concept_page(c, ch):
    more = "".join(
        f'<blockquote class="quote-secondary">&ldquo;{escape(q)}&rdquo;</blockquote>'
        for q in c.get("more", [])
    )
    tags = "".join(f'<span class="tag">{escape(t)}</span>' for t in c.get("tags", []))
    chips = "".join(cat_chip(x) for x in concept_categories(c))
    diagram = render_diagram(c.get("diagram"))
    video_line = ""
    if c.get("videoId"):
        video_line = (
            f'<p class="source">The video is <a href="https://www.youtube.com/watch?v={escape(c["videoId"])}" '
            f'target="_blank" rel="noopener">{escape(c.get("videoTitle", "the source video"))}</a>. '
            f'The channel is <a href="../channels/{slugify(ch["folder"])}.html">{escape(ch["folder"])}</a>.</p>'
        )
    body = f"""
<article class="concept-page">
  <p class="eyebrow"><a href="../index.html#library">Library</a> &middot; <a href="../channels/{slugify(ch['folder'])}.html">{escape(ch['folder'])}</a></p>
  <h1>{escape(c.get('title','Untitled concept'))}</h1>
  <div class="concept-meta">{badge(c['channel'])} <span>{escape(c['channel'])}</span> {chips} {tags}</div>
  {concept_sections(c, ch)}
  {diagram}
  {video_line}
</article>
"""
    return page(f"{c.get('title','Concept')} - The Concept Library", body, prefix="../")


def load_status():
    status = {}
    path = MANIFEST / "status.tsv"
    if path.exists():
        for line in path.read_text().splitlines():
            cols = line.split("\t")
            if len(cols) >= 4:
                status[cols[0]] = {"total": int(cols[1] or 0), "saved": int(cols[2] or 0), "missing": int(cols[3] or 0)}
    return status

# ----------------------------------------------------------------- main



def build_home(guides, channels, concepts):
    tiles = ""
    for slug, label, url, blurb in (
        ("library", "Library", "library.html", "Every concept, in the channels' words."),
        ("topics", "Topics", "topics.html", "Browse the map of themes."),
        ("videos", "Videos", "catalog.html", "All the source channels."),
        ("guides", "Guides", "guides/index.html", "Long reads, assembled and sourced."),
        ("grammar", "Grammar", "grammar.html", "The shapes of good sentences."),
    ):
        cover = cover_for(slug, "")
        img = f'<img src="{cover}" alt="" loading="lazy">' if cover else ""
        tiles += (f'<a class="section-tile" href="{url}">{img}<span>{escape(label)}</span>'
                  f'<em>{escape(blurb)}</em></a>')
    cards = ""
    for g in guides[:6]:
        cover = cover_for(g["slug"], "")
        img = f'<img class="cover" src="{cover}" alt="" loading="lazy">' if cover else ""
        cards += (f'<a class="guide-card" href="guides/{escape(g["slug"])}.html">{img}'
                  f'<h2>{escape(g.get("title", ""))}</h2><p>{escape(g.get("subtitle", ""))}</p>'
                  f'<span class="theme-chip">{len(g.get("sections", []))} chapters</span></a>')
    counts = {}
    for c in concepts:
        for cid in concept_categories(c):
            counts[cid] = counts.get(cid, 0) + 1
    cats = ""
    for cid, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]:
        cats += (f'<a class="cat-tile" href="categories/{escape(cid)}.html">'
                 f'<span>{escape(CATEGORY_LABEL.get(cid, cid))}</span><em>{n}</em></a>')
    body = f"""
<section class="hero home-hero">
  <p class="eyebrow">A psychology library, read slowly</p>
  <h1>{SITE_NAME}</h1>
  <p class="lede">Guides, concepts and grammar for understanding people - assembled from
  {len(channels)} channels and {len(concepts)} concepts, with every sourced sentence naming its source.</p>
  <form class="search-box" action="search.html" method="get" role="search">
    <input type="search" name="q" placeholder="Search concepts, guides, channels..." aria-label="Search the site">
    <button type="submit">Search</button>
  </form>
</section>
<div class="section-tiles home-tiles">{tiles}</div>
<div class="tear" aria-hidden="true"></div>
<section class="home-block">
  <h2 class="block-title">Featured guides</h2>
  <div class="guide-grid">{cards}</div>
</section>
<div class="tear" aria-hidden="true"></div>
<section class="home-block">
  <h2 class="block-title">Browse by topic</h2>
  <div class="cat-grid">{cats}</div>
</section>
"""
    return page(SITE_NAME, body,
                description="A psychology learning library: sourced concepts, long-form guides and a grammar of good sentences.")


def build_about(channels, concepts):
    body = f"""
<section class="hero">
  <p class="eyebrow">About</p>
  <h1>About {SITE_NAME}</h1>
  <p class="lede">A library of psychology, kept honest about where every sentence comes from.</p>
</section>
<article class="about-page">
  <h2>What this is</h2>
  <p>{SITE_NAME} collects the best psychology explanations I could find on YouTube, one idea at a time,
  and turns them into something you can actually study: concept entries, long-form guides and a grammar of good sentences.</p>
  <h2>What is sourced and what is mine</h2>
  <p><strong>Sourced:</strong> every concept entry quotes a channel verbatim - captions cleaned for punctuation and nothing else.
  Each quote names its channel, and the channel pages link the original videos. The channels are the authors; I am the curator.</p>
  <p><strong>Mine:</strong> the connecting text in the guides, the structure, the examples I wrote, and the site itself.
  When a number or claim inside a concept is secondhand it is labeled SECONDARY; when I could not verify something it says UNVERIFIED.</p>
  <h2>How it is built</h2>
  <p>Transcripts are collected with the IDE's youtube tool. I pick the passages worth keeping and assemble them by hand
  into entries and guides. The site is generated as plain HTML and served by GitHub Pages - no accounts,
  no cookies, no trackers beyond a cookie-free visit counter.</p>
  <h2>Corrections and removals</h2>
  <p>If a quote is wrong, a source is missing, or you own this content and want it corrected or removed,
  open an issue at <a href="https://github.com/WilliamsIsaacMann/psychology-library/issues">github.com/WilliamsIsaacMann/psychology-library</a> -
  it will be handled promptly.</p>
  <h2>One honest disclaimer</h2>
  <p><strong>This is education, not therapy.</strong> Nothing here replaces a licensed professional.
  If you are struggling, talk to someone qualified.</p>
</article>
"""
    return page(f"About - {SITE_NAME}", body, url_path="about.html")


def build_search_page():
    body = f"""
<section class="hero">
  <p class="eyebrow">Search</p>
  <h1>Find something</h1>
  <form id="search-form" class="search-box" role="search">
    <input id="search-q" type="search" name="q" placeholder="Search concepts, guides, channels, grammar..." aria-label="Search the site" autofocus>
    <button type="submit">Search</button>
  </form>
  <p class="lede" id="search-status">Type a word or a phrase. Titles rank first, then topics, then the full text.</p>
</section>
<div class="search-kinds" id="search-kinds">
  <button data-kind="" class="kind-chip is-on">All</button>
  <button data-kind="guide" class="kind-chip">Guides</button>
  <button data-kind="concept" class="kind-chip">Concepts</button>
  <button data-kind="channel" class="kind-chip">Channels</button>
  <button data-kind="grammar" class="kind-chip">Grammar</button>
  <button data-kind="topic" class="kind-chip">Topics</button>
</div>
<div id="search-results" class="search-results"></div>
<script src="assets/search.js"></script>
"""
    return page(f"Search - {SITE_NAME}", body, url_path="search.html")


def write_search_index(channels, concepts, guides):
    import html as html_mod
    entries = []
    for c in concepts:
        entries.append({
            "k": "concept", "t": c.get("title", ""), "u": f"concepts/{c['id']}.html",
            "c": c["channel"], "g": [CATEGORY_LABEL.get(x, x) for x in concept_categories(c)],
            "d": shorten(c.get("quote", ""), 160), "x": c.get("quote", ""),
        })
    for g in guides:
        text = " ".join([g.get("intro", "")] + [s.get("heading", "") for s in g.get("sections", [])])
        entries.append({
            "k": "guide", "t": g.get("title", ""), "u": f"guides/{g['slug']}.html",
            "c": g.get("kicker", ""), "g": [], "d": g.get("subtitle", ""), "x": text,
        })
    for ch in channels:
        ctitles = " ".join(c.get("title", "") for c in concepts if c["channel"] == ch["folder"])
        entries.append({
            "k": "channel", "t": ch["folder"], "u": f"channels/{ch['slug']}.html",
            "c": "Channel", "g": [], "d": f"{ch.get('saved', 0)} transcripts saved", "x": ctitles,
        })
    grammar = (SITE / "grammar.html").read_text() if (SITE / "grammar.html").exists() else ""
    for m in re.finditer(r'<section class="grammar-chapter" id="g-([^"]+)">\s*<h2>([^<]+)</h2>', grammar):
        entries.append({
            "k": "grammar", "t": html_mod.unescape(m.group(2)), "u": f"grammar.html#g-{m.group(1)}",
            "c": "Grammar", "g": [], "d": "", "x": "",
        })
    for cid, label, group in TAXONOMY:
        n = sum(1 for c in concepts if cid in concept_categories(c))
        entries.append({
            "k": "topic", "t": label, "u": f"categories/{cid}.html",
            "c": group, "g": [], "d": f"{n} concepts", "x": "",
        })
    (SITE / "search-index.json").write_text(json.dumps(entries, ensure_ascii=False, separators=(",", ":")))
    print(f"   search index: {len(entries)} entries")


def main():
    channels = load_channels()
    concepts = load_concepts()
    status = load_status()
    THUMBS.mkdir(parents=True, exist_ok=True)
    (SITE / "channels").mkdir(parents=True, exist_ok=True)
    (SITE / "concepts").mkdir(parents=True, exist_ok=True)
    if not (SITE / "assets" / "app.js").exists():
        (SITE / "assets" / "app.js").write_text(APP_JS)
    if not (SITE / "assets" / "search.js").exists():
        (SITE / "assets" / "search.js").write_text(SEARCH_JS)
    if not (SITE / "assets" / "style.css").exists():
        (SITE / "assets" / "style.css").write_text(STYLE_CSS)

    for ch in channels:
        ch["slug"] = slugify(ch["folder"])
        ch["videos"] = load_videos(ch["folder"])
        ch["transcripts"] = saved_transcripts(ch["folder"], ch["videos"])
        st = status.get(ch["folder"], {})
        ch["saved"] = len(ch["transcripts"])
        ch["total"] = st.get("total", len(ch["videos"]))

    by_folder = {ch["folder"]: ch for ch in channels}
    for c in concepts:
        if c["channel"] not in by_folder:
            print(f"!! concept references unknown channel: {c['channel']}", file=sys.stderr)
        ch = by_folder.get(c["channel"])
        if ch and not c.get("videoTitle") and c.get("videoId"):
            for v in ch["videos"]:
                if v["id"] == c["videoId"]:
                    c["videoTitle"] = v["title"]
                    break
        if c.get("videoId"):
            fetch_thumb(c["videoId"])

    stats = {
        "channels": len(channels),
        "concepts": len(concepts),
        "saved": sum(ch["saved"] for ch in channels),
    }
    (SITE / "library.html").write_text(build_index(channels, concepts, stats))
    (SITE / "catalog.html").write_text(build_catalog(channels, concepts))
    (SITE / "topics.html").write_text(build_topics(channels, concepts))
    (SITE / "grammar.html").write_text(build_grammar())
    (SITE / "categories").mkdir(parents=True, exist_ok=True)
    for cid, label, group in TAXONOMY:
        (SITE / "categories" / f"{cid}.html").write_text(
            build_category_page(cid, label, group, channels, concepts))
    guides = load_guides()
    if guides:
        (SITE / "guides").mkdir(parents=True, exist_ok=True)
        for g in guides:
            (SITE / "guides" / f'{g["slug"]}.html').write_text(build_guide_page(g, guides))
        (SITE / "guides" / "index.html").write_text(build_guides_index(guides))
        (SITE / "index.html").write_text(build_home(guides, channels, concepts))
        (SITE / "about.html").write_text(build_about(channels, concepts))
        (SITE / "search.html").write_text(build_search_page())
        write_search_index(channels, concepts, guides)
    for ch in channels:
        (SITE / "channels" / f"{ch['slug']}.html").write_text(
            build_channel_page(ch, concepts, ch["transcripts"]))
    for c in concepts:
        ch = by_folder.get(c["channel"]) or {"folder": c["channel"]}
        (SITE / "concepts" / f"{c['id']}.html").write_text(build_concept_page(c, ch))
    write_sitemap()
    print(f"built: {stats['concepts']} concepts, {stats['channels']} channels, "
          f"{stats['saved']} saved transcripts indexed")


def write_sitemap():
    urls = []
    for f in sorted(SITE.rglob("*.html")):
        rel = f.relative_to(SITE).as_posix()
        urls.append(f"  <url><loc>{SITE_URL}{rel}</loc></url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           + "\n".join(urls) + "\n</urlset>\n")
    (SITE / "sitemap.xml").write_text(xml)
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n")


APP_JS = """// Library filtering: search + channel select.
(function () {
  var q = document.getElementById('q');
  var chan = document.getElementById('chan');
  var cat = document.getElementById('cat');
  var count = document.getElementById('count');
  var empty = document.getElementById('empty');
  if (!q || !chan) return;
  var cards = Array.prototype.slice.call(document.querySelectorAll('.concept-card'));
  function apply() {
    var text = (q.value || '').toLowerCase().trim();
    var channel = chan.value;
    var want = cat ? cat.value : '';
    var shown = 0;
    cards.forEach(function (card) {
      var cats = (card.dataset.cats || '').split(' ');
      var ok = (!text || (card.dataset.hay || '').indexOf(text) !== -1) &&
               (!channel || card.dataset.channel === channel) &&
               (!want || cats.indexOf(want) !== -1);
      card.hidden = !ok;
      if (ok) shown++;
    });
    if (count) count.textContent = shown + (shown === 1 ? ' concept' : ' concepts');
    if (empty) empty.hidden = shown !== 0;
  }
  q.addEventListener('input', apply);
  chan.addEventListener('change', apply);
  if (cat) cat.addEventListener('change', apply);
})();
"""

SEARCH_JS = """// Site search: loads search-index.json, ranks with weighted token scoring.
(function () {
  var form = document.getElementById('search-form');
  var input = document.getElementById('search-q');
  var results = document.getElementById('search-results');
  var status = document.getElementById('search-status');
  var kinds = document.getElementById('search-kinds');
  if (!form || !results) return;
  var index = null, kind = '';

  function tokens(q) {
    return (q.normalize('NFKC').toLocaleLowerCase().match(/[\\p{L}\\p{N}]+/gu) || []);
  }
  function load() {
    if (index) return Promise.resolve(index);
    return fetch('search-index.json').then(function (r) { return r.json(); }).then(function (d) { index = d; return d; });
  }
  function score(e, q, toks) {
    var t = (e.t || '').toLowerCase(), s = 0;
    if (t === q) s += 100; else if (t.indexOf(q) !== -1) s += 60;
    toks.forEach(function (k) {
      if (t.indexOf(k) !== -1) s += 20;
      if ((e.g || []).some(function (g) { return g.toLowerCase().indexOf(k) !== -1; })) s += 12;
      if ((e.d || '').toLowerCase().indexOf(k) !== -1) s += 5;
      if ((e.x || '').toLowerCase().indexOf(k) !== -1) s += 1;
    });
    var allInTitle = toks.every(function (k) { return t.indexOf(k) !== -1; });
    if (toks.length > 1 && !allInTitle && s < 20) s = Math.min(s, 3);
    return s;
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  function highlight(container, text, toks) {
    var lower = text.toLowerCase(), ranges = [];
    toks.forEach(function (k) {
      var j = lower.indexOf(k);
      while (j !== -1) { ranges.push([j, j + k.length]); j = lower.indexOf(k, j + k.length); }
    });
    ranges.sort(function (a, b) { return a[0] - b[0]; });
    var merged = [];
    ranges.forEach(function (r) {
      var last = merged[merged.length - 1];
      if (last && r[0] <= last[1]) last[1] = Math.max(last[1], r[1]);
      else merged.push([r[0], r[1]]);
    });
    var i = 0;
    merged.forEach(function (r) {
      if (r[0] > i) container.appendChild(document.createTextNode(text.slice(i, r[0])));
      var m = document.createElement('mark');
      m.textContent = text.slice(r[0], r[1]);
      container.appendChild(m); i = r[1];
    });
    if (i < text.length) container.appendChild(document.createTextNode(text.slice(i)));
  }
  var KIND_LABEL = { guide: 'Guide', concept: 'Concept', channel: 'Channel', grammar: 'Grammar', topic: 'Topic' };
  function render(q) {
    var toks = tokens(q);
    results.textContent = '';
    if (!toks.length) {
      if (status) status.textContent = 'Type a word or a phrase. Titles rank first, then topics, then the full text.';
      return;
    }
    load().then(function (data) {
      var hits = data.map(function (e) { return [score(e, q.toLowerCase(), toks), e]; })
        .filter(function (h) { return h[0] > 0 && (!kind || h[1].k === kind); })
        .sort(function (a, b) { return b[0] - a[0] || a[1].t.localeCompare(b[1].t); })
        .slice(0, 60);
      if (status) status.textContent = hits.length
        ? hits.length + (hits.length === 1 ? ' result' : ' results') + ' for \\u201c' + q + '\\u201d'
        : 'Nothing found for \\u201c' + q + '\\u201d. Try fewer or different words.';
      hits.forEach(function (h) {
        var e = h[1];
        var a = el('a', 'result'); a.href = e.u;
        a.appendChild(el('span', 'kind-chip', KIND_LABEL[e.k] || e.k));
        var h3 = el('h3'); highlight(h3, e.t, toks); a.appendChild(h3);
        var sub = [e.c].concat(e.g || []).filter(Boolean).join(' \\u00b7 ');
        if (sub) a.appendChild(el('p', 'result-meta', sub));
        if (e.d) { var pr = el('p', 'result-snippet'); highlight(pr, e.d, toks); a.appendChild(pr); }
        results.appendChild(a);
      });
    });
  }
  function sync() {
    var q = input.value;
    var u = new URL(location.href);
    if (q) u.searchParams.set('q', q); else u.searchParams.delete('q');
    history.replaceState(null, '', u);
    render(q);
  }
  form.addEventListener('submit', function (ev) { ev.preventDefault(); sync(); });
  input.addEventListener('input', function () { clearTimeout(input._t); input._t = setTimeout(sync, 120); });
  if (kinds) kinds.addEventListener('click', function (ev) {
    var b = ev.target.closest('button'); if (!b) return;
    kind = b.dataset.kind || '';
    Array.prototype.forEach.call(kinds.children, function (x) { x.classList.toggle('is-on', x === b); });
    render(input.value);
  });
  var q0 = new URLSearchParams(location.search).get('q') || '';
  input.value = q0;
  if (q0) render(q0);
})();
"""

STYLE_CSS = """/* The Concept Library - paper & ink */
:root {
  --paper: #f4eee1;
  --card: #fbf7ee;
  --ink: #201c17;
  --muted: #6f6759;
  --line: rgba(32, 28, 23, 0.28);
  --faint: rgba(32, 28, 23, 0.12);
  --oxblood: #7d2e20;
  --moss: #3c5647;
  --gold: #b98a2e;
  --serif: "Iowan Old Style", "Palatino Linotype", Georgia, "Times New Roman", serif;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { background: var(--paper); }
body {
  margin: 0;
  color: var(--ink);
  background:
    radial-gradient(1200px 600px at 15% -10%, rgba(185, 138, 46, 0.10), transparent 60%),
    radial-gradient(900px 500px at 110% 0%, rgba(125, 46, 32, 0.07), transparent 55%),
    var(--paper);
  font-family: var(--sans);
  font-size: 16px;
  line-height: 1.55;
}
a { color: inherit; }
code { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: 0.86em; }

.masthead { border-bottom: 3px double var(--ink); }
.masthead-inner {
  max-width: 1120px; margin: 0 auto; padding: 18px 24px;
  display: flex; align-items: baseline; justify-content: space-between; gap: 16px;
}
.wordmark {
  font-family: var(--serif); font-size: 20px; letter-spacing: 0.04em;
  text-decoration: none; text-transform: uppercase;
}
.masthead nav { display: flex; gap: 18px; font-size: 13px; letter-spacing: 0.12em; text-transform: uppercase; }
.masthead nav a { text-decoration: none; color: var(--muted); }
.masthead nav a:hover { color: var(--oxblood); }

main { max-width: 1120px; margin: 0 auto; padding: 0 24px 72px; }

.hero { padding: 64px 0 40px; border-bottom: 1px solid var(--line); }
.eyebrow {
  font-size: 12px; letter-spacing: 0.24em; text-transform: uppercase;
  color: var(--muted); margin: 0 0 14px;
}
.hero h1 {
  font-family: var(--serif); font-weight: 500; font-size: clamp(42px, 7vw, 84px);
  line-height: 1.02; margin: 0 0 22px; letter-spacing: -0.01em;
}
.lede { max-width: 640px; font-size: 17px; color: var(--muted); margin: 0; }
.lede a { color: var(--oxblood); }

.library { padding-top: 34px; }
.toolbar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 14px;
  padding: 14px 0 26px;
}
.search input, .chan-filter select {
  font: inherit; font-size: 14px; color: var(--ink);
  background: var(--card);
  border: 1px solid var(--line); border-radius: 2px;
  padding: 9px 12px;
  box-shadow: 2px 2px 0 var(--faint);
}
.search input { width: min(380px, 60vw); }
.search input:focus, .chan-filter select:focus { outline: 2px solid var(--gold); outline-offset: 1px; }
.count {
  margin-left: auto; font-size: 12px; letter-spacing: 0.16em; text-transform: uppercase; color: var(--muted);
}

.concept-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 22px;
}
.concept-card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 3px;
  box-shadow: 4px 4px 0 var(--faint);
  overflow: hidden;
  transition: transform 120ms ease, box-shadow 120ms ease;
}
.concept-card:hover { transform: translate(-1px, -2px); box-shadow: 6px 7px 0 var(--faint); }
.card-link { display: block; text-decoration: none; height: 100%; }
.thumb {
  display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover;
  filter: saturate(0.82) contrast(1.02);
  border-bottom: 1px solid var(--line);
}
.thumb-fallback {
  display: flex; align-items: center; justify-content: center;
  background: repeating-linear-gradient(45deg, var(--card), var(--card) 14px, #f1e9d8 14px, #f1e9d8 15px);
}
.thumb-fallback span {
  font-family: var(--serif); font-size: 44px; color: var(--faint);
}
.card-body { padding: 16px 18px 18px; }
.card-body h3 {
  font-family: var(--serif); font-weight: 600; font-size: 21px; line-height: 1.2;
  margin: 0 0 10px;
}
.card-body blockquote {
  margin: 0 0 14px; font-family: var(--serif); font-style: italic; font-size: 15px;
  color: #3d372e; line-height: 1.45;
}
.card-meta { display: flex; align-items: center; gap: 8px; font-size: 12px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); }
.theme-chip {
  border: 1px solid color-mix(in srgb, var(--gold) 65%, transparent);
  color: #7a5c17; border-radius: 2px; padding: 1px 7px;
  font-size: 10px; letter-spacing: 0.14em; text-transform: uppercase; white-space: nowrap;
}

/* catalog */
.catalog-cat { padding: 26px 0 10px; border-bottom: 1px dotted var(--line); }
.catalog-cat h2 { font-family: var(--serif); font-weight: 500; font-size: 24px; margin: 0 0 10px; }
.cat-count { font-family: var(--sans); font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); margin-left: 8px; }
.cat-list { list-style: none; margin: 6px 0 12px; padding: 0; max-width: 820px; }
.cat-list li { padding: 4px 0; border-bottom: 1px dotted var(--faint); font-size: 14px; }
.cat-list a { text-decoration: none; color: var(--oxblood); }
.cat-list a:hover { text-decoration: underline; }
.cat-list.auto li { color: #4a443a; }
.muted { color: var(--muted); font-size: 12px; }
.auto-badge, .curated-badge {
  font-size: 9px; letter-spacing: 0.14em; text-transform: uppercase;
  border-radius: 2px; padding: 1px 6px; margin-left: 4px;
}
.auto-badge { border: 1px dashed var(--muted); color: var(--muted); }
.curated-badge { border: 1px solid var(--moss); color: var(--moss); }

/* book chapters */
.book-entry { max-width: 820px; padding: 34px 0; border-bottom: 1px dotted var(--line); }
.book-kicker { display: flex; align-items: center; gap: 8px; font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--muted); margin: 0 0 6px; }
.book-entry h2 { font-family: var(--serif); font-weight: 500; font-size: 30px; line-height: 1.15; margin: 0 0 16px; }
.chapter-section { margin: 18px 0; }
.chapter-section h2 { font-family: var(--serif); font-weight: 600; font-size: 18px; margin: 0 0 8px; color: var(--oxblood); }
.verbatim { font-family: var(--serif); font-size: 17px; line-height: 1.6; margin: 0 0 12px; padding-left: 16px; border-left: 1px solid var(--faint); }
.excerpt { font-size: 14px; color: #4a443a; line-height: 1.65; margin: 0; }
.excerpt-note { font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); margin: 0 0 6px; }
.toc { margin: 26px 0; padding: 18px 22px; background: var(--card); border: 1px solid var(--line); box-shadow: 4px 4px 0 var(--faint); max-width: 640px; }
.toc h2 { font-family: var(--serif); font-weight: 500; font-size: 18px; margin: 0 0 8px; }
.toc ol { margin: 0; padding-left: 20px; }
.toc li { padding: 3px 0; font-size: 14px; }
.toc a { color: var(--oxblood); text-decoration: none; }
.appendix { margin: 40px 0; }
.appendix summary { cursor: pointer; font-family: var(--serif); font-size: 20px; }
.catalog-cat h2 a { text-decoration: none; }
.catalog-cat h2 a:hover { color: var(--oxblood); }

/* guides */
.guide-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 18px; margin-top: 30px; }
.guide-card { display: block; text-decoration: none; background: var(--card); border: 1px solid var(--line); box-shadow: 4px 4px 0 var(--faint); padding: 22px 24px; border-radius: 3px; }
.guide-card:hover { border-color: var(--ink); }
.guide-card h2 { font-family: var(--serif); font-weight: 500; font-size: 26px; margin: 0 0 8px; }
.guide-card p { color: var(--muted); margin: 0 0 12px; font-size: 14px; }
.guide-section { max-width: 760px; padding: 30px 0; border-bottom: 1px dotted var(--line); }
.guide-section h2 { font-family: var(--serif); font-weight: 500; font-size: 28px; margin: 0 0 12px; }
.guide-section p { font-size: 16px; line-height: 1.65; margin: 0 0 12px; }
.guide-section ul { margin: 0 0 14px; padding-left: 22px; }
.guide-section li { padding: 3px 0; }
.guide-quote {
  margin: 18px 0; padding: 14px 18px; background: var(--card);
  border: 1px solid var(--line); border-left: 3px solid var(--oxblood);
  font-family: var(--serif); font-style: italic; font-size: 17px; line-height: 1.55;
}
.guide-quote footer { display: flex; align-items: center; gap: 8px; margin-top: 10px; font-family: var(--sans); font-style: normal; font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); }
.guide-card .cover { display: block; width: calc(100% + 48px); margin: -22px -24px 16px; aspect-ratio: 16 / 9; object-fit: cover; border-bottom: 1px solid var(--line); filter: saturate(0.85); }
.guide-hero-cover { margin: 26px 0 0; max-width: 560px; width: 100%; border: 1px solid var(--line); box-shadow: 4px 4px 0 var(--faint); filter: saturate(0.85); }
.section-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 14px; margin-top: 28px; }
.section-tile { display: block; text-decoration: none; background: var(--card); border: 1px solid var(--line); border-radius: 3px; overflow: hidden; box-shadow: 3px 3px 0 var(--faint); }
.section-tile:hover { border-color: var(--ink); }
.section-tile img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; border-bottom: 1px solid var(--line); filter: saturate(0.85); }
.section-tile span { display: block; padding: 10px 14px; font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--muted); }
.step-num { display: inline-flex; align-items: center; justify-content: center; min-width: 34px; height: 34px; margin-right: 12px; border-radius: 50%; background: color-mix(in srgb, var(--oxblood) 10%, transparent); border: 1px solid color-mix(in srgb, var(--oxblood) 45%, transparent); font-family: var(--sans); font-size: 15px; color: var(--oxblood); vertical-align: middle; }
.tips { margin: 18px 0; padding: 14px 18px; background: color-mix(in srgb, var(--moss) 7%, var(--card)); border: 1px solid color-mix(in srgb, var(--moss) 35%, var(--line)); border-left: 3px solid var(--moss); border-radius: 3px; }
.tips h3 { margin: 0 0 8px; color: var(--moss); font-style: normal; font-size: 12px; letter-spacing: 0.16em; text-transform: uppercase; }
.tips ul { margin: 0; }
.source-videos { margin: 20px 0; border: 1px solid var(--line); border-radius: 3px; background: var(--card); }
.source-videos summary { cursor: pointer; padding: 10px 16px; font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--oxblood); }
.video-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 16px; padding: 0 16px 16px; }
.video-embed iframe { width: 100%; aspect-ratio: 16 / 9; border: 1px solid var(--line); display: block; }
.video-credit { display: flex; align-items: center; gap: 8px; margin: 6px 0 0; font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); }

/* front page entry cards + topics index */
.entry-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 16px; padding: 28px 0 8px; }
.entry-card { display: block; text-decoration: none; background: var(--card); border: 1px solid var(--line); border-radius: 3px; padding: 20px 22px; box-shadow: 4px 4px 0 var(--faint); }
.entry-card:hover { border-color: var(--ink); }
.entry-kicker { font-size: 11px; letter-spacing: 0.16em; text-transform: uppercase; color: var(--gold); }
.entry-card h2 { font-family: var(--serif); font-weight: 500; font-size: 24px; margin: 6px 0 8px; }
.entry-card p { margin: 0; color: var(--muted); font-size: 14px; line-height: 1.55; }
.topic-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 18px; padding: 30px 0; }
.topic-card { display: block; text-decoration: none; background: var(--card); border: 1px solid var(--line); border-radius: 3px; padding: 18px 20px; box-shadow: 3px 3px 0 var(--faint); }
.topic-card:hover { border-color: var(--ink); }
.topic-group { font-size: 10px; letter-spacing: 0.18em; text-transform: uppercase; color: var(--muted); }
.topic-card h2 { font-family: var(--serif); font-weight: 500; font-size: 22px; margin: 4px 0 6px; }
.topic-card p { margin: 0 0 10px; font-size: 14px; color: #4a443a; line-height: 1.5; }
.topic-counts { font-size: 12px; color: var(--muted); }

/* reading comfort */
.verbatim { max-width: 68ch; }
.guide-section p, .lede { max-width: 68ch; }

/* grammar book */
.grammar-chapter { max-width: 780px; padding: 28px 0; border-bottom: 1px dotted var(--line); }
.grammar-chapter h2 { font-family: var(--serif); font-weight: 500; font-size: 28px; margin: 0 0 4px; }
.shape { font-family: ui-monospace, "SF Mono", Menlo, monospace; font-size: 13px; color: var(--oxblood); letter-spacing: 0.02em; margin: 0 0 16px; }
.examples { margin: 0; padding-left: 26px; }
.examples li { padding: 8px 0; border-bottom: 1px dotted var(--faint); }
.ex-sentence { font-family: var(--serif); font-size: 17px; line-height: 1.55; display: block; }
.ex-source { font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); }

/* guide images (wikiHow-style alternation) */
.guide-image { margin: 24px 0; }
.guide-image img { width: 100%; max-width: 640px; display: block; border: 1px solid var(--line); box-shadow: 4px 4px 0 var(--faint); filter: saturate(0.85); }
.guide-image figcaption { font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); margin-top: 8px; }
.guide-section h3 {
  font-family: var(--serif); font-style: italic; font-weight: 500; font-size: 17px;
  color: var(--muted); margin: 24px 0 8px; letter-spacing: 0.02em;
}
.guide-table { border-collapse: collapse; width: 100%; max-width: 720px; font-size: 14px; margin: 10px 0 18px; }
.guide-table th, .guide-table td { text-align: left; padding: 8px 12px 8px 0; border-bottom: 1px solid var(--line); vertical-align: top; }
.guide-table th { font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); font-weight: 500; }
.badge {
  display: inline-flex; align-items: center; justify-content: center;
  width: 22px; height: 22px; border-radius: 50%;
  background: color-mix(in srgb, var(--badge, var(--oxblood)) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--badge, var(--oxblood)) 55%, transparent);
  color: var(--badge, var(--oxblood));
  font-family: var(--serif); font-size: 11px; font-weight: 700;
}
.empty { color: var(--muted); font-style: italic; padding: 30px 0; }

.directory { margin-top: 70px; border-top: 3px double var(--ink); padding-top: 34px; }
.directory h2, .channel-concepts h2, .channel-videos h2, .more-quotes h2 {
  font-family: var(--serif); font-weight: 500; font-size: 30px; margin: 0 0 8px;
}
.section-note { color: var(--muted); margin: 0 0 24px; }
.channel-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.channel-tile {
  display: grid; grid-template-columns: auto 1fr; grid-template-rows: auto auto auto;
  column-gap: 12px; align-items: center;
  background: var(--card); border: 1px solid var(--line); border-radius: 3px;
  padding: 14px 16px; text-decoration: none;
  box-shadow: 3px 3px 0 var(--faint);
}
.channel-tile:hover { border-color: var(--ink); }
.channel-tile .badge { grid-row: 1 / 4; width: 34px; height: 34px; font-size: 14px; }
.tile-name { font-family: var(--serif); font-size: 17px; line-height: 1.2; }
.tile-cat { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; }
.tile-stats { font-size: 12px; color: var(--muted); }

/* channel + concept pages */
.channel-head, .concept-page { padding: 48px 0 26px; border-bottom: 1px solid var(--line); }
.channel-head h1, .concept-page h1 {
  font-family: var(--serif); font-weight: 500; font-size: clamp(32px, 5vw, 56px);
  margin: 0 0 14px; line-height: 1.06; display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
}
.channel-head h1 .badge { width: 40px; height: 40px; font-size: 16px; }
.channel-head .lede a, .source a, .concept-page .eyebrow a { color: var(--oxblood); }

.channel-concepts, .channel-videos { padding: 36px 0; border-bottom: 1px solid var(--line); }
.channel-videos { border-bottom: 0; }
.video-list { list-style: none; margin: 18px 0 0; padding: 0; max-width: 760px; }
.video-list li {
  display: flex; align-items: baseline; gap: 10px;
  padding: 7px 0; border-bottom: 1px dotted var(--line); font-size: 14px;
}
.video-list a { color: var(--oxblood); text-decoration: none; white-space: nowrap; }
.video-list a:hover { text-decoration: underline; }
.row-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dots { flex: 1; border-bottom: 1px dotted transparent; }

.concept-page { max-width: 820px; }
.concept-page h1 { display: block; }
.concept-meta { display: flex; align-items: center; gap: 10px; font-size: 12px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); margin-bottom: 26px; }
.tag {
  border: 1px solid var(--line); border-radius: 999px; padding: 2px 9px;
  font-size: 11px; letter-spacing: 0.06em; text-transform: none; color: var(--muted);
}
.quote-primary {
  font-family: var(--serif); font-size: clamp(20px, 2.6vw, 27px); font-style: italic;
  line-height: 1.5; margin: 0 0 30px; padding: 4px 0 4px 22px;
  border-left: 3px solid var(--oxblood);
}
.quote-secondary {
  font-family: var(--serif); font-size: 18px; font-style: italic; line-height: 1.55;
  margin: 0 0 14px; color: #3d372e;
}
.diagram { margin: 34px 0; padding: 20px; background: var(--card); border: 1px solid var(--line); box-shadow: 4px 4px 0 var(--faint); }
.diagram svg { width: 100%; height: auto; display: block; }
.diagram figcaption { margin-top: 12px; font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; color: var(--muted); text-align: center; }
.more-quotes { margin: 34px 0; }
.more-quotes h2 { font-size: 22px; }
.source { margin-top: 30px; font-size: 14px; color: var(--muted); }

.colophon {
  border-top: 3px double var(--ink); margin-top: 30px;
  max-width: 1120px; margin-left: auto; margin-right: auto;
  padding: 22px 24px 60px; font-size: 13px; color: var(--muted); max-width: 760px;
}
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }

/* --- ancient library: grain, candlelight, torn edges --- */
:root { --paper2: #ebe1cf; --accent: #865b38; --border: #d5c7ae; }
body::before {
  content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
  opacity: 0.055;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2'/><feColorMatrix values='0 0 0 0 0.32 0 0 0 0 0.25 0 0 0 0 0.16 0 0 0 0.6 0'/></filter><rect width='220' height='220' filter='url(%23n)'/></svg>");
}
body::after {
  content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
  background:
    radial-gradient(58vw 38vh at 10% -4%, rgba(255, 176, 66, 0.14), transparent 62%),
    radial-gradient(40vw 30vh at 92% 6%, rgba(255, 150, 40, 0.09), transparent 58%);
  animation: candle 9s ease-in-out infinite alternate;
}
@keyframes candle { from { opacity: 0.55; } to { opacity: 0.95; } }
@media (prefers-reduced-motion: reduce) { body::after { animation: none; opacity: 0.75; } }
.masthead, main, .colophon { position: relative; z-index: 1; }
.tear {
  height: 20px; margin: 30px 0; opacity: 0.9;
  background: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='20'><path d='M0 12 L8 8 L16 14 L26 7 L36 12 L48 6 L58 13 L70 8 L82 15 L94 7 L104 12 L116 6 L128 13 L140 9 L152 15 L164 7 L176 12 L188 8 L200 14 L212 7 L224 12 L236 9 L240 12 L240 20 L0 20 Z' fill='%23201c17' opacity='0.16'/></svg>") repeat-x center / auto 20px;
}
.guide-section > p:first-of-type::first-letter {
  font-family: var(--serif); font-size: 3.1em; line-height: 0.9; float: left;
  padding: 5px 8px 0 0; color: var(--oxblood);
}
/* home */
.home-hero .search-box { margin-top: 26px; }
.search-box { display: flex; gap: 10px; margin-top: 26px; max-width: 560px; }
.search-box input {
  flex: 1; font: inherit; font-size: 15px; padding: 12px 14px; color: var(--ink);
  background: var(--card); border: 1px solid var(--line); border-radius: 2px; box-shadow: 2px 2px 0 var(--faint);
}
.search-box input:focus { outline: 2px solid var(--gold); outline-offset: 1px; }
.search-box button {
  font: inherit; font-size: 13px; letter-spacing: 0.1em; text-transform: uppercase;
  padding: 12px 18px; background: var(--ink); color: var(--paper); border: 0; border-radius: 2px; cursor: pointer;
}
.home-tiles { margin-top: 32px; }
.home-block { padding: 30px 0 10px; }
.block-title { font-family: var(--serif); font-weight: 500; font-size: 30px; margin: 0 0 6px; }
.cat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 12px; margin-top: 18px; }
.cat-tile {
  display: flex; justify-content: space-between; align-items: baseline; gap: 10px; text-decoration: none;
  background: var(--card); border: 1px solid var(--line); padding: 12px 16px; border-radius: 2px; box-shadow: 2px 2px 0 var(--faint);
}
.cat-tile:hover { border-color: var(--ink); }
.cat-tile em { color: var(--muted); font-style: normal; font-size: 12px; }
.section-tile em { display: block; padding: 0 14px 12px; font-size: 12px; color: var(--muted); font-style: normal; }
/* about */
.about-page { max-width: 720px; padding: 30px 0; }
.about-page h2 { font-family: var(--serif); font-weight: 500; font-size: 24px; margin: 28px 0 8px; }
.about-page p { line-height: 1.7; margin: 0 0 12px; }
.about-page a { color: var(--oxblood); }
/* search */
.search-kinds { display: flex; flex-wrap: wrap; gap: 8px; padding: 22px 0 8px; }
.kind-chip {
  font: inherit; font-size: 12px; letter-spacing: 0.1em; text-transform: uppercase;
  padding: 6px 12px; background: var(--card); border: 1px solid var(--line); border-radius: 999px;
  color: var(--muted); cursor: pointer;
}
.kind-chip.is-on { background: var(--ink); color: var(--paper); border-color: var(--ink); }
.search-results { max-width: 760px; padding: 14px 0 40px; }
.result {
  display: block; text-decoration: none; padding: 16px 18px; margin: 0 0 12px;
  background: var(--card); border: 1px solid var(--line); border-radius: 3px; box-shadow: 2px 2px 0 var(--faint);
}
.result:hover { border-color: var(--ink); }
.result h3 { font-family: var(--serif); font-weight: 500; font-size: 22px; margin: 6px 0 4px; }
.result .kind-chip { cursor: default; }
.result-meta { font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); margin: 0 0 6px; }
.result-snippet { font-size: 14px; color: #4a443a; margin: 0; }
.result mark { background: rgba(185, 138, 46, 0.28); color: inherit; padding: 0 1px; }

@media (max-width: 640px) {
  .hero { padding-top: 40px; }
  .toolbar { align-items: stretch; }
  .count { margin-left: 0; }
}
"""


if __name__ == "__main__":
    main()
