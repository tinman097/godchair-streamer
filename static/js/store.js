const KEY = "godchair:v1";

function read() {
    try {
        return JSON.parse(localStorage.getItem(KEY)) || { watchlist: [], progress: {} };
    } catch {
        return { watchlist: [], progress: {} };
    }
}

function write(state) {
    localStorage.setItem(KEY, JSON.stringify(state));
}

const uid = (item) => `${item.media_type}:${item.id}`;

export const store = {
    watchlist: () => read().watchlist,

    inWatchlist(item) {
        return read().watchlist.some((entry) => uid(entry) === uid(item));
    },

    toggleWatchlist(item) {
        const state = read();
        const key = uid(item);
        const existing = state.watchlist.findIndex((entry) => uid(entry) === key);
        if (existing >= 0) {
            state.watchlist.splice(existing, 1);
        } else {
            state.watchlist.unshift({
                id: item.id,
                media_type: item.media_type,
                title: item.title,
                poster: item.poster,
                year: item.year,
                score: item.score,
                format: item.format,
            });
        }
        write(state);
        return existing < 0;
    },

    progress: () => read().progress,

    episodeWatched(item, season, episode) {
        const entry = read().progress[uid(item)];
        return Boolean(entry && entry.episodes.includes(`${season || 1}x${episode}`));
    },

    markEpisode(item, season, episode) {
        const state = read();
        const key = uid(item);
        const entry = state.progress[key] || {
            id: item.id,
            media_type: item.media_type,
            title: item.title,
            poster: item.poster,
            episodes: [],
        };
        const stamp = `${season || 1}x${episode}`;
        const index = entry.episodes.indexOf(stamp);
        if (index >= 0) entry.episodes.splice(index, 1);
        else entry.episodes.push(stamp);
        entry.last = stamp;
        entry.updated = Date.now();
        entry.title = item.title;
        entry.poster = item.poster;
        if (entry.episodes.length === 0) delete state.progress[key];
        else state.progress[key] = entry;
        write(state);
        return index < 0;
    },

    continueWatching() {
        return Object.values(read().progress)
            .sort((a, b) => (b.updated || 0) - (a.updated || 0))
            .slice(0, 20);
    },
};
