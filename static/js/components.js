export const escapeHtml = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
    }[char]));

export const typeLabel = (type) => ({ anime: "Anime", movie: "Movie", tv: "TV" }[type] || type);

const placeholder =
    "data:image/svg+xml;utf8," +
    encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="450"><rect width="100%" height="100%" fill="#171a2b"/></svg>'
    );

export function cardHtml(item) {
    const meta = [item.year, item.format, item.episode_count ? `${item.episode_count} eps` : null]
        .filter(Boolean)
        .join(" • ");
    return `
        <article class="card" data-href="/title/${item.media_type}/${item.id}" tabindex="0" role="link"
                 aria-label="${escapeHtml(item.title)}">
            <div class="card-poster">
                <img loading="lazy" src="${escapeHtml(item.poster || placeholder)}" alt="${escapeHtml(item.title)}">
                <div class="card-badges">
                    <span class="badge badge-${item.media_type}">${typeLabel(item.media_type)}</span>
                </div>
                ${item.score ? `<span class="badge badge-score">★ ${item.score.toFixed(1)}</span>` : ""}
            </div>
            <h3 class="card-title">${escapeHtml(item.title)}</h3>
            <p class="card-meta">${escapeHtml(meta || "—")}</p>
        </article>`;
}

export function rowHtml(row) {
    return `
        <section class="section">
            <div class="section-head">
                <h2>${escapeHtml(row.title)}</h2>
            </div>
            <div class="row-wrap">
                <button class="row-nav prev" aria-label="Scroll left">‹</button>
                <div class="row">${row.items.map(cardHtml).join("")}</div>
                <button class="row-nav next" aria-label="Scroll right">›</button>
            </div>
        </section>`;
}

const CATEGORIES = [
    { type: "anime", label: "Anime", blurb: "Seasonal simulcasts, classics and movies", icon: "⚔️" },
    { type: "movie", label: "Movies", blurb: "Blockbusters, indies and everything new", icon: "🎬" },
    { type: "tv", label: "TV Shows", blurb: "Series, seasons and episode guides", icon: "📺" },
];

export function categoryTilesHtml(active = "all") {
    const tiles = CATEGORIES.map(
        (category) => `
        <a class="category-tile category-${category.type}${active === category.type ? " active" : ""}"
           href="${active === category.type ? "/" : `/?type=${category.type}`}" data-link
           aria-current="${active === category.type ? "true" : "false"}">
            <span class="category-icon">${category.icon}</span>
            <span class="category-label">${category.label}</span>
            <span class="category-blurb">${escapeHtml(category.blurb)}</span>
        </a>`
    ).join("");

    return `
        <section class="section">
            <div class="section-head">
                <h2>${active === "all" ? "Browse by category" : "Switch category"}</h2>
                ${active === "all" ? "" : '<a class="row-more" href="/" data-link>Show everything</a>'}
            </div>
            <div class="category-tiles">${tiles}</div>
        </section>`;
}

export function gridHtml(items) {
    if (!items.length) return emptyHtml("Nothing found", "Try a different title, type or filter.");
    return `<div class="grid">${items.map(cardHtml).join("")}</div>`;
}

export function skeletonRows(count = 3) {
    const cards = Array.from({ length: 8 }, () => '<div class="skeleton skeleton-card"></div>').join("");
    return Array.from(
        { length: count },
        () => `<section class="section"><div class="skeleton" style="height:22px;width:200px;margin-bottom:14px"></div>
                <div class="grid">${cards}</div></section>`
    ).join("");
}

export function emptyHtml(title, message) {
    return `<div class="empty"><h3>${escapeHtml(title)}</h3><p>${escapeHtml(message)}</p></div>`;
}

export function errorHtml(message) {
    return `<div class="notice error">${escapeHtml(message)}</div>`;
}

export function bindRowNav(root) {
    root.querySelectorAll(".row-wrap").forEach((wrap) => {
        const row = wrap.querySelector(".row");
        wrap.querySelector(".prev").addEventListener("click", () =>
            row.scrollBy({ left: -row.clientWidth * 0.85, behavior: "smooth" })
        );
        wrap.querySelector(".next").addEventListener("click", () =>
            row.scrollBy({ left: row.clientWidth * 0.85, behavior: "smooth" })
        );
    });
}
