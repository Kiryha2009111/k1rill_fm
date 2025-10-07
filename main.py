import os, json, time, random
from datetime import datetime
from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="K1r1ll FM")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

DATA_FILE = "data.json"
TRACK_DIR = "static/tracks"
GREETING_DIR = "static/greetings"

state = {"playlist": [], "current_index": 0, "start_time": time.time()}

# ======================
# 🔧 Вспомогательные функции
# ======================
def load_data():
    if not os.path.exists(DATA_FILE):
        return {"tracks": [], "greetings": {}}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_period():
    h = datetime.now().hour
    if 6 <= h < 12: return "morning"
    if 12 <= h < 18: return "day"
    if 18 <= h < 23: return "evening"
    return "night"

def build_playlist():
    data = load_data()
    greetings = data["greetings"]
    tracks = data["tracks"]

    pl = []
    for tr in tracks:
        period = get_period()
        greet = greetings.get(period)
        if greet:
            pl.append({
                "type": "greeting",
                "title": f"Приветствие ({period})",
                "path": f"/static/greetings/{greet['filename']}",
                "duration": greet["duration"]
            })
        pl.append({
            "type": "track",
            "title": tr["title"],
            "path": f"/static/tracks/{tr['filename']}",
            "duration": tr["duration"]
        })
    return pl

def update_state():
    now = time.time()
    if not state["playlist"]:
        state["playlist"] = build_playlist()
        state["current_index"] = 0
        state["start_time"] = now
        return

    elapsed = now - state["start_time"]
    total = 0
    for i, item in enumerate(state["playlist"]):
        total += item["duration"]
        if elapsed < total:
            state["current_index"] = i
            return

    # плейлист закончился — пересобираем
    state["playlist"] = build_playlist()
    state["current_index"] = 0
    state["start_time"] = now

# ======================
# 🎧 Основные маршруты
# ======================
@app.get("/")
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/now")
def now_playing():
    update_state()
    pl = state["playlist"]
    idx = state["current_index"]
    item = pl[idx]
    elapsed = time.time() - state["start_time"]
    offset = elapsed - sum(x["duration"] for x in pl[:idx])
    if offset < 0: offset = 0
    return {"title": item["title"], "url": item["path"], "offset": int(offset)}

# ======================
# 🛠 Админка
# ======================
@app.get("/admin", response_class=HTMLResponse)
def admin_panel(request: Request):
    data = load_data()
    return templates.TemplateResponse("admin.html", {
        "request": request,
        "tracks": data["tracks"],
        "greetings": data["greetings"]
    })

@app.post("/upload_track")
async def upload_track(title: str = Form(...), duration: int = Form(...), file: UploadFile = File(...)):
    os.makedirs(TRACK_DIR, exist_ok=True)
    file_path = os.path.join(TRACK_DIR, file.filename)
    with open(file_path, "wb") as f:
        f.write(await file.read())

    data = load_data()
    data["tracks"].append({
        "title": title,
        "filename": file.filename,
        "duration": duration
    })
    save_data(data)
    return RedirectResponse("/admin", status_code=302)

@app.post("/upload_greeting")
async def upload_greeting(period: str = Form(...), duration: int = Form(...), file: UploadFile = File(...)):
    os.makedirs(GREETING_DIR, exist_ok=True)
    file_path = os.path.join(GREETING_DIR, file.filename)
    with open(file_path, "wb") as f:
        f.write(await file.read())

    data = load_data()
    data["greetings"][period] = {
        "filename": file.filename,
        "duration": duration
    }
    save_data(data)
    return RedirectResponse("/admin", status_code=302)

@app.post("/delete_track")
async def delete_track(filename: str = Form(...)):
    data = load_data()
    data["tracks"] = [t for t in data["tracks"] if t["filename"] != filename]
    save_data(data)
    file_path = os.path.join(TRACK_DIR, filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    return RedirectResponse("/admin", status_code=302)
