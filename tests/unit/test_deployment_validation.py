import importlib.util
from pathlib import Path

import pytest

_path = Path(__file__).parents[2] / "deploy" / "auradb" / "connection-validation.py"
_spec = importlib.util.spec_from_file_location("connection_validation", _path)
cv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cv)


@pytest.mark.parametrize("uri,expected", [
    ("neo4j+s://x.databases.neo4j.io", True),
    ("neo4j+ssc://db.internal:7687", True),
    ("neo4j://x.databases.neo4j.io", False),
    ("neo4j://localhost:7687", None),
])
def test_tls_status(uri, expected):
    assert cv.tls_status(uri)[0] is expected


def test_untested_is_not_reported_as_pass():
    assert cv.label(None) == "not tested"
