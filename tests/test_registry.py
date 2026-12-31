import json

import pytest

from dhundh.models import registry

def test_file_checksum_is_stable(tmp_path):
    path= tmp_path/"model.txt"
    path.write_text("model")
    first= registry.file_checksum(path)
    assert first== registry.file_checksum(path)
    assert len(first)== 64

def test_validate_model_artifacts_rejects_missing_metadata(tmp_path):
    from scripts.validate_model_artifacts import validate
    with pytest.raises(FileNotFoundError):
        validate(tmp_path)

def test_save_metadata_records_schema_and_checksums(tmp_path):
    model= tmp_path/"model_h12.txt"
    model.write_text("model")
    path= tmp_path/"metadata.json"
    registry.save_metadata({"12": {"threshold": 0.5}}, path)
    payload= json.loads(path.read_text())
    assert payload["feature_names"]
    assert payload["model_checksums"]["12"]== registry.file_checksum(model)

def test_horizon_loader_rejects_incompatible_schema(tmp_path):
    (tmp_path/"metadata.json").write_text(json.dumps({"feature_schema_version": "wrong", "feature_names": registry.lgbm.feature_names()}))
    with pytest.raises(ValueError, match="schema"):
        registry.load_validated_horizon(tmp_path, 12)
