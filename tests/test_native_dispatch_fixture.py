"""Fail fast on disposable fixture drift, before building Docker images."""
import ast
from pathlib import Path
import shutil

from native_worker_dispatch_smoke import fixture_source


def test_disposable_publisher_and_canonical_failure_fixture(tmp_path):
    source=Path(__file__).resolve().parents[1]
    root=tmp_path/"original";root.mkdir()
    staging=tmp_path/"staging";staging.mkdir()
    paths=("worker/core_update_tools.py","worker/core_release_approval.py","core/core_releases.py")
    for name in paths:
        destination=root/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/name,destination)
    fixture_source(root,staging,"2.0.1","2.0.2")
    for name in paths:
        ast.parse((root/name).read_text(),filename=name)
    fixture=(root/paths[0]).read_text()
    assert fixture.count('raise ValueError("Disposable canonical failure after promotion")')==1
    assert 'if override is None and (STAGING/"fixture-fail-canonical").is_file():' in fixture
    assert "fixture-fail-canonical" not in (source/paths[0]).read_text()
