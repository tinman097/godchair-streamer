from typing import Any

import httpx

from app.config import HTTP_TIMEOUT, TMDB_API_KEY, TMDB_BASE_URL, tmdb_enabled, tmdb_image
from app.models import Episode, MediaCard, MediaDetail, Season, WatchProvider


class TMDBDisabled(RuntimeError):
    """Raised when TMDB is queried without an API key configured."""


class TMDBError(RuntimeError):
    pass


async def _get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    if not tmdb_enabled():
        raise TMDBDisabled("TMDB_API_KEY is not configured")
    query = {"api_key": TMDB_API_KEY, "language": "en-US", **(params or {})}
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        response = await client.get(f"{TMDB_BASE_URL}{path}", params=query)
    if response.status_code >= 400:
        raise TMDBError(f"TMDB responded with {response.status_code}")
    return response.json()


def _year(value: str | None) -> int | None:
    if value and len(value) >= 4 and value[:4].isdigit():
        return int(value[:4])
    return None


def to_card(item: dict[str, Any], media_type: str | None = None) -> MediaCard:
    kind = media_type or item.get("media_type") or ("movie" if item.get("title") else "tv")
    title = item.get("title") or item.get("name") or "Unknown"
    return MediaCard(
        id=str(item["id"]),
        source="tmdb",
        media_type="movie" if kind == "movie" else "tv",
        title=title,
        original_title=item.get("original_title") or item.get("original_name"),
        poster=tmdb_image(item.get("poster_path"), "w500"),
        banner=tmdb_image(item.get("backdrop_path"), "w1280"),
        year=_year(item.get("release_date") or item.get("first_air_date")),
        score=round(item["vote_average"], 1) if item.get("vote_average") else None,
        format="MOVIE" if kind == "movie" else "TV",
        status=item.get("status"),
        episode_count=item.get("number_of_episodes"),
        genres=[genre["name"] for genre in item.get("genres", [])] if item.get("genres") else [],
        description=item.get("overview") or None,
    )


def _providers(payload: dict[str, Any], region: str) -> tuple[list[WatchProvider], str | None]:
    region_data = (payload.get("results") or {}).get(region) or {}
    providers: list[WatchProvider] = []
    for kind, key in (("stream", "flatrate"), ("rent", "rent"), ("buy", "buy")):
        for entry in region_data.get(key, []) or []:
            providers.append(
                WatchProvider(
                    name=entry.get("provider_name", "Unknown"),
                    logo=tmdb_image(entry.get("logo_path"), "w92"),
                    kind=kind,
                )
            )
    return providers, region_data.get("link")


def _trailer(payload: dict[str, Any]) -> str | None:
    for video in (payload.get("results") or []):
        if video.get("site") == "YouTube" and video.get("type") in {"Trailer", "Teaser"}:
            return f"https://www.youtube.com/watch?v={video['key']}"
    return None


async def trending(media_type: str, window: str = "week") -> list[MediaCard]:
    data = await _get(f"/trending/{media_type}/{window}")
    return [to_card(item, media_type) for item in data.get("results", [])]


async def discover(media_type: str, sort_by: str = "popularity.desc", page: int = 1, **filters: Any) -> list[MediaCard]:
    data = await _get(f"/discover/{media_type}", {"sort_by": sort_by, "page": page, **filters})
    return [to_card(item, media_type) for item in data.get("results", [])]


async def collection(media_type: str, name: str, page: int = 1) -> list[MediaCard]:
    data = await _get(f"/{media_type}/{name}", {"page": page})
    return [to_card(item, media_type) for item in data.get("results", [])]


async def search(query: str, media_type: str | None = None, page: int = 1) -> list[MediaCard]:
    path = f"/search/{media_type}" if media_type in {"movie", "tv"} else "/search/multi"
    data = await _get(path, {"query": query, "page": page, "include_adult": "false"})
    results = []
    for item in data.get("results", []):
        if not media_type and item.get("media_type") not in {"movie", "tv"}:
            continue
        results.append(to_card(item, media_type))
    return results


async def get_detail(media_type: str, tmdb_id: int, region: str = "US") -> MediaDetail:
    payload = await _get(
        f"/{media_type}/{tmdb_id}",
        {"append_to_response": "videos,watch/providers,recommendations,credits"},
    )
    card = to_card(payload, media_type)
    providers, link = _providers(payload.get("watch/providers") or {}, region)
    seasons = [
        Season(
            number=season["season_number"],
            name=season.get("name") or f"Season {season['season_number']}",
            episode_count=season.get("episode_count") or 0,
            poster=tmdb_image(season.get("poster_path"), "w342"),
            air_date=season.get("air_date"),
        )
        for season in payload.get("seasons", [])
        if season.get("episode_count")
    ]
    # Season 0 holds specials; keep it last so the show opens on Season 1.
    seasons.sort(key=lambda season: (season.number == 0, season.number))
    recommendations = [
        to_card(item, item.get("media_type") or media_type)
        for item in ((payload.get("recommendations") or {}).get("results") or [])[:12]
    ]
    return MediaDetail(
        **card.model_dump(),
        seasons=seasons,
        trailer=_trailer(payload.get("videos") or {}),
        studios=[company["name"] for company in payload.get("production_companies", [])][:4],
        runtime=payload.get("runtime") or (payload.get("episode_run_time") or [None])[0],
        watch_link=link or f"https://www.themoviedb.org/{media_type}/{tmdb_id}/watch",
        watch_providers=providers,
        recommendations=recommendations,
    )


async def get_episodes(tv_id: int, season_number: int) -> list[Episode]:
    payload = await _get(f"/tv/{tv_id}/season/{season_number}")
    return [
        Episode(
            number=episode.get("episode_number", 0),
            season=season_number,
            title=episode.get("name"),
            overview=episode.get("overview") or None,
            still=tmdb_image(episode.get("still_path"), "w300"),
            air_date=episode.get("air_date"),
            runtime=episode.get("runtime"),
        )
        for episode in payload.get("episodes", [])
    ]


async def genres(media_type: str) -> list[dict[str, Any]]:
    data = await _get(f"/genre/{media_type}/list")
    return data.get("genres", [])
