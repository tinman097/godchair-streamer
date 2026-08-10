# Godchair Streamer

A discovery front-end for **anime, movies and TV shows** — a single catalog with a modern
HiAnime/Miruro-style interface: spotlight carousel, trending rows, genre browsing,
instant search, per-title detail pages with episode lists, a personal watchlist and
watched-episode tracking.

Godchair aggregates **metadata only**. Anime data comes from
[AniList](https://anilist.co); movies and TV come from [TMDB](https://www.themoviedb.org).
Playback links point to the official streaming providers TMDB reports for your region —
no media is hosted or proxied by this app.

## Features

- Spotlight hero carousel with auto-rotation
- Home rows: trending anime, trending movies, trending TV, current season, top rated
- Browse pages per media type with sort (popular / trending / top / newest) and genre filters
- Multi-source search with debounced type-ahead suggestions
- Detail pages: synopsis, facts, trailer, genres, recommendations
  - Anime → full episode list
  - TV → season picker with per-season episodes (titles, stills, air dates)
  - Movies → "where to watch" provider list
- Watchlist + continue-watching, stored client-side in `localStorage`
- Responsive layout, keyboard shortcuts (`/` focuses search), skeleton loading states

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # add your TMDB key
export $(grep -v '^#' .env | xargs)
uvicorn app.main:app --reload
```

Then open http://localhost:8000.

Anime works with no configuration. Movies and TV need a free
[TMDB API key](https://www.themoviedb.org/settings/api) in `TMDB_API_KEY`; without it those
sections are hidden and their endpoints return `503`.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `TMDB_API_KEY` | _(empty)_ | Enables movies and TV shows |
| `CACHE_TTL_SECONDS` | `300` | In-process cache TTL for upstream responses |
| `HTTP_TIMEOUT` | `15` | Upstream request timeout (seconds) |
| `VAULT_ENABLED` | `false` | Enables the legacy adult-content gate |
| `VAULT_KEY_CODE` | `shadow-monarch-access` | Unlock code for that gate |

## API

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | Provider availability |
| `GET /api/home` | Home rows |
| `GET /api/spotlight` | Hero carousel items |
| `GET /api/search?q=&type=all\|anime\|movie\|tv` | Cross-provider search |
| `GET /api/browse?type=&sort=&genre=&page=` | Filtered listings |
| `GET /api/genres?type=` | Genre list for a media type |
| `GET /api/title/{anime\|movie\|tv}/{id}` | Full detail payload |
| `GET /api/title/tv/{id}/season/{n}` | Episodes of a TV season |

Interactive docs are served at `/docs`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests stub the providers, so they run without network access or an API key.
