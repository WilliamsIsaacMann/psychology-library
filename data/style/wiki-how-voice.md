# The site's writing voice - wikiHow templates (2026-12-22, rev 2)

The template inventory mined from 60 wikiHow pages lives in `wiki-how-templates.md`.
The complete comparison against wikiHow (2026-12-22) added the rules below.

## The real differences (ours vs wikiHow)

| wikiHow | ours (before rev 2) |
|---|---|
| opener: 2-5 word instruction ("Stand up straight.") | long abstract opener ("Start with the frame.") |
| one idea per sentence, 8-14 words | 3 clauses per sentence, 25-40 words |
| concrete action right after the reason ("Write them on sticky notes.") | abstraction ("a small experiment in attention") |
| plain words: "a quick confidence boost" | compressed clever phrasing ("it says how much, never what for") |
| never talks about the article itself | "This guide follows the loop...", "the library treats..." |
| defines by doing ("Good posture can go a long way.") | defines by naming ("a constraint, not a design") |

## Rules (hard)

1. Open a section with a 2-6 word plain statement or instruction. No "the frame", no "the map".
2. One idea per sentence. Max 30 words per sentence (the checker fails longer ones).
3. Average sentence length under 18 words.
4. Every paragraph contains at least one concrete thing: a number, an example, a named
   situation, a quote, or a colon list.
5. Never talk about the guide or the library in the body: no "this guide", no "the library",
   no meta about sourcing. Quotes are simply attributed: "The Hungry Psychologist puts it
   this way: '...'".
6. Explain like wikiHow: say what it is in five plain words, then a reason, then what to do
   or what happens, then an example.
7. "you" is fine. Keep the verbatim quotes exactly as captured.
8. No promo intensifiers (very, really, powerful...) outside quotes.

## Worked example (target style)

Intro: "Most people are better at getting gifts than at picking them. That is easy to fix.
Picking well is a short loop you repeat for years: notice something about a person, guess
what it means, spend time or money, then see what happened. Do it well and both people
change. The giver learns to see someone accurately. The receiver gets proof of being seen."

Section: "Give first: it is a strength, not a tax
Start with what a gift is for. A gift is not a tax you pay for being liked. It is not a move
in a game. Done well, it changes both people: you practice seeing someone accurately, and
they get evidence of having been seen.
That is why "what's the budget?" is a poor first question. A budget is a limit, not a plan.
It says how much, never what for. The Hungry Psychologist puts the measure of strength where
it belongs - in how much you can love, not how much you can lift - and the same correction
works for money: not how much you can spend either."

## Gate

`python3 tools/check_guide_style.py data/guides/<slug>.json` must report 0 errors.
Fix warnings where they point at real slop (abstract paragraphs, promo words).
