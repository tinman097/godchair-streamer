from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import httpx
import sqlite3

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def init_db():
    conn = sqlite3.connect("watch_history.db")
    cursor = conn.cursor()
    # Watch History Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS history (
            anime_id TEXT,
            episode_id TEXT,
            episode_num INTEGER,
            title TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Saved List / Bookmarks Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved (
            anime_id TEXT UNIQUE,
            title TEXT,
            image TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

init_db()

@app.get("/search")
async def search(query: str = Query(...)):
    async with httpx.AsyncClient() as client:
        res = await client.get(f"http://localhost:8000/search?query={query}")
        return res.json()

@app.get("/episodes/{anime_id}")
async def episodes(anime_id: str):
    async with httpx.AsyncClient() as client:
        res = await client.get(f"http://localhost:8000/episodes/{anime_id}")
        return res.json()

@app.get("/sources")
async def sources(episodeId: str = Query(...), provider: str = Query("miruro")):
    async with httpx.AsyncClient() as client:
        res = await client.get(f"http://localhost:8000/sources?episodeId={episodeId}&provider={provider}")
        return res.json()

@app.post("/history/save")
async def save_history(anime_id: str = Query(...), episode_id: str = Query(...), episode_num: int = Query(...), title: str = Query(...)):
    conn = sqlite3.connect("watch_history.db")
    cursor = conn.cursor()
    cursor.execute("INSERT INTO history (anime_id, episode_id, episode_num, title) VALUES (?, ?, ?, ?)", 
                   (anime_id, episode_id, episode_num, title))
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.get("/history")
async def get_history():
    conn = sqlite3.connect("watch_history.db")
    cursor = conn.cursor()
    cursor.execute("SELECT anime_id, episode_id, episode_num, title, timestamp FROM history ORDER BY timestamp DESC LIMIT 20")
    rows = cursor.fetchall()
    conn.close()
    return [{"anime_id": r[0], "episode_id": r[1], "episode_num": r[2], "title": r[3], "timestamp": r[4]} for r in rows]

@app.post("/saved/add")
async def add_saved(anime_id: str = Query(...), title: str = Query(...), image: str = Query("")):
    conn = sqlite3.connect("watch_history.db")
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO saved (anime_id, title, image) VALUES (?, ?, ?)", (anime_id, title, image))
    conn.commit()
    conn.close()
    return {"status": "saved"}

@app.get("/saved")
async def get_saved():
    conn = sqlite3.connect("watch_history.db")
    cursor = conn.cursor()
    cursor.execute("SELECT anime_id, title, image FROM saved ORDER BY timestamp DESC")
    rows = cursor.fetchall()
    conn.close()
    return [{"anime_id": r[0], "title": r[1], "image": r[2]} for r in rows]