if 'data_exporter' not in globals():
    from mage_ai.data_preparation.decorators import data_exporter
import os
from os import path

from mage_ai.settings.repo import get_repo_path


@data_exporter
def export_intel(data, *args, **kwargs):
    """
    Stage 4 — export the enriched intel: ai_intel.csv (all rows) + briefing.md
    (the synthesized briefing) under keiro_intel_output/ in the repo.
    """
    out_dir = path.join(get_repo_path(), 'keiro_intel_output')
    os.makedirs(out_dir, exist_ok=True)

    csv_path = path.join(out_dir, 'ai_intel.csv')
    data.to_csv(csv_path, index=False)

    briefing = ''
    if 'briefing' in data.columns and len(data):
        briefing = str(data['briefing'].iloc[0])

    with open(path.join(out_dir, 'briefing.md'), 'w') as f:
        f.write(f'# AI Intelligence Briefing\n\n{briefing}\n')

    print(f'keiro_ai_intel: exported {len(data)} rows -> {csv_path}')
    print(f'keiro_ai_intel: briefing -> {path.join(out_dir, "briefing.md")}')
    return data