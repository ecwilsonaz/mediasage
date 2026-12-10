"""Media server URLs pasted from the browser, and showing why the server isn't connected."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.models import JellyfinConfig, PlexConfig, normalize_server_url


@pytest.mark.parametrize("pasted, expected", [
    ("https://jellyfin.example.com:8920/web/#/home", "https://jellyfin.example.com:8920"),
    ("https://jellyfin.example.com:8920/web/index.html#!/home.html", "https://jellyfin.example.com:8920"),
    ("http://192.168.1.5:32400/web/index.html#!/", "http://192.168.1.5:32400"),
    ("https://example.com/jellyfin/web/#/music", "https://example.com/jellyfin"),  # reverse proxy base path
    ("http://plex:32400/", "http://plex:32400"),
    ("  http://plex:32400  ", "http://plex:32400"),
    ("192.168.1.5:8096", "http://192.168.1.5:8096"),
    ("http://host:8096/?foo=1", "http://host:8096"),
    ("https://example.com/website", "https://example.com/website"),  # only a whole "web" segment
    ("", ""),
])
def test_normalize_server_url(pasted, expected):
    assert normalize_server_url(pasted) == expected


def test_config_models_clean_urls():
    assert PlexConfig(url="http://plex:32400/web/index.html", token="t").url == "http://plex:32400"
    assert JellyfinConfig(url="https://jf:8920/web/#/home").url == "https://jf:8920"


def test_jellyfin_client_cleans_url():
    from backend.jellyfin_client import JellyfinClient

    with patch.object(JellyfinClient, "_connect", lambda self: None):
        assert JellyfinClient("https://jf:8920/web/#/home", "token").url == "https://jf:8920"


class TestSettingsStatus:
    @pytest.fixture
    def client(self):
        from backend.main import app
        return TestClient(app)

    def _config(self, client, media_client):
        from tests.test_api import create_mock_config

        with patch("backend.main.get_config", return_value=create_mock_config()), \
                patch("backend.main.get_current_media_client", return_value=media_client):
            return client.get("/api/config").json()

    def test_error_shown_when_not_connected(self, client):
        media = MagicMock(is_connected=MagicMock(return_value=False), get_error=MagicMock(
            return_value="Jellyfin returned HTTP 404"))
        data = self._config(client, media)
        assert data["plex_connected"] is False and data["media_error"] == "Jellyfin returned HTTP 404"

    def test_no_error_when_connected_or_unconfigured(self, client):
        media = MagicMock(is_connected=MagicMock(return_value=True), get_error=MagicMock(return_value="stale"))
        assert self._config(client, media)["media_error"] is None
        assert self._config(client, None)["media_error"] is None
