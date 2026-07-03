# Keiro × Mage

> ### One command — download + setup
> ```bash
> curl -fsSL https://raw.githubusercontent.com/Keirolabs-API/Keiro-mage/main/install.sh | bash
> ```
> Lays out a runnable Mage project wired with the Keiro blocks, creates a venv,
> installs Mage, and writes your key to `.env.keiro`. Then `cd keiro-mage-app && ./start.sh`.

Wire [Keiro](https://kierolabs.space) web search, scraping, extraction, Q&A,
agentic research, and batch jobs into [Mage](https://github.com/mage-ai/mage-ai)
pipelines. Optional inline vector embeddings make one block a full RAG
ingestion step.

> **Docs:** [Keiro full reference](keiro.md) · [Mage integration guide](docs.md)

## Quickstart — one command

```bash
curl -fsSL https://raw.githubusercontent.com/Keirolabs-API/Keiro-mage/main/install.sh | bash
```

That clones this repo, lays out a runnable Mage project (the bundled
`keiro_app`) wired with the Keiro blocks, creates a venv, installs Mage, and
writes your Keiro key to `.env.keiro`. When it finishes:

```bash
cd keiro-mage-app
./start.sh
# UI: http://localhost:6789  (first-run sign-in: admin@admin.com / admin)
```

Get a Keiro API key (starts with `keiro_`) at <https://kierolabs.space> → API
Keys. Prefer not to paste it into the prompt? Pre-export it:

```bash
KEIRO_API_KEY=keiro_... curl -fsSL https://raw.githubusercontent.com/Keirolabs-API/Keiro-mage/main/install.sh | bash
```

Full setup, config, and usage details: **[docs.md](docs.md)**.

## Repo layout

- `install.sh` — one-command install + setup (above).
- `keiro-integration/` — portable integration layer: the `keiro_mage.py`
  client, drop-in `@data_loader` blocks, Mage **custom block templates** (the
  teal "Keiro" category), and the example `keiro_ai_intel` pipeline.
- `keiro_app/` — a live, runnable Mage project wired with the Keiro blocks
  (loaders / transformers / exporters + `io_config.yaml`).
- `docs.md` — full integration documentation.
- `.env.keiro.example` — env template (copy to `.env.keiro`, set your key).
- `start_mage.sh` — convenience launcher for the bundled `keiro_app`.

## Endpoints

| Endpoint | Method | Credits | Returns |
|----------|--------|---------|---------|
| Fast search | `Keiro.fast_search` | 1 | DataFrame (title, url, snippet, position, score) |
| Search + Content | `Keiro.search_content` | 3 | dict: markdown + TLDR/tags/entities (+ embeddings) |
| Extract | `Keiro.extract` | 3 | dict: clean markdown / structured JSON from one URL |
| Answer | `Keiro.answer` | 5 | dict: synthesized answer + cited sources |
| Agentic | `Keiro.agentic` | 20 | dict: multi-step research, sources, charts |
| Batch | `Keiro.batch_submit` / `batch_status` / `batch_wait` | 1/req | async up to 75 queries |

Paid plans get 50% off Fast, Search+Content, and Batch. Credits left are in
every response (`creditsRemaining`).

## Install into an existing Mage project

No setup script needed — copy the pieces in:

```bash
# client on the repo root (Mage puts the repo root on sys.path)
curl -fsSL https://raw.githubusercontent.com/Keirolabs-API/Keiro-mage/main/keiro-integration/keiro_mage.py -o keiro_mage.py

# Keiro block templates → appear as a teal "Keiro" category in Add Block
git clone --depth 1 https://github.com/Keirolabs-API/Keiro-mage.git /tmp/km
cp -r /tmp/keiro-mage/keiro-integration/custom_templates/blocks/keiro_* custom_templates/blocks/
cp /tmp/keiro-mage/.env.keiro.example .env.keiro.example
```

`requests` and `pandas` already ship with Mage, so no extra deps.

## Configure the key

Pick one:

1. **io_config.yaml** (Mage-native, recommended) — add to your repo's
   `io_config.yaml`:
   ```yaml
   keiro:
     api_key: keiro_...
     # base_url: https://kierolabs.space/api   # optional override
   ```
   Then `Keiro.with_config(ConfigFileLoader(config_path, 'default'))` reads it.

2. **Env var** — `export KEIRO_API_KEY=keiro_...` in the Mage runner, then
   `Keiro.from_env()`. The bundled `start_mage.sh` auto-loads `.env.keiro`.

## Use in a block

```python
# data_loader block
from mage_ai.io.config import ConfigFileLoader
from os import path
from mage_ai.settings.repo import get_repo_path
from keiro_mage import Keiro

@data_loader
def load_news(*args, **kwargs):
    cfg = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    return Keiro.with_config(cfg).fast_search(kwargs.get('query', 'latest AI news'))
```

Or just copy `keiro_search_loader.py` / `keiro_content_rag_loader.py` into a
Mage data_loader block and edit the defaults.

## RAG: embeddings → vector store

`search_content(..., embeddings=True)` returns `baai/bge-m3` vectors per chunk
(Matryoshka-truncatable to 384/512/768/1024 dims). `Keiro.chunks_df(resp)`
flattens them to `url, title, chunk_index, embedding` — pipe that DataFrame
into Mage's existing Qdrant/Chroma/Weaviate export blocks. No separate
embedding call, no local model.

```python
resp = client.search_content(query, max_results=3, embeddings=True, dimensions=768)
chunks = Keiro.chunks_df(resp)   # → hand to a Qdrant/Chroma data_export block
```

## Batch (async, up to 75 queries)

```python
job = client.batch_submit(["q1", "q2", ...])     # 1 credit/req
result = client.batch_wait(job["id"])             # polls until completed/failed
```

Jobs expire after 1 hour; polling is free.

## MCP option

Prefer tool-calling over REST? Keiro also exposes a Streamable-HTTP MCP server
at `https://kierolabs.space/mcp/api` (same Bearer key) with 12 tools
(`web_search`, `web_research`, `extract_url`, `answer`, + 8 free discovery
tools). Use it from an LLM-agent block instead of calling REST directly.

## Verify the client without network or deps

```bash
python keiro-integration/keiro_mage.py check   # self-check: auth + flatteners
```

Live smoke test (costs 1 credit):

```bash
KEIRO_API_KEY=keiro_... python keiro-integration/keiro_mage.py "latest AI news"
```

## Mage custom block templates — the "Keiro" category

Drop `custom_templates/blocks/*` into your Mage repo's `custom_templates/blocks/`
directory. They then appear as a **Keiro** category in the **Add Block** menu —
teal-colored, named, described. All read the key from `io_config.yaml`'s
`keiro:` block via runtime vars.

| Template | Block type | Keiro endpoint | Credits |
|----------|-----------|----------------|---------|
| Keiro Fast Search | data_loader | /v2/search/fast | 1 |
| Keiro Search + Content (RAG) | data_loader | /v2/search/content (+ optional embeddings) | 3 |
| Keiro Extract | transformer | /v2/extract | 3 |
| Keiro Answer | transformer | /v2/answer | 5 |
| Keiro Agentic Research | transformer | /v2/agentic | 20 |
| Keiro Export | data_exporter | — (writes CSV/JSON/briefing.md) | 0 |

> **Logos:** vanilla Mage renders a fixed icon per block *type* and only exposes
> a fixed 6-color palette (we use **teal**). It does not support custom per-node
> logos — that needs a frontend fork. The teal color + named "Keiro" category is
> the branded-node experience in stock Mage.

## Example pipeline: `keiro_ai_intel`

A 4-stage live AI-intelligence pipeline (in `keiro_ai_intel_pipeline/` +
`example_pipeline_blocks/`), all nodes teal:

1. `keiro_trending` (loader) → Keiro fast search, 5 results
2. `keiro_enrich` (transformer) → Keiro search+content: markdown + TLDR/tags/entities
3. `keiro_synthesize` (transformer) → Keiro answer: executive briefing
4. `keiro_export_intel` (exporter) → `keiro_intel_output/ai_intel.csv` + `briefing.md`

Copy the block files into `data_loaders/`/`transformers/`/`data_exporters/` and
the `metadata.yaml` into `pipelines/keiro_ai_intel/`, then run. ~9 credits/run.
Verified end-to-end against live Keiro (returns 5 enriched rows + a cited
executive briefing).

