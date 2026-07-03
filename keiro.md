# Keiro — Full Reference

> **Status:** v2, public beta. Paid tiers get **50% off** during beta. Enterprise
> gets custom pricing.
>
> **Base URL:** `https://kierolabs.space/api`  (override per request / per client)
>
> **Dashboard / API keys:** <https://kierolabs.space> → API Keys

Keiro is a web-data API: always-fresh multi-engine search, full-page content
extraction, structured data extraction, and async batch jobs — from a single
Bearer-authenticated endpoint family. Optional inline vector embeddings turn
one search call into a ready-to-upsert RAG ingestion step.

This is the reference for the **whole tool**. For wiring it into Mage
pipelines specifically, see **[docs.md](docs.md)** and the
**[Keiro × Mage README](README.md)**.

---

## Table of contents

- [Authentication](#authentication)
- [Quickstart](#quickstart)
- [Endpoints](#endpoints)
  - [Fast — `/v2/search/fast`](#fast--v2searchfast)
  - [Search + Content — `/v2/search/content`](#search--content--v2searchcontent)
  - [Data — `/v2/data`](#data--v2data)
  - [Batch — `/v2/search/batch`](#batch--v2searchbatch)
- [Credits & pricing](#credits--pricing)
- [Rate limits](#rate-limits)
- [Error codes](#error-codes)
- [Best practices](#best-practices)
- [RAG: embeddings → vector store](#rag-embeddings--vector-store)
- [Batch workflow](#batch-workflow)
- [MCP option](#mcp-option)
- [SDK & Mage integration](#sdk--mage-integration)

---

## Authentication

The **v2 API uses only the `Authorization: Bearer` header.** Do not put the key
in the request body (that's the v1 pattern — don't mix them).

```http
Authorization: Bearer keiro_your_api_key_here
Content-Type: application/json
```

Two token types:

| Type | Format | Obtained from | Expires? |
|------|--------|---------------|----------|
| API Key | opaque, starts with `keiro_` | Keiro dashboard → API Keys | No (rotate manually) |
| JWT | `eyJ...` | OAuth login (Google / GitHub) | Yes (`iat`/`exp` claims) |

For server/pipeline use, **use an API key.** Store it in an env var
(`KEIRO_API_KEY`), never hardcode it.

```bash
export KEIRO_API_KEY=keiro_...
```

---

## Quickstart

**cURL**
```bash
curl -X POST https://kierolabs.space/api/v2/search/fast \
  -H "Authorization: Bearer $KEIRO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query": "latest AI developments", "maxResults": 5}'
```

**Python**
```python
import requests
r = requests.post(
    "https://kierolabs.space/api/v2/search/fast",
    headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"},
    json={"query": "latest AI developments", "maxResults": 5},
)
print(r.json())
```

**JavaScript**
```javascript
const r = await fetch("https://kierolabs.space/api/v2/search/fast", {
  method: "POST",
  headers: { Authorization: `Bearer ${KEY}`, "Content-Type": "application/json" },
  body: JSON.stringify({ query: "latest AI developments", maxResults: 5 }),
});
const data = await r.json();
```

Every response includes `creditsRemaining` so you can track spend inline.

---

## Endpoints

| Endpoint | Path | Method | Credits¹ | Latency |
|----------|------|--------|----------|---------|
| Fast | `/v2/search/fast` | POST | 1 (0.5) | ~1 s |
| Search + Content | `/v2/search/content` | POST | 3 (1.5) | ~3 s |
| Data | `/v2/data` | POST | 2 (1) | ~2 s |
| Batch | `/v2/search/batch` | POST | 1/req (0.5) | async |

¹ Full price; parenthesized = **paid-tier beta price (50% off)**. See
[Credits & pricing](#credits--pricing).

---

### Fast — `/v2/search/fast`

Always-fresh multi-engine search backed by Keiro's own proxy network. First
result wins. Built to stay reliable under load and return results in ~1 s.

**Parameters**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `query` | string | ✅ | — | Search query, 1–500 chars |
| `maxResults` | int | — | 20 | Results to return (max 50) |
| `mode` | string | — | `"ai"` | Extraction depth: `ai` \| `deep` \| `medium` \| `light` |
| `noCache` | bool | — | `false` | Bypass cache for fresh results |
| `includeMedia` | bool | — | `false` | Include rich media (images) |

**Request**
```json
{ "query": "rust async runtime comparison", "maxResults": 10, "mode": "ai" }
```

**Response** — list of results:
```json
{
  "results": [
    { "title": "...", "url": "...", "snippet": "...", "position": 1, "score": 0.97 }
  ],
  "creditsRemaining": 9990
}
```

---

### Search + Content — `/v2/search/content`

Searches the web **and** pulls clean page text from the top results in one
call. Ideal for RAG, summarization, and research agents.

**Parameters**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `query` | string | ✅ | — | Search query, 1–500 chars |
| `maxResults` | int | — | 3 | Pages to scrape (max 5) |
| `mode` | string | — | `"ai"` | `ai` \| `deep` \| `medium` \| `light` |
| `noCache` | bool | — | `false` | Bypass cache |
| `includeMedia` | bool | — | `false` | Include rich media |
| `embeddings.enabled` | bool | — | `false` | Generate vector embeddings per chunk |
| `embeddings.dimensions` | int | — | 768 | Matryoshka truncation: 384 \| 512 \| 768 \| 1024 |
| `embeddings.chunkSize` | int | — | 500 | Chars per chunk (100–2000) |

**Request** (RAG ingestion in one call):
```json
{
  "query": "vector databases comparison 2026",
  "maxResults": 3,
  "embeddings": { "enabled": true, "dimensions": 768, "chunkSize": 500 }
}
```

**Response** — per result: clean `markdown` + TLDR / tags / entities, and (if
requested) chunk embeddings. See [RAG](#rag-embeddings--vector-store).

---

### Data — `/v2/data`

Structured data extraction from any URL(s). Returns clean, parsed content for
RAG, data pipelines, and agent workflows. (Not available on the Free tier.)

**Parameters**

| Name | Type | Required | Description |
|------|------|----------|-------------|
| `url` | string | one of | Single URL to extract |
| `urls` | array | one of | Array of URLs to extract |
| `query` | string | — | Search query (alternative to `url`/`urls`) |

Provide `url`, `urls`, **or** `query`.

**Request**
```json
{ "urls": ["https://example.com/a", "https://example.com/b"] }
```

---

### Batch — `/v2/search/batch`

Submit up to **10,000 queries** in one job. Processed in the background on
Keiro infrastructure with automatic retries. Poll the returned `id` for
results. **Jobs expire after 1 hour.** (Not available on Free.)

**Parameters**

| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| `queries` | array | ✅ | — | 1–10,000 queries; each 1–500 chars |
| `maxResults` | int | — | 10 | Results per query (max 50) |

**Submit** → `POST /v2/search/batch`
```json
{ "queries": ["q1", "q2", "q3"], "maxResults": 10 }
```
Returns `{ "id": "job_..." }`. Costs 1 credit per query.

**Poll** → `GET /v2/search/batch/:id`
```bash
curl -H "Authorization: Bearer $KEIRO_API_KEY" \
  https://kierolabs.space/api/v2/search/batch/job_abc123
```
Poll until status is `completed` (or `failed`). Polling is free. See
[Batch workflow](#batch-workflow).

---

## Credits & pricing

Credit cost per request. **Paid tiers get 50% off during beta.**

| Endpoint | Free | Starter / Pro / Startup | Enterprise |
|----------|------|--------------------------|------------|
| Fast | 1 | 0.5 | 0.5 |
| Search + Content | 3 | 1.5 | 1.5 |
| Data | 2 | 1 | 1 |
| Batch (per query) | 1 | 0.5 | 0.5 |

**Tiers** (by credit balance / plan):

| Tier | Min credits | Notes |
|------|-------------|-------|
| Free | 0 | Fast + Search+Content only; Data & Batch gated |
| Starter | 1,000 | All endpoints |
| Pro | 15,000 | All endpoints |
| Startup | 50,000 | All endpoints |
| Enterprise | custom | Custom pricing & limits |

`creditsRemaining` is returned in every response.

---

## Rate limits

Per-minute unless noted. Batch **submit** is per-hour; batch **poll** is
per-minute.

| Endpoint | Free | Starter | Pro | Startup | Enterprise |
|----------|------|---------|-----|---------|------------|
| Fast | 10/min | 50/min | 150/min | 300/min | 1000/min |
| Search + Content | 5/min | 25/min | 75/min | 150/min | 500/min |
| Data | gated | 10/min | 20/min | 40/min | 120/min |
| Batch submit | gated | 5/hr | 12/hr | 25/hr | 200/hr |
| Batch poll | gated | 50/min | 125/min | 250/min | 1000/min |

`null` / gated = endpoint not available on that tier. Recommended pace is
roughly `limit / 60` req/sec.

---

## Error codes

| Status | Code | Meaning |
|--------|------|---------|
| 401 | `MISSING_AUTH` | Missing `Authorization: Bearer` header |
| 401 | `INVALID_API_KEY` | Invalid API key |
| 401 | `INVALID_TOKEN` | Invalid or expired JWT |

On 401, check the key is enabled in the dashboard and that you're sending the
v2 `Bearer` header (not a v1 body `apiKey`).

---

## Best practices

- Always use HTTPS — never send keys over plain HTTP.
- Store the key in `KEIRO_API_KEY`; never hardcode (the bundled `.env.keiro.example`
  and `start_mage.sh` follow this).
- Rotate keys from the dashboard regularly.
- `keiro_` keys are opaque and don't expire; JWTs do (`exp` claim).
- Prefer `mode: "ai"` (default) for general use; `light`/`medium` for speed,
  `deep` for max extraction.
- Use `noCache: true` only when you must have fresh results — it's slower.
- For bulk work, use **Batch** (1 credit/query, async) instead of looping Fast.

---

## RAG: embeddings → vector store

`POST /v2/search/content` with `embeddings.enabled: true` returns
`baai/bge-m3` vectors per content chunk, Matryoshka-truncatable to
384 / 512 / 768 / 1024 dims. One call = search + scrape + embed. No separate
embedding call, no local model.

```python
import requests
r = requests.post(
    "https://kierolabs.space/api/v2/search/content",
    headers={"Authorization": f"Bearer {KEY}"},
    json={"query": "llm evaluation metrics", "maxResults": 3,
          "embeddings": {"enabled": True, "dimensions": 768, "chunkSize": 500}},
)
# flatten chunks → (url, title, chunk_index, embedding) and upsert into
# Qdrant / Chroma / Weaviate.
```

In the Mage client, `Keiro.chunks_df(resp)` does the flattening to a DataFrame
for you — see [docs.md](docs.md).

---

## Batch workflow

```python
import requests, time
H = {"Authorization": f"Bearer {KEY}"}

# 1. submit
job = requests.post("https://kierolabs.space/api/v2/search/batch",
                    headers=H, json={"queries": ["q1", "q2", "q3"]}).json()
job_id = job["id"]

# 2. poll (free) until done
while True:
    res = requests.get(f"https://kierolabs.space/api/v2/search/batch/{job_id}",
                       headers=H).json()
    if res["status"] in ("completed", "failed"):
        break
    time.sleep(5)

print(res)   # results per query
```

Jobs expire after 1 hour. Polling is free; submit is 1 credit/query.

---

## MCP option

Prefer tool-calling over REST? Keiro exposes a **Streamable-HTTP MCP server**
at `https://kierolabs.space/mcp/api` (same Bearer key) with 12 tools:

- `web_search`, `web_research`, `extract_url`, `answer`
- 8 free discovery tools

Use it from an LLM-agent block / MCP-compatible client instead of calling REST
directly.

---

## SDK & Mage integration

A tiny Python client (`keiro_mage.py`) wraps all four endpoints and mirrors
Mage's `X.with_config(ConfigFileLoader(...))` IO-source convention. It's
shipped in this repo under `keiro-integration/` and used by the bundled
`keiro_app/`.

- Mage pipeline usage → **[docs.md](docs.md)**
- One-command install → **[README.md](README.md#quickstart--one-command)**
- Self-check (no network/deps): `python keiro-integration/keiro_mage.py check`
- Live smoke test (1 credit): `KEIRO_API_KEY=keiro_... python keiro-integration/keiro_mage.py "latest AI news"`

---

*Generated against Keiro v2 (public beta). Endpoint paths, credit costs, and
rate limits reflect the v2 API as documented by the Keiro API reference.*