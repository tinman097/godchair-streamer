from fastapi import FastAPI, Response, Cookie, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import httpx
import os

app = FastAPI()

if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

SECRET_KEY_CODE = "shadow-monarch-access"

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    index_path = os.path.join("templates", "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Godchair System Online</h1>"

@app.get("/gate/unlock/{secret_pass}")
async def unlock_hidden_vault(secret_pass: str):
    if secret_pass == SECRET_KEY_CODE:
        response = RedirectResponse(url="/vault/restricted-archive", status_code=303)
        response.set_cookie(key="godchair_hidden_auth", value="authorized", httponly=True, secure=True)
        return response
    raise HTTPException(status_code=404, detail="Not Found")

# Main Site Search (Standard Anime)
@app.get("/api/search")
async def search_anime(query: str):
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"https://api.ani-api.com/v1/anime?title={query}")
            return response.json()
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

# Dedicated 18+ Vault Route (Locked behind your secret cookie)
@app.get("/vault/restricted-archive", response_class=HTMLResponse)
async def hidden_vault_page(godchair_hidden_auth: str = Cookie(None)):
    if godchair_hidden_auth != "authorized":
        raise HTTPException(status_code=404, detail="Not Found")
    
    return """
    <html>
        <head>
            <title>[RESTRICTED] Gate Vault</title>
            <link rel="stylesheet" href="/static/css/godchair-theme.css">
        </head>
        <body style="background: #090a0f; color: #ff3366; text-align: center; padding-top: 50px; font-family: 'Segoe UI', sans-serif;">
            <div style="max-width: 800px; margin: auto; background: #11131c; border: 1px solid #ff3366; padding: 30px; box-shadow: 0 0 25px rgba(255, 51, 102, 0.2);">
                <h1 style="color: #ff3366; text-shadow: 0 0 10px rgba(255, 51, 102, 0.6);">⚠️ [RESTRICTED ARCHIVE] ⚠️</h1>
                <p style="color: #f8f9fa;">Authorized Shadow Monarch access confirmed.</p>
                
                <div style="margin-top: 25px; display: flex; gap: 10px;">
                    <input type="text" id="vaultSearchInput" placeholder="Search restricted archive..." style="flex: 1; padding: 12px; background: #090a0f; border: 1px solid #ff3366; color: #f8f9fa; border-radius: 4px;">
                    <button onclick="searchVault()" style="background: #ff3366; border: none; color: white; padding: 0 20px; font-weight: bold; cursor: pointer; border-radius: 4px;">Search Vault</button>
                </div>

                <div id="vaultResults" style="margin-top: 25px; display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 15px; text-align: left;">
                </div>

                <br><br>
                <a href="/" style="color: #3a86ff; text-decoration: none; font-weight: bold;">← Return to Main Gate</a>
            </div>

            <script>
                async function searchVault() {
                    const query = document.getElementById('vaultSearchInput').value;
                    if (!query) return;
                    
                    const res = await fetch(`/api/vault-search?query=${encodeURIComponent(query)}`);
                    const data = await res.json();
                    
                    const resultsDiv = document.getElementById('vaultResults');
                    resultsDiv.innerHTML = '';
                    
                    if (data.data) {
                        data.data.forEach(item => {
                            resultsDiv.innerHTML += `
                                <div style="background: #090a0f; border: 1px solid #2b3252; padding: 10px; border-radius: 4px;">
                                    <h4 style="color: #ff3366; font-size: 14px; margin: 0 0 5px 0;">${item.titles?.en || item.titles?.rj || 'Unknown'}</h4>
                                    <p style="color: #8d99ae; font-size: 11px; margin: 0;">Episodes: ${item.episodesCount || 'N/A'}</p>
                                </div>
                            `;
                        });
                    } else {
                        resultsDiv.innerHTML = '<p style="color: #8d99ae;">No archive records found.</p>';
                    }
                }
            </script>
        </body>
    </html>
    """

# Dedicated Vault API Endpoint (Filters strictly for adult content/hentai categories)
@app.get("/api/vault-search")
async def search_vault_content(query: str):
    async with httpx.AsyncClient() as client:
        try:
            # Passes adult/hentai filtering parameters directly to backend fetch queries
            response = await client.get(f"https://api.ani-api.com/v1/anime?title={query}&genres=Hentai")
            return response.json()
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))