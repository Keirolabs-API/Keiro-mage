if 'data_exporter' not in globals():
    from mage_ai.data_preparation.decorators import data_exporter
import os
from os import path

from mage_ai.settings.repo import get_repo_path


@data_exporter
def export_data(data, *args, **kwargs):
    """
    Keiro Export — write the upstream DataFrame to keiro_intel_output/ as CSV
    and JSON. If the DataFrame has a `briefing` column, also write briefing.md.
    """
    out_dir = path.join(get_repo_path(), 'keiro_intel_output')
    os.makedirs(out_dir, exist_ok=True)

    csv_path = path.join(out_dir, 'output.csv')
    json_path = path.join(out_dir, 'output.json')
    data.to_csv(csv_path, index=False)
    data.to_json(json_path, orient='records', indent=2)

    if 'briefing' in data.columns and len(data):
        with open(path.join(out_dir, 'briefing.md'), 'w') as f:
            f.write(str(data['briefing'].iloc[0]))

    print(f'Keiro Export: {len(data)} rows -> {csv_path}')
    return data