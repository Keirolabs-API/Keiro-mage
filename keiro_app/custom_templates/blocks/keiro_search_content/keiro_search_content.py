if 'data_loader' not in globals():
    from mage_ai.data_preparation.decorators import data_loader
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@data_loader
def load_data(*args, **kwargs):
    """
    Keiro Search + Content — search + scrape clean markdown with TLDR/tags/entities.
    With embeddings=True (set `embeddings` runtime var), returns one row per
    embedded chunk ready to upsert into Qdrant/Chroma/Weaviate. (~3 credits)
    Runtime vars: query, max_results (<=5), mode (medium|deep),
                  embeddings (bool), dimensions (384|512|768|1024), objective.
    """
    query = kwargs.get('query', 'how to reverse a linked list in python')
    max_results = int(kwargs.get('max_results', 3))
    mode = kwargs.get('mode', 'medium')
    objective = kwargs.get('objective')
    embeddings = bool(kwargs.get('embeddings', False))
    dimensions = int(kwargs.get('dimensions', 768))

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    client = Keiro.with_config(config)

    resp = client.search_content(
        query=query,
        max_results=max_results,
        mode=mode,
        objective=objective,
        embeddings=embeddings,
        dimensions=dimensions,
    )
    return Keiro.chunks_df(resp) if embeddings else Keiro.content_df(resp)