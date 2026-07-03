if 'transformer' not in globals():
    from mage_ai.data_preparation.decorators import transformer
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@transformer
def transform(data, *args, **kwargs):
    """
    Keiro Answer — synthesize a direct answer to a question from the web, with
    cited sources. Returns {answer, sources, stats}. (~5 credits)
    Runtime vars: query, top_n.
    """
    query = kwargs.get('query', 'What is quantum computing?')
    top_n = int(kwargs.get('top_n', 5))

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    return Keiro.with_config(config).answer(query=query, top_n=top_n, stream=False)