# Psychology Learning Library

A free, curated psychology learning library: 64 concepts distilled from 865 transcripts across 50 channels, with every quote attributed to its source channel.

**Live site:** https://williamsisaacmann.github.io/psychology-library/

## What's here

- `site/` - the built static site (generated, do not edit by hand)
- `docs/` - the deployed copy of `site/` (GitHub Pages serves this folder)
- `data/concepts/` - the curated concept entries (JSON, one file per channel) - the real product
- `data/guides/` - the long-form guides
- `tools/build_site.py` - the static site generator

## Rebuild

```bash
python3 tools/build_site.py    # regenerates site/
rsync -a --delete site/ docs/  # refresh the deployed copy
```

The rebuild reads the transcript corpus from `research/`, which stays local and is not committed (copyright and size).

## Disclaimer

Education, not therapy - nothing here replaces a licensed professional. Quotes are verbatim from public captions and attributed. Rights-holders can open an issue for correction or removal.
