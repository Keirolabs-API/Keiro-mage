if 'data_loader' not in globals():
    from mage_ai.data_preparation.decorators import data_loader
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@data_loader
def load_data(*args, **kwargs):
    """
    Keiro Fast Search — multi-engine web search. Returns a DataFrame:
    title, url, snippet, position, score. (~1 credit)
    Set `query` (and optionally `max_results`) in the block's runtime settings.
    """
    query = kwargs.get('query', 'latest AI news')
    max_results = int(kwargs.get('max_results', 5))

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    return Keiro.with_config(config).fast_search(query, max_results=max_results)