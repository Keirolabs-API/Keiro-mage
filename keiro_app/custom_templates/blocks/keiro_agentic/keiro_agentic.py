if 'transformer' not in globals():
    from mage_ai.data_preparation.decorators import transformer
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@transformer
def transform(data, *args, **kwargs):
    """
    Keiro Agentic — autonomous multi-step research agent. Returns summary,
    detailed_answer, sources, charts. Slow (~10s) and costly (20 credits) —
    use for deep one-off research, not per-row. Runtime vars: query, enable_charts.
    """
    query = kwargs.get('query', 'Compare React vs Vue in 2025')
    enable_charts = bool(kwargs.get('enable_charts', False))

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    return Keiro.with_config(config).agentic(query=query, stream=False, enable_charts=enable_charts)