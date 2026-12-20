# Adam ground-up self-learning pipeline

This directory is a from-scratch learner that lives beside the existing Amni-Ai runtime. It does not replace `adam.sh`, `adam.bat`, `amni/`, or `crates/`. Sphere placement follows the same cube-face cell construction as [`helium/amem/sphere.amni`](../helium/amem/sphere.amni).

The bootstrap teaches English from:

1. **WordNet** glosses (offline dictionary)
2. **Grokipedia** articles (encyclopedia)
3. **Anthony's local directories** (optional; secret-like names and bodies are skipped)

After bootstrap, curiosity / persistence / springboard loops scour public pages, store lessons on the sphere, and run a conservative self-optimize step.

## Layout

```
adam/
  adamsl/          Python package
  scripts/         bootstrap, title index, loops, smoke
  tests/           unit tests + live Grokipedia checks
  config.json
  data/            generated corpus, caches (gitignored)
  runs/            checkpoints and loop state (gitignored)
```

## Grokipedia instead of Wikipedia

Grokipedia has **no public bulk dump**. `/api/` is disallowed by robots.txt, including the JSON search API. This pipeline therefore uses only robots-allowed public surfaces:

| Purpose | URL | Notes |
|---|---|---|
| Crawl rules | `https://grokipedia.com/robots.txt` | `Disallow: /api/` except `Allow: /api/og` |
| Article HTML | `https://grokipedia.com/page/<Title>` | Main text source |
| HTML search fallback | `https://grokipedia.com/search?q=<query>` | Used only when the local title index misses |
| Sitemap index | `https://assets.grokipedia.com/sitemap/sitemap-index.xml` | Declared in robots.txt |
| Child sitemaps | `https://assets.grokipedia.com/sitemap/sitemap-NNNNN.xml` | Title discovery |
| Assets crawl rules | `https://assets.grokipedia.com/robots.txt` | `Allow: /sitemap/` |

Polite defaults: descriptive User-Agent, robots.txt honored per host, 1 request/second/host, HTTPS only, response size caps. `/api/full-text-search` and other `/api/` paths are never requested.

Article parsing keeps the `article-body` prose and drops table-of-contents rails, listen/share chrome, citation markers, the References section, and the site footer.

Wiktionary (`https://en.wiktionary.org/wiki/<word>`) remains the live English dictionary source. WordNet is downloaded from `https://wordnetcode.princeton.edu/wn3.1.dict.tar.gz` when the local dict files are missing.

## Setup

From the repository root:

```bash
python -m pip install -r adam/requirements.txt
```

## Bootstrap

```bash
python adam/scripts/fetch_sources.py --max-articles 40 --max-sitemaps 1
python adam/scripts/build_title_index.py --max-sitemaps 4
python adam/scripts/bootstrap.py --steps 200
```

`config.json` defaults to 200 encyclopedia articles and 4 child sitemaps so a first run stays polite. Raise `corpus.max_articles` and `corpus.max_sitemaps` when you want a larger cache. Fetched pages are stored under `adam/data/raw/grokipedia/` and reused.

Anthony's directories:

```json
"anthony_dirs": ["~/notes", "~/Amni-Ai"]
```

Files whose names look like secrets (`.env`, `token`, `id_rsa`, …) or whose bodies contain private-key / API-key patterns are skipped and listed in `data/corpus/anthony_skipped.json`.

## Learning loops

```bash
python adam/scripts/run_loops.py --run v0 --cycles 3
```

Each cycle:

- curiosity enqueues weak / sparse topics
- springboard enqueues relation questions (`how does A relate to B`)
- persistence **reserves** `springboard_per_cycle` queue slots so curiosity cannot starve those relation questions
- topic lookup ranks **exact title matches above partial matches**
- self-optimize continues training on bootstrap replay plus verified lessons, with a low learning rate; new weights are kept only if held-out loss does not get worse

## Tests

```bash
python -m pytest adam/tests -q
python adam/scripts/smoke_e2e.py
```

Unit tests use HTML fixtures. Live tests fetch Grokipedia when the network is available and skip if the site cannot be reached.

## Compatibility

- Existing launchers and packages are unchanged.
- Lesson coordinates use the same S2 cube-face cells as `helium/amem/sphere.amni`.
- Generated `adam/data/`, `adam/runs/`, `*.npy`, and `*.pt` stay out of git.
