from typing import Literal

from pydantic import BaseModel

MediaType = Literal["anime", "movie", "tv"]


class MediaCard(BaseModel):
    """Normalized card shape shared by every provider."""

    id: str
    source: str
    media_type: MediaType
    title: str
    original_title: str | None = None
    poster: str | None = None
    banner: str | None = None
    year: int | None = None
    score: float | None = None
    format: str | None = None
    status: str | None = None
    episode_count: int | None = None
    genres: list[str] = []
    description: str | None = None


class Episode(BaseModel):
    number: int
    season: int | None = None
    title: str | None = None
    overview: str | None = None
    still: str | None = None
    air_date: str | None = None
    runtime: int | None = None


class Season(BaseModel):
    number: int
    name: str
    episode_count: int
    poster: str | None = None
    air_date: str | None = None


class WatchProvider(BaseModel):
    name: str
    logo: str | None = None
    kind: str  # stream | rent | buy


class MediaDetail(MediaCard):
    seasons: list[Season] = []
    episodes: list[Episode] = []
    trailer: str | None = None
    studios: list[str] = []
    runtime: int | None = None
    watch_link: str | None = None
    watch_providers: list[WatchProvider] = []
    recommendations: list[MediaCard] = []


class MediaRow(BaseModel):
    key: str
    title: str
    items: list[MediaCard]
