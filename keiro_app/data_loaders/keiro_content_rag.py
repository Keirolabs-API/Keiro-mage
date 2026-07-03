"""Mage `@data_loader` block: Keiro search + content + embeddings → vector store.

RAG ingestion in one block: searches the web, scrapes clean markdown, chunks
it, and returns one row per embedded chunk (url, title, chunk_index, embedding).
Feed the returned DataFrame into a Mage Qdrant/Chroma/Weaviate export block.

~3 credits per run (Search+Content) + embeddings included inline (no second
call). baai/bge-m3, Matryoshka-truncated to `dimensions`.

io_config.yaml:
    keiro:
      api_key: keiro_...
"""

if 'data_loader' not in globals():
    from mage_ai.data_preparation.decorators import data_loader
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro  # place keiro_mage.py at your Mage repo root, or pip install it


@data_loader
def load_keiro_chunks(*args, **kwargs):
    """
    Search + scrape + embed, return one row per chunk for vector-store upsert.
    Pass `query` (and optionally `max_results`, `dimensions`) via pipeline params.
    """
    query = kwargs.get('query', 'how to reverse a linked list in python')
    max_results = int(kwargs.get('max_results', 3))
    dimensions = int(kwargs.get('dimensions', 768))  # 384|512|768|1024
    objective = kwargs.get('objective')  # e.g. "Find working code examples"

    config_path = path.join(get_repo_path(), 'io_config.yaml')
    config = ConfigFileLoader(config_path, 'default')
    client = Keiro.with_config(config)

    resp = client.search_content(
        query=query,
        max_results=max_results,
        mode='medium',
        objective=objective,
        embeddings=True,
        dimensions=dimensions,
    )
    return Keiro.chunks_df(resp)