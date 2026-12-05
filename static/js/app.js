import { api } from "./api.js";
import { store } from "./store.js";
import {
    bindRowNav,
    cardHtml,
    categoryTilesHtml,
    emptyHtml,
    errorHtml,
    escapeHtml,
    gridHtml,
    rowHtml,
    skeletonRows,
    typeLabel,
} from "./components.js";

const view = document.getElementById("view");
const searchInput = document.getElementById("searchInput");
const suggestions = document.getElementById("suggestions");
const nav = document.querySelector(".main-nav");
let heroTimer = null;

/* ---------------- routing ---------------- */

function navigate(href, replace = false) {
    if (replace) history.replaceState({}, "", href);
    else history.pushState({}, "", href);
    render();
}

function setActiveNav(key) {
    nav.querySelectorAll("a").forEach((link) => link.classList.toggle("active", link.dataset.nav === key));
}

document.addEventListener("click", (event) => {
    const link = event.target.closest("a[data-link]");
    if (link) {
        event.preventDefault();
        nav.classList.remove("open");
        navigate(link.getAttribute("href"));
        return;
    }
    const card = event.target.closest("[data-href]");
    if (card && view.contains(card)) navigate(card.dataset.href);
    if (!event.target.closest(".search-box")) hideSuggestions();
});

document.addEventListener("keydown", (event) => {
    const card = event.target.closest?.(".card");
    if (card && event.key === "Enter") navigate(card.dataset.href);
    if (event.key === "/" && document.activeElement !== searchInput) {
        event.preventDefault();
        searchInput.focus();
    }
    if (event.key === "Escape") hideSuggestions();
});

window.addEventListener("popstate", render);

document.getElementById("navToggle").addEventListener("click", (event) => {
    const open = nav.classList.toggle("open");
    event.currentTarget.setAttribute("aria-expanded", String(open));
});

/* ---------------- search ---------------- */

let searchTimer = null;

searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    const q = searchInput.value.trim();
    if (q.length < 2) return hideSuggestions();
    searchTimer = setTimeout(async () => {
        try {
            const results = await api.search(q, "all");
            renderSuggestions(results.slice(0, 8));
        } catch {
            hideSuggestions();
        }
    }, 280);
});

searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
        const q = searchInput.value.trim();
        if (!q) return;
        hideSuggestions();
        navigate(`/search?q=${encodeURIComponent(q)}`);
    }
});

function renderSuggestions(items) {
    if (!items.length) return hideSuggestions();
    suggestions.innerHTML = items
        .map(
            (item) => `
            <button class="suggestion" data-href="/title/${item.media_type}/${item.id}">
                <img loading="lazy" src="${escapeHtml(item.poster || "")}" alt="">
                <span>
                    <span class="suggestion-title">${escapeHtml(item.title)}</span><br>
                    <span class="suggestion-meta">${typeLabel(item.media_type)}${item.year ? ` • ${item.year}` : ""}</span>
                </span>
            </button>`
        )
        .join("");
    suggestions.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
    suggestions.querySelectorAll(".suggestion").forEach((node) =>
        node.addEventListener("click", () => {
            hideSuggestions();
            searchInput.value = "";
            navigate(node.dataset.href);
        })
    );
}

function hideSuggestions() {
    suggestions.hidden = true;
    suggestions.innerHTML = "";
    searchInput.setAttribute("aria-expanded", "false");
}

/* ---------------- views ---------------- */

function heroHtml(items) {
    const slides = items
        .map(
            (item, index) => `
        <div class="hero" data-slide="${index}" ${index ? 'hidden' : ""}>
            <div class="hero-bg" style="background-image:url('${escapeHtml(item.banner || item.poster || "")}')"></div>
            <div class="hero-content">
                <span class="hero-badge">#${index + 1} Spotlight • ${typeLabel(item.media_type)}</span>
                <h1>${escapeHtml(item.title)}</h1>
                <div class="hero-meta">
                    ${item.year ? `<span>${item.year}</span>` : ""}
                    ${item.score ? `<span>★ ${item.score.toFixed(1)}</span>` : ""}
                    ${item.format ? `<span>${escapeHtml(item.format)}</span>` : ""}
                    ${item.episode_count ? `<span>${item.episode_count} episodes</span>` : ""}
                </div>
                <p>${escapeHtml((item.description || "").slice(0, 320))}</p>
                <div class="hero-actions">
                    <button class="btn btn-primary" data-href="/title/${item.media_type}/${item.id}">▶ View details</button>
                </div>
            </div>
        </div>`
        )
        .join("");
    const dots = items.map((_, index) => `<button data-dot="${index}" class="${index ? "" : "active"}"></button>`).join("");
    return `<div class="hero-carousel">${slides}<div class="hero-dots">${dots}</div></div>`;
}

function startHero(root) {
    clearInterval(heroTimer);
    const slides = [...root.querySelectorAll("[data-slide]")];
    const dots = [...root.querySelectorAll("[data-dot]")];
    if (slides.length < 2) return;
    let current = 0;
    const show = (index) => {
        slides.forEach((slide, i) => (slide.hidden = i !== index));
        dots.forEach((dot, i) => dot.classList.toggle("active", i === index));
        current = index;
    };
    dots.forEach((dot, index) =>
        dot.addEventListener("click", () => {
            show(index);
            clearInterval(heroTimer);
            heroTimer = setInterval(() => show((current + 1) % slides.length), 8000);
        })
    );
    heroTimer = setInterval(() => show((current + 1) % slides.length), 8000);
}

async function renderHome(params) {
    setActiveNav("home");
    const type = CATEGORY_COPY[params.get("type")] ? params.get("type") : "all";
    const q = (params.get("q") || "").trim();

    view.innerHTML = `<div class="skeleton" style="height:420px;border-radius:18px;margin:18px 0"></div>${skeletonRows(3)}`;
    try {
        const spotlightPromise = type === "all" ? api.spotlight() : null;
        const rows = type === "all" ? await api.home() : await api.rows(type);
        const spotlight = spotlightPromise ? await spotlightPromise : (rows[0]?.items || []).slice(0, 6);
        const continueRow = store.continueWatching();
        const watchlist = store.watchlist();

        view.innerHTML =
            heroHtml(spotlight.slice(0, 6)) +
            categoryTilesHtml(type) +
            (type === "all" ? "" : categoryToolbarHtml(type, q)) +
            (continueRow.length
                ? rowHtml({ key: "continue", title: "Continue Watching", items: continueRow.map(toCard) })
                : "") +
            (watchlist.length ? rowHtml({ key: "mylist", title: "My List", items: watchlist }) : "") +
            `<div id="homeRows">${rows.map(rowHtml).join("")}</div>`;

        startHero(view);
        bindRowNav(view);
        if (type !== "all") bindCategoryToolbar(type, q);
    } catch (error) {
        const failed = CATEGORY_COPY[type]?.title || "the catalog";
        view.innerHTML =
            categoryTilesHtml(type) +
            (/TMDB_API_KEY/.test(error.message)
                ? `<div class="notice">${failed} need a free TMDB API key. Set <code>TMDB_API_KEY</code> in your environment and restart the server.</div>`
                : errorHtml(`Could not load ${failed}: ${error.message}`));
    }
}

function categoryToolbarHtml(type, q) {
    const copy = CATEGORY_COPY[type];
    return `
        <section class="category-header">
            <h1>${copy.title}</h1>
            <p>${escapeHtml(copy.blurb)}</p>
            <form class="category-search" id="categorySearch">
                <input type="search" name="q" value="${escapeHtml(q)}" placeholder="Search ${copy.title.toLowerCase()}…"
                       aria-label="Search ${copy.title}">
                <button class="btn btn-primary" type="submit">Search</button>
                ${q ? `<a class="btn btn-ghost" href="/?type=${type}" data-link>Clear</a>` : ""}
            </form>
            <div class="category-links">
                <a class="btn btn-ghost" href="/browse?type=${type}" data-link>Browse all with filters →</a>
            </div>
        </section>`;
}

async function bindCategoryToolbar(type, q) {
    view.querySelector("#categorySearch").addEventListener("submit", (event) => {
        event.preventDefault();
        const value = new FormData(event.currentTarget).get("q").toString().trim();
        navigate(value ? `/?type=${type}&q=${encodeURIComponent(value)}` : `/?type=${type}`);
    });

    if (!q) return;
    const rowsHost = view.querySelector("#homeRows");
    rowsHost.innerHTML = skeletonRows(1);
    try {
        const items = await api.search(q, type);
        rowsHost.innerHTML = `<section class="section">
            <div class="section-head"><h2>${CATEGORY_COPY[type].title} matching “${escapeHtml(q)}”</h2></div>
            ${gridHtml(items)}</section>`;
    } catch (error) {
        rowsHost.innerHTML = errorHtml(error.message);
    }
}

const toCard = (entry) => ({
    id: entry.id,
    media_type: entry.media_type,
    title: entry.title,
    poster: entry.poster,
    year: entry.year || null,
    score: entry.score || null,
    format: entry.format || null,
    episode_count: null,
});

const CATEGORY_COPY = {
    anime: { title: "Anime", blurb: "Seasonal simulcasts, long-running classics and anime films." },
    movie: { title: "Movies", blurb: "Blockbusters, indies and everything currently in cinemas." },
    tv: { title: "TV Shows", blurb: "Series with full season and episode guides." },
};

async function renderBrowse(params) {
    const type = params.get("type") || "anime";
    const sort = params.get("sort") || "popular";
    const genre = params.get("genre") || "";
    setActiveNav(type);

    view.innerHTML = `
        <section class="section">
            <div class="section-head"><h2>Browse ${typeLabel(type)}</h2></div>
            <div class="chips" id="typeChips">
                ${["anime", "movie", "tv"]
                    .map(
                        (value) =>
                            `<button class="chip ${value === type ? "active" : ""}" data-type="${value}">${typeLabel(value)}</button>`
                    )
                    .join("")}
            </div>
            <div class="chips" id="sortChips">
                ${["popular", "trending", "top", "newest"]
                    .map(
                        (value) =>
                            `<button class="chip ${value === sort ? "active" : ""}" data-sort="${value}">${value[0].toUpperCase() + value.slice(1)}</button>`
                    )
                    .join("")}
            </div>
            <div class="chips" id="genreChips"></div>
            <div id="browseResults">${skeletonRows(1)}</div>
        </section>`;

    const update = (patch) => {
        const next = new URLSearchParams({ type, sort, genre, ...patch });
        [...next.entries()].forEach(([key, value]) => !value && next.delete(key));
        navigate(`/browse?${next.toString()}`);
    };
    view.querySelectorAll("[data-type]").forEach((chip) =>
        chip.addEventListener("click", () => update({ type: chip.dataset.type, genre: "" }))
    );
    view.querySelectorAll("[data-sort]").forEach((chip) =>
        chip.addEventListener("click", () => update({ sort: chip.dataset.sort }))
    );

    api.genres(type)
        .then((list) => {
            const container = view.querySelector("#genreChips");
            if (!container) return;
            container.innerHTML =
                `<button class="chip ${genre ? "" : "active"}" data-genre="">All genres</button>` +
                list
                    .map(
                        (entry) =>
                            `<button class="chip ${String(entry.id) === genre ? "active" : ""}" data-genre="${escapeHtml(entry.id)}">${escapeHtml(entry.name)}</button>`
                    )
                    .join("");
            container.querySelectorAll("[data-genre]").forEach((chip) =>
                chip.addEventListener("click", () => update({ genre: chip.dataset.genre }))
            );
        })
        .catch(() => {});

    try {
        const items = await api.browse(type, sort, genre);
        view.querySelector("#browseResults").innerHTML = gridHtml(items);
    } catch (error) {
        view.querySelector("#browseResults").innerHTML = /TMDB_API_KEY/.test(error.message)
            ? `<div class="notice">Movies and TV shows need a free TMDB API key. Set <code>TMDB_API_KEY</code> in your environment and restart the server.</div>`
            : errorHtml(error.message);
    }
}

async function renderSearch(params) {
    const q = params.get("q") || "";
    const type = params.get("type") || "all";
    setActiveNav(null);
    searchInput.value = q;
    if (!q) {
        view.innerHTML = emptyHtml("Search Godchair", "Type a title to find anime, movies or TV shows.");
        return;
    }
    view.innerHTML = `
        <section class="section">
            <div class="section-head"><h2>Results for “${escapeHtml(q)}”</h2></div>
            <div class="chips">
                ${["all", "anime", "movie", "tv"]
                    .map(
                        (value) =>
                            `<button class="chip ${value === type ? "active" : ""}" data-stype="${value}">${value === "all" ? "All" : typeLabel(value)}</button>`
                    )
                    .join("")}
            </div>
            <div id="searchResults">${skeletonRows(1)}</div>
        </section>`;
    view.querySelectorAll("[data-stype]").forEach((chip) =>
        chip.addEventListener("click", () =>
            navigate(`/search?q=${encodeURIComponent(q)}&type=${chip.dataset.stype}`)
        )
    );
    try {
        const items = await api.search(q, type);
        view.querySelector("#searchResults").innerHTML = gridHtml(items);
    } catch (error) {
        view.querySelector("#searchResults").innerHTML = errorHtml(error.message);
    }
}

function renderWatchlist() {
    setActiveNav("watchlist");
    const items = store.watchlist();
    const progress = store.continueWatching();
    view.innerHTML = `
        <section class="section">
            <div class="section-head"><h2>My List</h2></div>
            ${items.length ? gridHtml(items) : emptyHtml("Your list is empty", "Add titles with the + button on any detail page.")}
        </section>
        ${
            progress.length
                ? `<section class="section"><div class="section-head"><h2>Continue Watching</h2></div>${gridHtml(progress.map(toCard))}</section>`
                : ""
        }`;
}

function factsHtml(detail) {
    const facts = [
        ["Type", typeLabel(detail.media_type)],
        ["Format", detail.format],
        ["Status", detail.status],
        ["Year", detail.year],
        ["Score", detail.score ? `★ ${detail.score.toFixed(1)}` : null],
        ["Episodes", detail.episode_count],
        ["Runtime", detail.runtime ? `${detail.runtime} min` : null],
        ["Studios", detail.studios?.length ? detail.studios.join(", ") : null],
    ].filter(([, value]) => value !== null && value !== undefined && value !== "");
    return `<dl class="facts">${facts
        .map(([label, value]) => `<div class="fact"><dt>${label}</dt><dd>${escapeHtml(value)}</dd></div>`)
        .join("")}</dl>`;
}

function episodeHtml(detail, episode) {
    const watched = store.episodeWatched(detail, episode.season, episode.number);
    return `
        <article class="episode ${watched ? "watched" : ""}" data-episode="${episode.number}" data-season="${episode.season || 1}">
            ${
                episode.still
                    ? `<img class="episode-thumb" loading="lazy" src="${escapeHtml(episode.still)}" alt="">`
                    : `<div class="episode-thumb">EP ${episode.number}</div>`
            }
            <div>
                <div class="episode-num">Episode ${episode.number}${watched ? " • watched" : ""}</div>
                <div class="episode-title">${escapeHtml(episode.title || `Episode ${episode.number}`)}</div>
                <div class="episode-meta">${[episode.air_date, episode.runtime ? `${episode.runtime} min` : null]
                    .filter(Boolean)
                    .join(" • ")}</div>
            </div>
        </article>`;
}

function bindEpisodes(detail, container) {
    container.querySelectorAll(".episode").forEach((node) =>
        node.addEventListener("click", () => {
            const watched = store.markEpisode(detail, Number(node.dataset.season), Number(node.dataset.episode));
            node.classList.toggle("watched", watched);
            node.querySelector(".episode-num").textContent = `Episode ${node.dataset.episode}${watched ? " • watched" : ""}`;
        })
    );
}

async function renderDetail(mediaType, id) {
    setActiveNav(mediaType === "anime" ? "anime" : mediaType);
    view.innerHTML = skeletonRows(2);
    let detail;
    try {
        detail = await api.detail(mediaType, id);
    } catch (error) {
        view.innerHTML = errorHtml(`Could not load this title: ${error.message}`);
        return;
    }

    const inList = store.inWatchlist(detail);
    view.innerHTML = `
        <div class="detail-hero">
            <div class="hero-bg" style="background-image:url('${escapeHtml(detail.banner || detail.poster || "")}')"></div>
            <div class="detail-inner">
                <img class="detail-poster" src="${escapeHtml(detail.poster || "")}" alt="${escapeHtml(detail.title)}">
                <div>
                    <h1 class="detail-title">${escapeHtml(detail.title)}</h1>
                    <p class="detail-sub">${escapeHtml(
                        [detail.original_title, detail.year, typeLabel(detail.media_type)].filter(Boolean).join(" • ")
                    )}</p>
                    <div class="chips">${(detail.genres || [])
                        .map((genre) => `<span class="chip">${escapeHtml(genre)}</span>`)
                        .join("")}</div>
                    <p class="detail-overview">${escapeHtml(detail.description || "No synopsis available.")}</p>
                    <div class="hero-actions">
                        <button class="btn btn-primary" id="watchlistBtn">${inList ? "✓ In My List" : "+ Add to My List"}</button>
                        ${detail.trailer ? `<a class="btn btn-ghost" href="${escapeHtml(detail.trailer)}" target="_blank" rel="noopener">▶ Trailer</a>` : ""}
                        ${detail.watch_link ? `<a class="btn btn-ghost" href="${escapeHtml(detail.watch_link)}" target="_blank" rel="noopener">Where to watch</a>` : ""}
                    </div>
                    ${factsHtml(detail)}
                    ${
                        detail.watch_providers?.length
                            ? `<div class="providers">${detail.watch_providers
                                  .map(
                                      (provider) =>
                                          `<span class="provider">${provider.logo ? `<img src="${escapeHtml(provider.logo)}" alt="">` : ""}${escapeHtml(provider.name)} <em>(${provider.kind})</em></span>`
                                  )
                                  .join("")}</div>`
                            : ""
                    }
                </div>
            </div>
        </div>
        <section class="section" id="episodesSection"></section>
        <section class="section" id="recsSection"></section>`;

    document.getElementById("watchlistBtn").addEventListener("click", (event) => {
        const added = store.toggleWatchlist(detail);
        event.currentTarget.textContent = added ? "✓ In My List" : "+ Add to My List";
    });

    renderEpisodesSection(detail);

    if (detail.recommendations?.length) {
        document.getElementById("recsSection").innerHTML =
            `<div class="section-head"><h2>You might also like</h2></div>` +
            `<div class="row-wrap"><button class="row-nav prev">‹</button><div class="row">${detail.recommendations
                .map(cardHtml)
                .join("")}</div><button class="row-nav next">›</button></div>`;
        bindRowNav(view);
    }
}

async function renderEpisodesSection(detail) {
    const section = document.getElementById("episodesSection");
    if (detail.media_type === "movie") {
        section.innerHTML = `<div class="notice">Movies have no episode list. Use “Where to watch” for official streaming options.</div>`;
        return;
    }
    if (detail.media_type === "anime") {
        if (!detail.episodes.length) {
            section.innerHTML = `<div class="notice">No episode data available yet for this title.</div>`;
            return;
        }
        section.innerHTML = `<div class="section-head"><h2>Episodes (${detail.episodes.length})</h2></div>
            <div class="episode-list">${detail.episodes.map((ep) => episodeHtml(detail, ep)).join("")}</div>`;
        bindEpisodes(detail, section);
        return;
    }

    const seasons = detail.seasons || [];
    if (!seasons.length) {
        section.innerHTML = `<div class="notice">No season data available for this show.</div>`;
        return;
    }
    section.innerHTML = `<div class="section-head"><h2>Episodes</h2></div>
        <div class="ep-pager">${seasons
            .map(
                (season, index) =>
                    `<button class="chip ${index === 0 ? "active" : ""}" data-season="${season.number}">${escapeHtml(season.name)}</button>`
            )
            .join("")}</div>
        <div id="episodeList">${skeletonRows(1)}</div>`;

    const loadSeason = async (seasonNumber) => {
        const list = section.querySelector("#episodeList");
        list.innerHTML = skeletonRows(1);
        try {
            const episodes = await api.seasonEpisodes(detail.id, seasonNumber);
            list.innerHTML = `<div class="episode-list">${episodes.map((ep) => episodeHtml(detail, ep)).join("")}</div>`;
            bindEpisodes(detail, list);
        } catch (error) {
            list.innerHTML = errorHtml(error.message);
        }
    };

    section.querySelectorAll("[data-season]").forEach((chip) =>
        chip.addEventListener("click", () => {
            section.querySelectorAll("[data-season]").forEach((other) => other.classList.remove("active"));
            chip.classList.add("active");
            loadSeason(Number(chip.dataset.season));
        })
    );
    loadSeason(seasons[0].number);
}

/* ---------------- bootstrap ---------------- */

function render() {
    clearInterval(heroTimer);
    window.scrollTo({ top: 0 });
    const { pathname, search } = window.location;
    const params = new URLSearchParams(search);
    const detailMatch = pathname.match(/^\/title\/(anime|movie|tv)\/(\d+)$/);
    const categoryMatch = pathname.match(/^\/category\/(anime|movie|tv)$/);

    if (detailMatch) return renderDetail(detailMatch[1], detailMatch[2]);
    // Categories live on the home page; keep old /category/<type> links working.
    if (categoryMatch) return navigate(`/?type=${categoryMatch[1]}${search.replace(/^\?/, "&")}`, true);
    if (pathname === "/browse") return renderBrowse(params);
    if (pathname === "/search") return renderSearch(params);
    if (pathname === "/watchlist") return renderWatchlist();
    return renderHome(params);
}

api.health()
    .then((health) => {
        if (!health.providers.tmdb) {
            document.querySelectorAll('[data-nav="movie"], [data-nav="tv"]').forEach((link) => {
                link.title = "Set TMDB_API_KEY to enable movies and TV shows";
            });
        }
    })
    .catch(() => {});

render();
