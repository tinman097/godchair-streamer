const cache = new Map();

async function request(path) {
    if (cache.has(path)) return cache.get(path);
    const promise = fetch(path, { credentials: "same-origin" })
        .then(async (res) => {
            if (!res.ok) {
                const body = await res.json().catch(() => ({}));
                throw new Error(body.detail || `Request failed (${res.status})`);
            }
            return res.json();
        })
        .catch((err) => {
            cache.delete(path);
            throw err;
        });
    cache.set(path, promise);
    return promise;
}

const qs = (params) =>
    Object.entries(params)
        .filter(([, value]) => value !== undefined && value !== null && value !== "")
        .map(([key, value]) => `${key}=${encodeURIComponent(value)}`)
        .join("&");

export const api = {
    health: () => request("/api/health"),
    home: () => request("/api/home"),
    rows: (type) => request(`/api/rows?${qs({ type })}`),
    spotlight: () => request("/api/spotlight"),
    search: (q, type = "all", page = 1) => request(`/api/search?${qs({ q, type, page })}`),
    browse: (type, sort, genre, page = 1) => request(`/api/browse?${qs({ type, sort, genre, page })}`),
    genres: (type) => request(`/api/genres?${qs({ type })}`),
    detail: (mediaType, id) => request(`/api/title/${mediaType}/${id}`),
    seasonEpisodes: (tvId, season) => request(`/api/title/tv/${tvId}/season/${season}`),
};
