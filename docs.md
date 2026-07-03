# Keiro × Mage — Integration Documentation

Wire [Keiro](https://kierolabs.space) web search, scraping, extraction, Q&A,
agentic research, and async batch jobs into [Mage AI](https://github.com/mage-ai/mage-ai)
pipelines — with optional inline vector embeddings for RAG.

This documents the integration in `keiro-mage/`. A live, runnable instance lives
in `keiro_app/`; a portable copy of the integration layer lives in
`keiro-integration/`. The two are kept in sync (verified identical — see
[Audit](#audit)).

---

## Table of contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [File map](#file-map)
4. [Install & run](#install--run)
5. [Configure the Keiro key](#configure-the-keiro-key)
6. [The `Keiro` client](#the-keiro-client)
7. [Keiro block templates (the "Keiro" category)](#keiro-block-templates-the-keiro-category)
8. [Example pipeline: `keiro_ai_intel`](#example-pipeline-keiro_ai_intel)
9. [Credits & rate limits](#credits--rate-limits)
10. [Mage-specific gotchas](#mage-specific-gotchas)
11. [Limitations](#limitations)
12. [Troubleshooting](#troubleshooting)
13. [Audit](#audit)

---

## Overview

Keiro exposes a v2 REST API at `https://kierolabs.space/api` (Bearer auth) plus a
Streamable-HTTP MCP server at `https://kierolabs.space/mcp/api`. This integration
uses the REST API from inside Mage pipeline blocks — the idiomatic fit, since
Mage blocks are plain Python functions decorated with `@data_loader` /
`@transformer` / `@data_exporter`.

Search endpoints return pandas DataFrames so they drop straight into a Mage DAG.
Extract / answer / agentic / batch return dicts (structured, sometimes bulky —
embeddings live here).

## Architecture

```
Mage pipeline block (@data_loader / @transformer / @data_exporter)
        │
        │  from keiro_mage import Keiro
        ▼
   Keiro.with_config(ConfigFileLoader(io_config.yaml, 'default'))
        │  reads keiro.api_key (env_var KEIRO_API_KEY)
        ▼
   HTTPS POST https://kierolabs.space/api/v2/...   (Authorization: Bearer keiro_…)
        │
        ▼
   DataFrame (search) | dict (extract/answer/agentic/batch)
```

- **Client** (`keiro_mage.py`): thin sync wrapper over `requests`, mirrors Mage's
  `X.with_config(ConfigFileLoader(...))` IO-source convention (same shape as
  `Airtable`, `Qdrant`). One 429 retry honoring `Retry-After`; typed `KeiroError`.
- **Blocks**: Mage block files that call the client.
- **Templates**: custom block templates that register a "Keiro" category in
  Mage's Add Block menu.
- **Pipeline**: a ready DAG chaining loader → enrich → synthesize → export.

## File map

### `keiro-integration/` (portable integration layer)

| Path | Purpose |
|------|---------|
| `keiro_mage.py` | The `Keiro` client (all 6 v2 endpoints). Self-check: `python keiro_mage.py check`. |
| `keiro_search_loader.py` | Standalone `@data_loader` block: fast search → DataFrame. |
| `keiro_content_rag_loader.py` | Standalone `@data_loader` block: search + content + embeddings → chunks. |
| `custom_templates/blocks/*/` | 6 Keiro block templates (metadata.yaml + code) for the Add Block menu. |
| `keiro_ai_intel_pipeline/metadata.yaml` | The example pipeline DAG definition. |
| `example_pipeline_blocks/*.py` | The 4 block files used by the example pipeline. |
| `README.md` | Quick-start. |

### `keiro_app/` (live Mage project)

| Path | Purpose |
|------|---------|
| `keiro_mage.py` | Client at repo root (Mage puts repo root on `sys.path` so blocks can `from keiro_mage import Keiro`). |
| `data_loaders/keiro_*.py` | Loader blocks (`keiro_trending`, `keiro_search`, `keiro_content_rag`). |
| `transformers/keiro_*.py` | Transformer blocks (`keiro_enrich`, `keiro_synthesize`). |
| `data_exporters/keiro_export_intel.py` | Exporter block. |
| `custom_templates/blocks/` | The 6 Keiro block templates (live). |
| `pipelines/keiro_ai_intel/metadata.yaml` | The example pipeline (live). |
| `io_config.yaml` | Has a `keiro:` block reading `env_var('KEIRO_API_KEY')`. |
| `keiro_intel_output/` | Pipeline output: `ai_intel.csv` + `briefing.md`. |

### Root

| Path | Purpose |
|------|---------|
| `.env.keiro.example` | Env template (`KEIRO_API_KEY`, optional `KEIRO_BASE_URL`). |
| `start_mage.sh` | One-command start: activates venv, sets `KEIRO_API_KEY`, starts Mage on :6789. |
| `docs.md` | This file. |

## Install & run

### Prerequisites

- Python 3.12 (tested). Mage 0.9.79.
- A Keiro API key (`keiro_…`) from the Keiro dashboard at `https://kierolabs.space`
  (open in a browser — it's a JS SPA; `/signup` etc. 404 over curl).

### Install (one-time)

```bash
cd keiro-mage
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install mage-ai
# mage-ai's published wheel lets pip pick incompatible versions; pin to its
# own requirements.txt range (pandas>=2.1,<3, Jinja2>=3.1.6):
pip install "pandas>=2.1,<3" "Jinja2>=3.1.6"
```

> If you skip the pin, Mage crashes on import with
> `ImportError: Pandas requires version '3.1.5' or newer of 'jinja2'`.
> See [Mage-specific gotchas](#mage-specific-gotchas).

### Run

```bash
./start_mage.sh        # or: source .venv/bin/activate && mage start keiro_app --host 0.0.0.0 --port 6789
```

UI: **http://localhost:6789**.

## Mage authentication — read this

Mage 0.9.79 ships with **user authentication enabled by default**
(`REQUIRE_USER_AUTHENTICATION` defaults to `True`). On first startup it
auto-creates a default owner account:

| Field | Value |
|-------|-------|
| Email | `admin@admin.com` |
| Password | `admin` |
| Username | `admin` |

Sign in at `/sign-in` with those. There is **no signup page** — Mage has no
self-signup; `/sign-up` returns 404. The owner account is the only one.

> **Do not set `REQUIRE_USER_AUTHENTICATION=False`.** It skips owner-user
> creation, `/api/users/me` returns "no user", and the SPA traps you in a
> `/sign-in` redirect loop. Leave auth on. The owner account persists in the
> SQLite DB at `mage_ai/orchestration/db/mage-ai.db`.
>
> Override the default owner creds with `DEFAULT_OWNER_EMAIL` /
> `DEFAULT_OWNER_PASSWORD` / `DEFAULT_OWNER_USERNAME` env vars **before the first
> run** (they're read once at user creation).

## Configure the Keiro key

Pick one:

1. **io_config.yaml** (Mage-native, recommended) — add to `keiro_app/io_config.yaml`:
   ```yaml
   keiro:
     api_key: "{{ env_var('KEIRO_API_KEY') }}"
     # base_url: https://kierolabs.space/api   # optional override
   ```
   Then `Keiro.with_config(ConfigFileLoader(config_path, 'default'))` reads it.
   `start_mage.sh` exports `KEIRO_API_KEY` into the server process, so this just
   works.

2. **Env var only** — `export KEIRO_API_KEY=keiro_…` and use `Keiro.from_env()`.

3. **Hardcode** — put `api_key: keiro_…` directly in `io_config.yaml` (avoid in
   shared repos).

Copy `.env.keiro.example` → `.env.keiro` for reference.

> ⚠️ `start_mage.sh` ships with a real key as the default fallback
> (`KEIRO_API_KEY="${KEIRO_API_KEY:-keiro_…}"`). Remove/rotate it before sharing
> the repo publicly.

## The `Keiro` client

`from keiro_mage import Keiro`

| Method | Endpoint | Credits | Returns |
|--------|----------|---------|---------|
| `Keiro.with_config(config)` | — | — | constructor from Mage `ConfigFileLoader` dict |
| `Keiro.from_env()` | — | — | constructor from `KEIRO_API_KEY` |
| `fast_search(query, max_results=20, country=None)` | POST /v2/search/fast | 1 | DataFrame: title, url, snippet, position, score |
| `search_content(query, max_results=3, mode='medium', objective=None, country=None, max_chars_source=7000, max_chars_total=30000, embeddings=False, dimensions=768, chunk_size=1500)` | POST /v2/search/content | 3 | dict: results with `content`, `tldr`, `tags`, `entities` (+ `embeddings.chunks` if enabled) |
| `extract(url, mode='medium', objective=None, json_schema=None, expand_content=False, max_chars=10000)` | POST /v2/extract | 3 | dict: markdown / structured JSON |
| `answer(query, top_n=5, stream=False)` | POST /v2/answer | 5 | dict: `{answer, sources, stats}` (unwrapped from `data`) |
| `agentic(query, stream=False, enable_charts=False)` | POST /v2/agentic | 20 | dict: `{summary, detailed_answer, sources, charts}` (unwrapped from `data`) |
| `batch_submit(queries)` | POST /v2/batch | 1/req | `{id, status, createdAt}` |
| `batch_status(job_id)` | GET /v2/batch/:id | free | status dict |
| `batch_wait(job_id, timeout=3600, interval=10)` | polls GET | free | terminal status dict |
| `Keiro.content_df(resp)` | — | — | DataFrame: one row per page (title, url, tldr, tags, content, word_count) |
| `Keiro.chunks_df(resp)` | — | — | DataFrame: one row per embedded chunk (url, title, chunk_index, chunk_size, embedding) — for vector-store upsert |

Notes:
- `answer` / `agentic` unwrap the server's `data` envelope automatically.
- Embeddings: `baai/bge-m3`, Matryoshka-truncatable to 384/512/768/1024 dims.
  `chunks_df()` flattens them for Qdrant/Chroma/Weaviate upsert — no local model,
  no second API call.
- Errors raise `KeiroError(code, message, status)`.

Self-check (no network, no key, no deps):
```bash
python keiro-integration/keiro_mage.py check
```

## Keiro block templates (the "Keiro" category)

Place `custom_templates/blocks/*` into your Mage repo's `custom_templates/blocks/`.
Mage scans that directory fresh on each Add-Block request (no restart needed), so
they appear as a **Keiro** category in the **Add Block** menu — teal-colored,
named, described. Each reads the key from `io_config.yaml` and takes runtime vars.

| Template | Block type | Endpoint | Credits | Runtime vars |
|----------|-----------|----------|---------|--------------|
| Keiro Fast Search | data_loader | /v2/search/fast | 1 | `query`, `max_results` |
| Keiro Search + Content (RAG) | data_loader | /v2/search/content | 3 | `query`, `max_results`, `mode`, `objective`, `embeddings`, `dimensions` |
| Keiro Extract | transformer | /v2/extract | 3 | `url` (or upstream `url` column), `mode`, `objective`, `json_schema` |
| Keiro Answer | transformer | /v2/answer | 5 | `query`, `top_n` |
| Keiro Agentic Research | transformer | /v2/agentic | 20 | `query`, `enable_charts` |
| Keiro Export | data_exporter | — | 0 | — (writes CSV/JSON/briefing.md) |

Each template = a directory `custom_templates/blocks/<uuid>/` containing
`metadata.yaml` (`block_type`, `color: teal`, `description`, `language: python`,
`name`, `tags`) + `<uuid>.py` (the block code).

## Example pipeline: `keiro_ai_intel`

A 4-stage live AI-intelligence pipeline, all nodes teal:

```
keiro_trending ──▶ keiro_enrich ──▶ keiro_synthesize ──▶ keiro_export_intel
 data_loader       transformer       transformer          data_exporter
 fast search       search+content    answer               CSV + briefing.md
 (1 credit)        (3 credits)       (5 credits)          (free)
```

- **`keiro_trending`** — Keiro fast search, 5 results → DataFrame.
- **`keiro_enrich`** — Keiro search+content: full markdown + TLDR/tags/entities, merged by URL.
- **`keiro_synthesize`** — Keiro answer: an executive briefing, attached to every row.
- **`keiro_export_intel`** — writes `keiro_intel_output/ai_intel.csv` + `briefing.md`.

~9 credits/run. Change the topic by setting `query` in the pipeline's run-time
variables. Verified end-to-end against live Keiro: returns 5 enriched rows
(IBM, Google, ScienceDaily…) + a cited executive briefing.

To install in a fresh Mage project: copy the 4 block files into
`data_loaders/`/`transformers/`/`data_exporters/`, and `metadata.yaml` into
`pipelines/keiro_ai_intel/`, then open the pipeline in the UI and Run.

## Credits & rate limits

| Endpoint | Credits (Free) | Credits (Paid) |
|----------|---------------|----------------|
| Fast | 1 | 0.5 |
| Search+Content | 3 | 1.5 |
| Extract | 3 | 3 |
| Answer | 5 | 5 |
| Agentic | 20 | 20 |
| Batch | 1/req | 0.5/req |

Paid plans: 50% off Fast, Search+Content, Batch (Answer/Agentic/Extract full price).
Every response includes `creditsRemaining` (and `creditsCharged` / `credits_used`).

Rate limits (per minute): Free — Fast 10, Content 5, Extract 5, Answer 5, Agentic 2.
Starter/Pro/Startup scale up. On 429, the response carries a `Retry-After` header;
the client retries once. Self-throttle to the recommended steady-state pace.

## Mage-specific gotchas

1. **Version conflict on install.** The `mage-ai` 0.9.79 wheel lets pip resolve
   `pandas 3.x` + `jinja2 3.1.3`, which crash on import. Pin to Mage's own
   `requirements.txt` range: `pip install "pandas>=2.1,<3" "Jinja2>=3.1.6"`.
   (pip will warn `mage-ai 0.9.79 requires Jinja2==3.1.3` — ignore it; 3.1.6 works.)

2. **Authentication is on by default.** Sign in with `admin@admin.com` / `admin`.
   Do **not** disable `REQUIRE_USER_AUTHENTICATION` (causes a sign-in loop — no
   owner user gets created). See [Mage authentication](#mage-authentication--read-this).

3. **No signup page.** Mage has no self-signup. The auto-created owner is the
   only account unless you add users via OAuth or the admin UI.

4. **Custom templates dir is `custom_templates/`, not `custom/`.** `mage init`
   scaffolds an empty `custom/` dir, but Mage reads block templates from
   `custom_templates/blocks/`. (Override via the `CUSTOM_TEMPLATES_DIRECTORY`
   env var.) Verified: `get_templates('blocks')` resolves to
   `<repo>/custom_templates/blocks/`.

5. **Blocks import the client from the repo root.** Mage puts the project repo
   on `sys.path`, so `keiro_mage.py` lives at `keiro_app/keiro_mage.py` and blocks
   do `from keiro_mage import Keiro`.

6. **Block color palette is fixed at 6.** blue, grey, pink, purple, teal, yellow.
   Keiro blocks use **teal**. No custom hex.

## Limitations

- **No per-node logo in vanilla Mage.** Mage renders a fixed icon per block
  *type*; the only per-block visual is a `color` from the fixed 6-color palette.
  A true Keiro-logo-on-node requires forking Mage's React frontend (breaks on
  upgrades; needs a logo asset). The branded experience in stock Mage = teal
  color + the named "Keiro" category in Add Block.
- **No Keiro logo asset is bundled.** The `kierolabs.space` logo is a hashed
  JS-SPA asset, not fetchable at `/favicon.ico` / `/logo.svg` (all 404). Provide
  a logo file if you want the frontend-fork option.
- **SSE streaming not parsed** for `answer` / `agentic`. The client returns the
  non-streamed dict. Add an SSE iterator if you need streamed tokens.
- **Batch is async.** `batch_submit` returns a job id; poll with `batch_status`
  or block with `batch_wait`. Jobs expire after 1 hour; polling is free.
- **Agentic is expensive and slow (~10s, 20 credits).** Use for one-off deep
  research, not per-row in a transformer.

## Troubleshooting

| Symptom | Cause / Fix |
|---------|-------------|
| `ImportError: Pandas requires version '3.1.5' or newer of 'jinja2'` | Re-pin: `pip install "pandas>=2.1,<3" "Jinja2>=3.1.6"` |
| Stuck on `/sign-in` in a loop | You set `REQUIRE_USER_AUTHENTICATION=False`. Remove it, restart, sign in with `admin@admin.com`/`admin`. Hard-refresh browser (`Ctrl+Shift+R`) to clear cached SPA. |
| `KeiroError: [401] invalid_api_key` | `KEIRO_API_KEY` not set / wrong. Set it in the server env (restart) or hardcode under `keiro:` in `io_config.yaml`. |
| `KeiroError: [402] insufficient_credits` | Top up at the Keiro dashboard. |
| `KeiroError: [429] rate_limit_exceeded` | Slow down; the client already retries once on `Retry-After`. |
| Block can't `from keiro_mage import Keiro` | `keiro_mage.py` must be at the Mage repo root (`keiro_app/`), not inside a subdir. |
| Keiro blocks don't appear in Add Block | Templates must be in `custom_templates/blocks/<uuid>/` with `metadata.yaml` + `<uuid>.py`. Refresh the UI. |
| `answer`/`agentic` returned empty | Fixed in client (unwraps `data` envelope). If you forked an older `keiro_mage.py`, re-sync from `keiro-integration/keiro_mage.py`. |

## Audit

Final audit (2026-07-02), all green:

- ✅ Client self-check passes (`python keiro_mage.py check`).
- ✅ Canonical package complete (22 files under `keiro-integration/`).
- ✅ Live Mage project fully populated (blocks, 6 templates, pipeline, client, io_config).
- ✅ Canonical vs live client: byte-identical (no drift).
- ✅ All 6 templates load via Mage's `CustomBlockTemplate` loader with code, all teal.
- ✅ Pipeline DAG: 4 blocks, teal, correct upstream/downstream wiring.
- ✅ Canonical pipeline `metadata.yaml` carries 4 `color: teal` entries.
- ✅ All 4 example block files: canonical vs live byte-identical.
- ✅ All 6 templates: canonical vs live byte-identical.
- ✅ `start_mage.sh`: auth left on (no `REQUIRE_USER_AUTHENTICATION=False`), `KEIRO_API_KEY` set, admin creds documented.
- ✅ Mage server responding (HTTP 200 on :6789).
- ✅ End-to-end live run: 5 enriched rows + 3.8 KB cited briefing exported to `keiro_intel_output/`.