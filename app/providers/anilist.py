from typing import Any

import httpx

from app.config import ANILIST_URL, HTTP_TIMEOUT
from app.models import Episode, MediaCard, MediaDetail

MEDIA_FIELDS = """
id
idMal
title { romaji english native }
description(asHtml: false)
coverImage { extraLarge large color }
bannerImage
averageScore
seasonYear
startDate { year }
format
status
episodes
duration
genres
isAdult
siteUrl
studios(isMain: true) { nodes { name } }
trailer { id site }
streamingEpisodes { title thumbnail url site }
"""

PAGE_QUERY = f"""
query (
  $page: Int, $perPage: Int, $sort: [MediaSort], $season: MediaSeason, $seasonYear: Int,
  $search: String, $genre: String, $format: MediaFormat, $isAdult: Boolean
) {{
  Page(page: $page, perPage: $perPage) {{
    pageInfo {{ currentPage hasNextPage total }}
    media(
      type: ANIME, sort: $sort, season: $season, seasonYear: $seasonYear,
      search: $search, genre: $genre, format: $format, isAdult: $isAdult
    ) {{
      {MEDIA_FIELDS}
    }}
  }}
}}
"""

DETAIL_QUERY = f"""
query ($id: Int) {{
  Media(id: $id, type: ANIME) {{
    {MEDIA_FIELDS}
    recommendations(sort: RATING_DESC, perPage: 12) {{
      nodes {{ mediaRecommendation {{ {MEDIA_FIELDS} }} }}
    }}
  }}
}}
"""


class AniListError(RuntimeError):
    pass


async def _post(query: str, variables: dict[str, Any]) -> dict[str, Any]:
    payload = {"query": query, "variables": {k: v for k, v in variables.items() if v is not None}}
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        response = await client.post(ANILIST_URL, json=payload)
    if response.status_code >= 400:
        raise AniListError(f"AniList responded with {response.status_code}")
    body = response.json()
    if body.get("errors"):
        raise AniListError(body["errors"][0].get("message", "AniList query failed"))
    return body["data"]


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    for tag, replacement in (("<br>", "\n"), ("<br/>", "\n"), ("<br />", "\n")):
        text = text.replace(tag, replacement)
    out: list[str] = []
    skip = False
    for char in text:
        if char == "<":
            skip = True
        elif char == ">":
            skip = False
        elif not skip:
            out.append(char)
    return "".join(out).strip() or None


def to_card(media: dict[str, Any]) -> MediaCard:
    titles = media.get("title") or {}
    return MediaCard(
        id=str(media["id"]),
        source="anilist",
        media_type="anime",
        title=titles.get("english") or titles.get("romaji") or titles.get("native") or "Unknown",
        original_title=titles.get("native") or titles.get("romaji"),
        poster=(media.get("coverImage") or {}).get("extraLarge") or (media.get("coverImage") or {}).get("large"),
        banner=media.get("bannerImage"),
        year=media.get("seasonYear") or (media.get("startDate") or {}).get("year"),
        score=(media["averageScore"] / 10) if media.get("averageScore") else None,
        format=media.get("format"),
        status=media.get("status"),
        episode_count=media.get("episodes"),
        genres=media.get("genres") or [],
        description=_clean(media.get("description")),
    )


def _episodes(media: dict[str, Any]) -> list[Episode]:
    streaming = media.get("streamingEpisodes") or []
    total = media.get("episodes") or len(streaming)
    episodes: list[Episode] = []
    for index in range(1, (total or 0) + 1):
        meta = streaming[index - 1] if index <= len(streaming) else None
        episodes.append(
            Episode(
                number=index,
                season=1,
                title=(meta or {}).get("title") or f"Episode {index}",
                still=(meta or {}).get("thumbnail"),
                runtime=media.get("duration"),
            )
        )
    return episodes


def to_detail(media: dict[str, Any]) -> MediaDetail:
    card = to_card(media)
    trailer = media.get("trailer") or {}
    trailer_url = None
    if trailer.get("id") and trailer.get("site") == "youtube":
        trailer_url = f"https://www.youtube.com/watch?v={trailer['id']}"
    recommendations = [
        to_card(node["mediaRecommendation"])
        for node in ((media.get("recommendations") or {}).get("nodes") or [])
        if node.get("mediaRecommendation")
    ]
    return MediaDetail(
        **card.model_dump(),
        episodes=_episodes(media),
        trailer=trailer_url,
        studios=[node["name"] for node in ((media.get("studios") or {}).get("nodes") or [])],
        runtime=media.get("duration"),
        watch_link=media.get("siteUrl"),
        recommendations=recommendations,
    )


async def list_media(
    *,
    sort: list[str],
    page: int = 1,
    per_page: int = 24,
    search: str | None = None,
    season: str | None = None,
    season_year: int | None = None,
    genre: str | None = None,
    media_format: str | None = None,
    include_adult: bool = False,
) -> list[MediaCard]:
    data = await _post(
        PAGE_QUERY,
        {
            "page": page,
            "perPage": per_page,
            "sort": sort,
            "search": search,
            "season": season,
            "seasonYear": season_year,
            "genre": genre,
            "format": media_format,
            "isAdult": None if include_adult else False,
        },
    )
    return [to_card(media) for media in data["Page"]["media"]]


async def get_detail(anime_id: int) -> MediaDetail:
    data = await _post(DETAIL_QUERY, {"id": anime_id})
    return to_detail(data["Media"])
