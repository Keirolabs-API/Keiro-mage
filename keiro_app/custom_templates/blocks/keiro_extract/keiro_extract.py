if 'transformer' not in globals():
    from mage_ai.data_preparation.decorators import transformer
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@transformer
def transform(data, *args, **kwargs):
    """
    Keiro Extract — clean markdown from one URL (or structured JSON if
    `json_schema` runtime var is set). Returns the extracted content dict.
    (~3 credits)  Runtime vars: url, mode (light|medium|deep), objective, json_schema.
    """
    url = kwargs.get('url')
    if not url and data is not None:
        # fall back to first URL in an upstream DataFrame's `url` column
        try:
            url = data['url'].iloc[0]
        except Exception:
            url = None
    if not url:
        raise ValueError('Keiro Extract needs a `url` runtime var or an upstream `url` column.')

    mode = kwargs.get('mode', 'medium')
    objective = kwargs.get('objective')
    json_schema = kwargs.get('json_schema')

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    return Keiro.with_config(config).extract(
        url=url, mode=mode, objective=objective, json_schema=json_schema,
    )