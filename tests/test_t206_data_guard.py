from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
def test_frozen_holdout_hash_unchanged():
    manifest=json.loads((ROOT/"data/apg_tasks/final_holdout_v1/manifest.json").read_text())
    assert manifest["dataset_sha256"] == "6ebbf73780ccb6734a020cb1d69102176f26a0c011c8dfdbcd77416d17bbdf9a"
