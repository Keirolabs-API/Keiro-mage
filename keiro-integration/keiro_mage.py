"""Keiro v2 client for Mage pipelines.

Keiro (https://kierolabs.space) gives your Mage blocks web search, full-page
scrape + markdown, URL extraction, Q&A, an autonomous research agent, and
async batch jobs — with optional vector embeddings for RAG.

This module mirrors Mage's IO-source convention (`Airtable.with_config(...)`,
`Qdrant.with_config(...)`): `Keiro.with_config(ConfigFileLoader(...))` reads
the key from `io_config.yaml`, or pass `api_key=` directly / set
`KEIRO_API_KEY` in the env.

Base URL: https://kierolabs.space/api
Auth:      Authorization: Bearer keiro_<key>
Credits:   deducted server-side per call; returned in every response.

Install in your Mage project:
    pip install requests pandas
(both already ship with Mage.)

Self-check (no network, no key needed):
    python keiro_mage.py check
"""

from __future__ import annotations

import os
import time
from typing import Any, Mapping

KEIRO_BASE_URL = "https://kierolabs.space/api"

# ponytail: one retry on 429 honoring Retry-After — enough for steady-state,
# swap for a token-bucket limiter if you fan out hundreds of blocks.
_MAX_RETRIES = 2


class KeiroError(RuntimeError):
    """Raised for non-2xx Keiro responses. Carries the server error code."""

    def __init__(self, code: str, message: str, status: int):
        super().__init__(f"[{status}] {code}: {message}")
        self.code = code
        self.status = status


class Keiro:
    """Thin sync client over the Keiro v2 REST API.

    Search endpoints return a pandas DataFrame so they drop straight into a
    Mage `@data_loader` block. Extract / answer / agentic / batch return dicts
    (structured, often bulky — embeddings live here).
    """

    def __init__(self, api_key: str, base_url: str = KEIRO_BASE_URL):
        if not api_key:
            raise RuntimeError(
                "Keiro API key missing — create one (starts with keiro_) in the "
                "Keiro dashboard → API Keys, then set KEIRO_API_KEY or pass "
                "api_key= / put it under keiro: in io_config.yaml."
            )
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    # --- Mage-native constructor -------------------------------------------

    @classmethod
    def with_config(cls, config: Mapping[str, Any], base_url: str = KEIRO_BASE_URL) -> "Keiro":
        """Build a client from a Mage `ConfigFileLoader` dict.

        Expects a `keiro:` block in io_config.yaml with at least `api_key`,
        e.g.:

            keiro:
              api_key: keiro_...
              # base_url: https://kierolabs.space/api   # optional override
        """
        keiro_cfg = (config or {}).get("keiro") or {}
        return cls(
            api_key=keiro_cfg.get("api_key") or os.environ.get("KEIRO_API_KEY"),
            base_url=keiro_cfg.get("base_url") or base_url,
        )

    @classmethod
    def from_env(cls, base_url: str = KEIRO_BASE_URL) -> "Keiro":
        return cls(api_key=os.environ.get("KEIRO_API_KEY"), base_url=base_url)

    # --- transport ---------------------------------------------------------

    def _call(self, method: str, path: str, **kwargs) -> Any:
        import requests  # lazy: Mage has it, but keep import cheap for the self-check

        url = f"{self.base_url}{path}"
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self.api_key}"
        if kwargs.get("json") is not None and "Content-Type" not in headers:
            headers["Content-Type"] = "application/json"

        for attempt in range(_MAX_RETRIES):
            resp = requests.request(method, url, headers=headers, timeout=120, **kwargs)
            if resp.status_code == 429 and attempt + 1 < _MAX_RETRIES:
                wait = int(resp.headers.get("Retry-After", "5"))
                time.sleep(wait)
                continue
            if not resp.ok:
                code, message = "http_error", resp.text
                try:
                    err = resp.json().get("error", {})
                    code, message = err.get("code", code), err.get("message", message)
                except ValueError:
                    pass
                raise KeiroError(code, message, resp.status_code)
            return resp.json()

    # --- endpoints ---------------------------------------------------------

    def fast_search(self, query: str, max_results: int = 20, country: str | None = None) -> "DataFrame":
        """POST /v2/search/fast — multi-engine search, ~1s, 1 credit.

        Returns a DataFrame: title, url, snippet, position, score.
        """
        body = {"query": query, "maxResults": max_results}
        if country:
            body["country"] = country
        data = self._call("POST", "/v2/search/fast", json=body)
        return self._df(data.get("results", []))

    def search_content(
        self,
        query: str,
        max_results: int = 3,
        mode: str = "medium",
        objective: str | None = None,
        country: str | None = None,
        max_chars_source: int = 7000,
        max_chars_total: int = 30000,
        embeddings: bool = False,
        dimensions: int = 768,
        chunk_size: int = 1500,
    ) -> dict:
        """POST /v2/search/content — search + scrape clean markdown, ~3s, 3 credits.

        Each result carries `content` (markdown), `tldr`, `tags`, `entities`.
        With `embeddings=True` each result also gets `embeddings.chunks` (one
        vector per chunk, baai/bge-m3, Matryoshka-truncated to `dimensions`).

        Returns the raw dict — embeddings are bulky; use `content_df()` or
        `chunks_df()` to flatten for downstream Mage blocks / vector stores.
        """
        body: dict[str, Any] = {
            "query": query,
            "maxResults": max_results,
            "mode": mode,
            "max_chars_source": max_chars_source,
            "max_chars_total": max_chars_total,
        }
        if objective:
            body["objective"] = objective
        if country:
            body["country"] = country
        if embeddings:
            body["embeddings"] = {
                "enabled": True,
                "dimensions": dimensions,
                "chunkSize": chunk_size,
            }
        return self._call("POST", "/v2/search/content", json=body)

    def extract(
        self,
        url: str,
        mode: str = "medium",
        objective: str | None = None,
        json_schema: dict | None = None,
        expand_content: bool = False,
        max_chars: int = 10000,
    ) -> dict:
        """POST /v2/extract — clean markdown from one URL, ~2s, 3 credits.

        Pass `json_schema` (medium/deep) for structured extraction.
        """
        body: dict[str, Any] = {"url": url, "mode": mode, "max_chars": max_chars}
        if objective:
            body["objective"] = objective
        if json_schema:
            body["json_schema"] = json_schema
        if expand_content:
            body["expand_content"] = True
        return self._call("POST", "/v2/extract", json=body)

    def answer(self, query: str, top_n: int = 5, stream: bool = False) -> dict:
        """POST /v2/answer — direct answer with cited sources, ~4s, 5 credits.

        Set `stream=True` for SSE (returns the raw response; consume events).
        Non-streaming returns {answer, sources, stats, ...} (unwrapped from the
        server's `data` envelope).
        """
        resp = self._call("POST", "/v2/answer", json={"query": query, "top_n": top_n, "stream": stream})
        return resp.get("data", resp)

    def agentic(self, query: str, stream: bool = False, enable_charts: bool = False) -> dict:
        """POST /v2/agentic — autonomous multi-step research agent, ~10s, 20 credits.

        Returns summary, detailed_answer, sources, charts (unwrapped from the
        server's `data` envelope). Use sparingly — it's the most expensive endpoint.
        """
        resp = self._call(
            "POST", "/v2/agentic",
            json={"query": query, "stream": stream, "enable_charts": enable_charts},
        )
        return resp.get("data", resp)

    def batch_submit(self, queries: list[str]) -> dict:
        """POST /v2/batch — submit up to 75 queries for async processing, 1 credit/req.

        Returns {id, status, createdAt}. Poll with `batch_status(id)`.
        Jobs expire after 1 hour.
        """
        return self._call("POST", "/v2/batch", json={"queries": queries})

    def batch_status(self, job_id: str) -> dict:
        """GET /v2/batch/:id — poll a batch job. Polling is free."""
        return self._call("GET", f"/v2/batch/{job_id}")

    def batch_wait(self, job_id: str, timeout: float = 3600, interval: float = 10) -> dict:
        """Poll a batch job until terminal (completed/failed) or `timeout` seconds."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.batch_status(job_id)
            if status.get("status") in ("completed", "failed"):
                return status
            time.sleep(interval)
        raise TimeoutError(f"batch {job_id} did not finish within {timeout}s")

    # --- flatteners for downstream blocks ----------------------------------

    @staticmethod
    def _df(rows: list[dict]):
        import pandas as pd
        return pd.DataFrame(rows)

    @staticmethod
    def content_df(search_content_resp: dict) -> "DataFrame":
        """Flatten a `search_content` response to one row per page:
        title, url, snippet, tldr, tags, content, word_count."""
        rows = []
        for r in search_content_resp.get("results", []):
            meta = r.get("metadata", {}) or {}
            enrich = r.get("enrichment", {}) or {}
            rows.append({
                "title": r.get("title"),
                "url": r.get("url"),
                "snippet": r.get("snippet"),
                "tldr": enrich.get("tldr"),
                "tags": enrich.get("tags", []),
                "content": r.get("content"),
                "word_count": meta.get("word_count"),
            })
        return Keiro._df(rows)

    @staticmethod
    def chunks_df(search_content_resp: dict) -> "DataFrame":
        """Flatten embedded chunks for vector-store upsert (RAG):
        url, title, chunk_index, chunk_size, embedding (list[float])."""
        rows = []
        for r in search_content_resp.get("results", []):
            emb = r.get("embeddings") or {}
            for chunk in emb.get("chunks", []):
                rows.append({
                    "url": r.get("url"),
                    "title": r.get("title"),
                    "chunk_index": chunk.get("index"),
                    "chunk_size": emb.get("chunkSize"),
                    "embedding": chunk.get("embedding"),
                })
        return Keiro._df(rows)


# --- self-check -------------------------------------------------------------


def _self_check() -> None:
    """Smallest thing that fails if the wiring logic breaks. No network, no deps."""
    c = Keiro(api_key="keiro_test")
    assert c.base_url == KEIRO_BASE_URL
    assert c.api_key == "keiro_test"

    # Missing key must raise, not silently send a blank header.
    import os as _os
    saved = _os.environ.pop("KEIRO_API_KEY", None)
    try:
        for bad in (None, ""):
            try:
                Keiro(api_key=bad)
                raise AssertionError("expected RuntimeError on missing key")
            except RuntimeError:
                pass
        try:
            Keiro.from_env()
            raise AssertionError("expected RuntimeError when KEIRO_API_KEY unset")
        except RuntimeError:
            pass
    finally:
        if saved is not None:
            _os.environ["KEIRO_API_KEY"] = saved

    # with_config prefers io_config key, falls back to env.
    assert Keiro.with_config({"keiro": {"api_key": "keiro_cfg"}}).api_key == "keiro_cfg"
    _os.environ["KEIRO_API_KEY"] = "keiro_env"
    try:
        assert Keiro.with_config({}).api_key == "keiro_env"
    finally:
        if saved is not None:
            _os.environ["KEIRO_API_KEY"] = saved
        else:
            _os.environ.pop("KEIRO_API_KEY", None)

    # flatteners handle empty responses without crashing.
    assert len(Keiro.content_df({})) == 0
    assert len(Keiro.chunks_df({"results": [{}]})) == 0

    print("self-check ok")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "check":
        _self_check()
    elif len(sys.argv) > 1:
        # Quick live smoke test: `python keiro_mage.py "some query"`
        client = Keiro.from_env()
        print(client.fast_search(" ".join(sys.argv[1:]), max_results=5).to_string())
    else:
        _self_check()