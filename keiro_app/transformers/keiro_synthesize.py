if 'transformer' not in globals():
    from mage_ai.data_preparation.decorators import transformer
from os import path

from mage_ai.io.config import ConfigFileLoader
from mage_ai.settings.repo import get_repo_path

from keiro_mage import Keiro


@transformer
def synthesize_briefing(data, *args, **kwargs):
    """
    Stage 3 — Keiro Answer: synthesize an executive briefing from the web and
    attach it (plus cited sources) to every row so it travels with the export. (~5 credits)
    """
    query = kwargs.get('query', 'latest breakthroughs in artificial intelligence')

    config = ConfigFileLoader(path.join(get_repo_path(), 'io_config.yaml'), 'default')
    client = Keiro.with_config(config)

    resp = client.answer(
        query=f'Give a concise executive briefing with the most important developments: {query}',
        top_n=5,
        stream=False,
    )
    briefing = resp.get('answer', '')
    sources = resp.get('sources', [])

    data = data.copy()
    data['briefing'] = briefing
    data['sources'] = str(sources)
    return data