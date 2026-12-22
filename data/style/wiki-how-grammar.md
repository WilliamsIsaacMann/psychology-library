# The Grammar of wikiHow

Measured, not guessed. Every number below is counted from the local corpus:
204,279 words of current wikiHow and 223,080 words of 2010/2021
snapshots (style-corpus/wiki-how, gitignored). Regenerate with
`python3 tools/mine_wikihow_grammar.py`.

## 1. How long a wikiHow sentence is

- Current wikiHow averages **17.3 words** per sentence (median 16, 90th percentile 30); old wikiHow averages 16.3.
- Only 16.8% of sentences run past 25 words. Long sentences are the exception.

## 1b. The sentence-length distribution (the shape, not the average)

| band | current | old |
|---|---|---|
| 1-6 words | 12.2% | 13.7% |
| 7-14 words | 31.7% | 33.8% |
| 15-25 words | 39.3% | 38.7% |
| 26+ words | 16.8% | 13.9% |

Paragraph median: 35 words (p25 24, p75 49).
The shape is the point: plenty of long and medium sentences, a sprinkle of very short ones.

## 2. Punctuation, per 1,000 words

| mark | current | old (2010/2021) |
|---|---|---|
| colon `:` | 4.49 | 32.63 |
| semicolon `;` | 0.45 | 1.13 |
| spaced dash ` - ` | 0.15 | 0.35 |
| em dash `—` | 0.86 | 0.20 |
| parenthesis `(` | 1.62 | 2.20 |
| exclamation `!` | 2.64 | 4.05 |
| question `?` | 3.46 | 3.54 |

- Colons exist but are rare: about one every 223 words in current wikiHow. Roughly 58% of them introduce an actual list or quoted phrasing.
- Semicolons are nearly extinct. A semicolon in a sentence is a strong sign the sentence should be two sentences.

## 3. Who wikiHow talks to

| word | current | old |
|---|---|---|
| you | 37.5 | 31.9 |
| we | 2.5 | 1.2 |
| I | 4.16 | 3.31 |

The reader is the subject: `you` appears several times per 100 words. `I` is almost absent.

## 4. How they connect reasons

| link | current | old |
|---|---|---|
| because | 0.62 | 0.82 |
| if | 7.98 | 6.58 |

Reasons follow the claim immediately, usually with `if` or a plain second sentence - not with
`thus`, `hence` or `moreover`.

## 5. Words to avoid

Academic connectors (`thus`, `hence`, `moreover`, `utilize`, `leverage`, ...) appear 0.17 times per 1,000 words in current wikiHow - effectively never.

## 6. Paragraphs

- Median paragraph in a wikiHow article: **16569 words** (old: 4184).
- A paragraph is a step's worth of thinking: opener, reason, action, caveat.

## 7. The rules (derived from the numbers)

1. One sentence = one idea, average ~17 words, hard cap 25 words (90% of wikiHow sentences are under 30).
2. Colons: at most one per paragraph, only to introduce a real list or a quote. (Current wikiHow: 4.49 per 1,000 words.)
3. No semicolons (0.45 per 1,000 words in modern text). Split the sentence.
4. Spaced dashes (` - `) are rare too (0.15 per 1,000 words). Prefer a period.
5. Address the reader (`you`) - never `I`, almost never `we`.
6. Give the reason right after the claim, with `if`, `because`, or a plain next sentence.
7. No academic connectors: thus, hence, moreover, furthermore, utilize, leverage, facilitate.
8. Keep paragraphs near 16569 words, one step each.
