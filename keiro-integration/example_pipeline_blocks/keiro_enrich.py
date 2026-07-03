if 'transformer' not in globals():
    from mage_ai.data_preparation.decorators import transformer
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@transformer
def enrich_with_content(data, *args, **kwargs):
    """
    Stage 2 — Keiro Search + Content: scrape full markdown + TLDR/tags/entities
    for the top results and merge onto the fast-search DataFrame by url. (~3 credits)
    """
    query = kwargs.get('query', 'latest breakthroughs in artificial intelligence')

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    client = Keiro.with_config(config)

    resp = client.search_content(
        query=query,
        max_results=3,
        mode='medium',
        objective='Find key facts, named entities, dates, and numbers',
    )
    content_df = Keiro.content_df(resp)[['url', 'tldr', 'tags', 'content']]

    return data.merge(content_df, on='url', how='left')