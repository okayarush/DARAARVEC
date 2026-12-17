import pytest

from daraarvec import embed


@pytest.fixture(autouse=True)
def _local_provider(monkeypatch, request):
    """Unit tests never reach the hosted API, whatever .env says. Integration tests keep the configured provider."""
    if "integration" not in request.keywords:
        monkeypatch.setattr(embed, "PROVIDER", "local")
