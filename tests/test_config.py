import pytest
from pydantic import ValidationError

from backend.app.config import Settings
from backend.app.migrations import _legacy_schemas, detect_legacy_revision


def test_production_requires_explicit_secure_secret_and_cors():
    with pytest.raises(ValidationError):
        Settings(environment="production", auth_secret="change-this-in-production")
    with pytest.raises(ValidationError):
        Settings(environment="production", auth_secret="a" * 64, cors_origins="*")
    with pytest.raises(ValidationError):
        Settings(environment="production", auth_secret="a" * 64)


def test_production_accepts_explicit_secret_and_origin():
    settings = Settings(
        environment="production", auth_secret="b" * 64, cors_origins="https://cryptoedge.example"
    )
    assert settings.cors_list == ["https://cryptoedge.example"]


def test_legacy_revision_detection_requires_exact_known_snapshot():
    snapshots = _legacy_schemas()
    for revision, schema in snapshots.items():
        assert detect_legacy_revision(schema) == revision

    unknown = {name: set(columns) for name, columns in snapshots["0004_journal_result"].items()}
    unknown["trades"].remove("status")
    assert detect_legacy_revision(unknown) is None
