import hashlib
import tarfile
from urllib.error import URLError

import pytest

from scripts import fetch_model_artifacts

def archive(path, files):
    for name, content in files.items():
        (path.parent/name).write_text(content)
    with tarfile.open(path, "w:gz") as output:
        for name in files:
            output.add(path.parent/name, arcname=name, recursive=False)

def test_fetch_requires_artifact_configuration(tmp_path):
    with pytest.raises(URLError):
        fetch_model_artifacts.install_archive("file:///missing", "bad", tmp_path/"models")

def test_fetch_rejects_checksum_mismatch(tmp_path):
    path= tmp_path/"models.tar.gz"
    archive(path, {name: name for name in fetch_model_artifacts.MODEL_FILES})
    with pytest.raises(ValueError, match="checksum mismatch"):
        fetch_model_artifacts.install_archive(path.as_uri(), "0"*64, tmp_path/"models")

def test_fetch_extracts_only_expected_root_files(tmp_path, monkeypatch):
    path= tmp_path/"models.tar.gz"
    archive(path, {name: name for name in fetch_model_artifacts.MODEL_FILES})
    monkeypatch.setattr(fetch_model_artifacts, "validate", lambda path: {})
    digest= hashlib.sha256(path.read_bytes()).hexdigest()
    target= tmp_path/"models"
    fetch_model_artifacts.install_archive(path.as_uri(), digest, target)
    assert sorted(item.name for item in target.iterdir())== sorted(fetch_model_artifacts.MODEL_FILES)
