import asyncio
from collections.abc import Awaitable
from datetime import date
from typing import Any

from fastapi import APIRouter, Cookie, HTTPException, Query

from app.cache import cache
from app.config import VAULT_ENABLED, tmdb_enabled
from app.models import Episode, MediaCard, MediaDetail, MediaRow
from app.providers import anilist, tmdb

router = APIRouter(prefix="/api", tags=["catalog"])

SEASONS = ("WINTER", "SPRING", "SUMMER", "FALL")


def current_season() -> tuple[str, int]:
    today = date.today()
    return SEASONS[(today.month - 1) // 3], today.year


async def _safe(coro: Awaitable[list[MediaCard]]) -> list[MediaCard]:
    """Rows are best-effort: a failing provider must not blank the whole page."""
    try:
        return await coro
    except Exception:
        return []


@router.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "providers": {"anilist": True, "tmdb": tmdb_enabled()}}


@router.get("/home", response_model=list[MediaRow])
async def home() -> list[MediaRow]:
    async def build() -> list[MediaRow]:
        season, year = current_season()
        anime_trending, anime_season, anime_popular, anime_top = await asyncio.gather(
            _safe(anilist.list_media(sort=["TRENDING_DESC"], per_page=24)),
            _safe(anilist.list_media(sort=["POPULARITY_DESC"], season=season, season_year=year, per_page=24)),
            _safe(anilist.list_media(sort=["POPULARITY_DESC"], per_page=24)),
            _safe(anilist.list_media(sort=["SCORE_DESC"], per_page=24)),
        )
        rows = [
            MediaRow(key="anime-trending", title="Trending Anime", items=anime_trending),
            MediaRow(key="anime-season", title=f"{season.title()} {year} Season", items=anime_season),
            MediaRow(key="anime-popular", title="All-Time Popular Anime", items=anime_popular),
            MediaRow(key="anime-top", title="Top Rated Anime", items=anime_top),
        ]
        if tmdb_enabled():
            movies_trending, movies_top, tv_trending, tv_top = await asyncio.gather(
                _safe(tmdb.trending("movie")),
                _safe(tmdb.collection("movie", "top_rated")),
                _safe(tmdb.trending("tv")),
                _safe(tmdb.collection("tv", "top_rated")),
            )
            rows[1:1] = [
                MediaRow(key="movie-trending", title="Trending Movies", items=movies_trending),
                MediaRow(key="tv-trending", title="Trending TV Shows", items=tv_trending),
            ]
            rows += [
                MediaRow(key="movie-top", title="Top Rated Movies", items=movies_top),
                MediaRow(key="tv-top", title="Top Rated TV Shows", items=tv_top),
            ]
        return [row for row in rows if row.items]

    return await cache.resolve("home", build)


@router.get("/rows", response_model=list[MediaRow])
async def type_rows(type: str = Query(pattern="^(anime|movie|tv)$")) -> list[MediaRow]:
    """Rows scoped to a single media type, used by the per-type hub pages."""

    async def build() -> list[MediaRow]:
        if type == "anime":
            season, year = current_season()
            trending, seasonal, popular, top = await asyncio.gather(
                _safe(anilist.list_media(sort=["TRENDING_DESC"], per_page=24)),
                _safe(anilist.list_media(sort=["POPULARITY_DESC"], season=season, season_year=year, per_page=24)),
                _safe(anilist.list_media(sort=["POPULARITY_DESC"], per_page=24)),
                _safe(anilist.list_media(sort=["SCORE_DESC"], per_page=24)),
            )
            rows = [
                MediaRow(key="trending", title="Trending Now", items=trending),
                MediaRow(key="season", title=f"{season.title()} {year} Season", items=seasonal),
                MediaRow(key="popular", title="Most Popular", items=popular),
                MediaRow(key="top", title="Top Rated", items=top),
            ]
        else:
            if not tmdb_enabled():
                raise HTTPException(status_code=503, detail="TMDB_API_KEY is not configured")
            label = "Movies" if type == "movie" else "Shows"
            trending, popular, top, upcoming = await asyncio.gather(
                _safe(tmdb.trending(type)),
                _safe(tmdb.collection(type, "popular")),
                _safe(tmdb.collection(type, "top_rated")),
                _safe(tmdb.collection(type, "upcoming" if type == "movie" else "on_the_air")),
            )
            rows = [
                MediaRow(key="trending", title="Trending Now", items=trending),
                MediaRow(key="popular", title=f"Popular {label}", items=popular),
                MediaRow(key="top", title=f"Top Rated {label}", items=top),
                MediaRow(key="upcoming", title="Coming Soon" if type == "movie" else "Airing Now", items=upcoming),
            ]
        return [row for row in rows if row.items]

    return await cache.resolve(f"rows:{type}", build)


@router.get("/spotlight", response_model=list[MediaCard])
async def spotlight() -> list[MediaCard]:
    async def build() -> list[MediaCard]:
        anime, movies = await asyncio.gather(
            _safe(anilist.list_media(sort=["TRENDING_DESC"], per_page=12)),
            _safe(tmdb.trending("movie")) if tmdb_enabled() else _safe(_empty()),
        )
        featured = [item for item in anime if item.banner][:6] + [item for item in movies if item.banner][:4]
        return featured or anime[:6]

    return await cache.resolve("spotlight", build)


async def _empty() -> list[MediaCard]:
    return []


@router.get("/search", response_model=list[MediaCard])
async def search(
    q: str = Query(min_length=1),
    type: str = Query("all", pattern="^(all|anime|movie|tv)$"),
    page: int = Query(1, ge=1, le=50),
    godchair_adult: str | None = Cookie(None),
) -> list[MediaCard]:
    adult = VAULT_ENABLED and godchair_adult == "1"
    key = f"search:{type}:{page}:{adult}:{q.lower()}"

    async def build() -> list[MediaCard]:
        tasks: list[Awaitable[list[MediaCard]]] = []
        if type in {"all", "anime"}:
            tasks.append(
                _safe(
                    anilist.list_media(
                        sort=["SEARCH_MATCH"], search=q, page=page, per_page=24, include_adult=adult
                    )
                )
            )
        if tmdb_enabled() and type in {"all", "movie", "tv"}:
            tasks.append(_safe(tmdb.search(q, None if type == "all" else type, page=page)))
        results: list[MediaCard] = []
        for chunk in await asyncio.gather(*tasks):
            results.extend(chunk)
        return results

    return await cache.resolve(key, build)


@router.get("/browse", response_model=list[MediaCard])
async def browse(
    type: str = Query("anime", pattern="^(anime|movie|tv)$"),
    sort: str = Query("popular", pattern="^(popular|trending|top|newest)$"),
    genre: str | None = None,
    page: int = Query(1, ge=1, le=50),
) -> list[MediaCard]:
    key = f"browse:{type}:{sort}:{genre}:{page}"

    async def build() -> list[MediaCard]:
        if type == "anime":
            sorts = {
                "popular": ["POPULARITY_DESC"],
                "trending": ["TRENDING_DESC"],
                "top": ["SCORE_DESC"],
                "newest": ["START_DATE_DESC"],
            }[sort]
            return await anilist.list_media(sort=sorts, page=page, per_page=24, genre=genre)
        if not tmdb_enabled():
            raise HTTPException(status_code=503, detail="TMDB_API_KEY is not configured")
        if sort == "trending":
            return await tmdb.trending(type)
        sort_by = {
            "popular": "popularity.desc",
            "top": "vote_average.desc",
            "newest": "primary_release_date.desc" if type == "movie" else "first_air_date.desc",
        }[sort]
        filters: dict[str, Any] = {"vote_count.gte": 200} if sort == "top" else {}
        if genre:
            filters["with_genres"] = genre
        return await tmdb.discover(type, sort_by=sort_by, page=page, **filters)

    return await cache.resolve(key, build)


@router.get("/genres")
async def genre_list(type: str = Query("anime", pattern="^(anime|movie|tv)$")) -> list[dict[str, Any]]:
    if type == "anime":
        return [
            {"id": name, "name": name}
            for name in (
                "Action", "Adventure", "Comedy", "Drama", "Ecchi", "Fantasy", "Horror",
                "Mahou Shoujo", "Mecha", "Music", "Mystery", "Psychological", "Romance",
                "Sci-Fi", "Slice of Life", "Sports", "Supernatural", "Thriller",
            )
        ]
    if not tmdb_enabled():
        return []
    return await cache.resolve(f"genres:{type}", lambda: tmdb.genres(type))


@router.get("/title/{media_type}/{media_id}", response_model=MediaDetail)
async def detail(media_type: str, media_id: str, region: str = "US") -> MediaDetail:
    if media_type not in {"anime", "movie", "tv"}:
        raise HTTPException(status_code=404, detail="Unknown media type")
    if not media_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid media id")

    async def build() -> MediaDetail:
        try:
            if media_type == "anime":
                return await anilist.get_detail(int(media_id))
            if not tmdb_enabled():
                raise HTTPException(status_code=503, detail="TMDB_API_KEY is not configured")
            return await tmdb.get_detail(media_type, int(media_id), region=region)
        except (anilist.AniListError, tmdb.TMDBError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    return await cache.resolve(f"detail:{media_type}:{media_id}:{region}", build)


@router.get("/title/tv/{tv_id}/season/{season_number}", response_model=list[Episode])
async def season_episodes(tv_id: int, season_number: int) -> list[Episode]:
    if not tmdb_enabled():
        raise HTTPException(status_code=503, detail="TMDB_API_KEY is not configured")
    try:
        return await cache.resolve(
            f"episodes:{tv_id}:{season_number}", lambda: tmdb.get_episodes(tv_id, season_number)
        )
    except tmdb.TMDBError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
