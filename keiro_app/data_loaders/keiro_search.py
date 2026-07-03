"""Mage `@data_loader` block: Keiro fast search → DataFrame.

Copy this into a Mage data_loader block (or use it as a template). Returns one
row per result: title, url, snippet, position, score. 1 credit per run.

Add to io_config.yaml:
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
def load_keiro_search(*args, **kwargs):
    """
    Run a Keiro fast search and return results as a DataFrame.

    Pipeline params (passed via kwargs at runtime): set `query` in the
    pipeline's run settings, or hardcode below.
    """
    query = kwargs.get('query', 'latest AI news')
    max_results = int(kwargs.get('max_results', 20))

    config_path = path.join(get_repo_path(), 'io_config.yaml')
    config_profile = 'default'
    config = ConfigFileLoader(config_path, config_profile)

    return Keiro.with_config(config).fast_search(query, max_results=max_results)