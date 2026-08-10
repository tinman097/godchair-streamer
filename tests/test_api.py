import pytest
from fastapi.testclient import TestClient

from app import cache as cache_module
from app.main import app
from app.models import Episode, MediaCard, MediaDetail, Season
from app.providers import anilist, tmdb
from app.routers import catalog


@pytest.fixture(autouse=True)
def clear_cache():
    cache_module.cache._store.clear()
    yield
    cache_module.cache._store.clear()


@pytest.fixture
def client():
    return TestClient(app)


def anime_card(anime_id: str = "1") -> MediaCard:
    return MediaCard(
        id=anime_id,
        source="anilist",
        media_type="anime",
        title="Test Anime",
        poster="https://example.test/poster.jpg",
        banner="https://example.test/banner.jpg",
        year=2024,
        score=8.5,
        format="TV",
        episode_count=12,
        genres=["Action"],
    )


def movie_card(movie_id: str = "5") -> MediaCard:
    return MediaCard(id=movie_id, source="tmdb", media_type="movie", title="Test Movie", year=2023)


def test_health_reports_providers(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert set(body["providers"]) == {"anilist", "tmdb"}


def test_home_rows_only_anime_without_tmdb(client, monkeypatch):
    monkeypatch.setattr(catalog, "tmdb_enabled", lambda: False)

    async def fake_list_media(**_kwargs):
        return [anime_card()]

    monkeypatch.setattr(anilist, "list_media", fake_list_media)
    rows = client.get("/api/home").json()
    assert [row["key"] for row in rows] == ["anime-trending", "anime-season", "anime-popular", "anime-top"]
    assert rows[0]["items"][0]["title"] == "Test Anime"


def test_home_skips_failing_provider_rows(client, monkeypatch):
    monkeypatch.setattr(catalog, "tmdb_enabled", lambda: False)

    async def boom(**_kwargs):
        raise anilist.AniListError("upstream down")

    monkeypatch.setattr(anilist, "list_media", boom)
    assert client.get("/api/home").json() == []


def test_search_merges_providers(client, monkeypatch):
    monkeypatch.setattr(catalog, "tmdb_enabled", lambda: True)

    async def fake_anime(**_kwargs):
        return [anime_card()]

    async def fake_movies(*_args, **_kwargs):
        return [movie_card()]

    monkeypatch.setattr(anilist, "list_media", fake_anime)
    monkeypatch.setattr(tmdb, "search", fake_movies)
    results = client.get("/api/search", params={"q": "test"}).json()
    assert {item["media_type"] for item in results} == {"anime", "movie"}


def test_browse_movie_requires_tmdb_key(client, monkeypatch):
    monkeypatch.setattr(catalog, "tmdb_enabled", lambda: False)
    response = client.get("/api/browse", params={"type": "movie"})
    assert response.status_code == 503


def test_detail_anime(client, monkeypatch):
    async def fake_detail(anime_id: int):
        assert anime_id == 42
        return MediaDetail(**anime_card("42").model_dump(), episodes=[Episode(number=1, season=1, title="Ep 1")])

    monkeypatch.setattr(anilist, "get_detail", fake_detail)
    body = client.get("/api/title/anime/42").json()
    assert body["episodes"][0]["number"] == 1


def test_detail_rejects_non_numeric_id(client):
    assert client.get("/api/title/anime/abc").status_code == 400


def test_tv_seasons_and_episodes(client, monkeypatch):
    monkeypatch.setattr(catalog, "tmdb_enabled", lambda: True)

    async def fake_detail(media_type, tmdb_id, region="US"):
        return MediaDetail(
            **MediaCard(id=str(tmdb_id), source="tmdb", media_type="tv", title="Test Show").model_dump(),
            seasons=[Season(number=1, name="Season 1", episode_count=8)],
        )

    async def fake_episodes(tv_id, season_number):
        return [Episode(number=1, season=season_number, title="Pilot")]

    monkeypatch.setattr(tmdb, "get_detail", fake_detail)
    monkeypatch.setattr(tmdb, "get_episodes", fake_episodes)

    detail = client.get("/api/title/tv/7").json()
    assert detail["seasons"][0]["episode_count"] == 8
    episodes = client.get("/api/title/tv/7/season/1").json()
    assert episodes[0]["title"] == "Pilot"


def test_type_rows_anime(client, monkeypatch):
    async def fake_list_media(**_kwargs):
        return [anime_card()]

    monkeypatch.setattr(anilist, "list_media", fake_list_media)
    rows = client.get("/api/rows", params={"type": "anime"}).json()
    assert [row["key"] for row in rows] == ["trending", "season", "popular", "top"]


def test_type_rows_movie_requires_tmdb_key(client, monkeypatch):
    monkeypatch.setattr(catalog, "tmdb_enabled", lambda: False)
    assert client.get("/api/rows", params={"type": "movie"}).status_code == 503


def test_category_pages_serve_index(client):
    for media_type in ("anime", "movie", "tv"):
        assert client.get(f"/category/{media_type}").status_code == 200
    assert client.get("/category/books").status_code == 404


def test_vault_gate_disabled_by_default(client):
    assert client.get("/gate/unlock/shadow-monarch-access", follow_redirects=False).status_code == 404
    assert client.get("/api/session").json() == {"adult_unlocked": False}


def test_spa_routes_serve_index(client):
    for path in ("/", "/browse", "/search", "/watchlist", "/title/anime/1"):
        response = client.get(path)
        assert response.status_code == 200
        assert "GODCHAIR" in response.text


def test_anilist_card_mapping_strips_html():
    card = anilist.to_card(
        {
            "id": 9,
            "title": {"english": "Mapped", "romaji": "Mapped JP", "native": "マップ"},
            "description": "<i>Fancy</i> synopsis<br>line two",
            "coverImage": {"extraLarge": "cover.jpg"},
            "averageScore": 77,
            "seasonYear": 2020,
            "episodes": 24,
            "genres": ["Drama"],
        }
    )
    assert card.title == "Mapped"
    assert card.score == 7.7
    assert card.description == "Fancy synopsis\nline two"
