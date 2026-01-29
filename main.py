from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import sqlite3
import os

# --- INITIERA APPEN ---
app = FastAPI()

# Tillåt trafik från alla håll (bra för utveckling och mobiltest)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- DATABAS SETUP ---
DB_FILE = "nato_enterprise.db"

def init_db():
    """Skapar alla tabeller om de inte finns."""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # 1. Övningar (MTEP)
    c.execute('''CREATE TABLE IF NOT EXISTS exercises (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        name TEXT, 
        type TEXT, 
        start_date TEXT, 
        end_date TEXT, 
        fsor_capability TEXT, 
        fsor_target INTEGER, 
        budget INTEGER, 
        budget_allocated INTEGER DEFAULT 0
    )''')

    # 2. Faser (J7 Planering)
    c.execute('''CREATE TABLE IF NOT EXISTS phases (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        exercise_id INTEGER, 
        name TEXT, 
        start_date TEXT, 
        end_date TEXT, 
        color TEXT
    )''')

    # 3. Logistik (SOR / J4)
    c.execute('''CREATE TABLE IF NOT EXISTS requirements (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        exercise_id INTEGER, 
        category TEXT, 
        item TEXT, 
        quantity INTEGER, 
        cost INTEGER, 
        priority TEXT, 
        location TEXT, 
        justification TEXT, 
        cost_center TEXT, 
        phase_needed TEXT, 
        status TEXT DEFAULT 'REQUESTED'
    )''')

    # 4. Förband/Deltagare (ORBAT)
    c.execute('''CREATE TABLE IF NOT EXISTS units (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        exercise_id INTEGER, 
        name TEXT, 
        callsign TEXT, 
        type TEXT, 
        side TEXT, 
        pax INTEGER DEFAULT 0, 
        vehicles INTEGER DEFAULT 0, 
        status TEXT DEFAULT 'INVITED'
    )''')

    # 5. Händelser (MEL / ATO / C2)
    c.execute('''CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        exercise_id INTEGER, 
        unit_id INTEGER, 
        type TEXT, 
        title TEXT, 
        description TEXT, 
        time TEXT, 
        lat REAL, 
        lng REAL, 
        status TEXT DEFAULT 'PLANNED', 
        user TEXT, 
        inject_code TEXT, 
        mission_type TEXT
    )''')

    # 6. Kartlager (Ritningar)
    c.execute('''CREATE TABLE IF NOT EXISTS layers (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        exercise_id INTEGER, 
        name TEXT, 
        type TEXT, 
        geo_json TEXT, 
        color TEXT
    )''')

    # 7. Dokument (Order / ATO)
    c.execute('''CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        exercise_id INTEGER, 
        title TEXT, 
        category TEXT, 
        content TEXT, 
        author TEXT
    )''')

    # 8. Användare (Enkel inloggning)
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT, 
        username TEXT, 
        password TEXT, 
        side TEXT, 
        role TEXT, 
        creator TEXT
    )''')
    
    # Skapa admin-användare om den inte finns
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password, side, role) VALUES ('admin', 'password', 'ADMIN', 'CMD')")

    conn.commit()
    conn.close()

# Kör databas-initiering vid start
init_db()

# --- DATAMODELLER (Vad frontend skickar till backend) ---
class ExerciseModel(BaseModel):
    name: str
    type: str
    start_date: str
    end_date: str
    fsor_capability: str
    fsor_target: int
    budget: int

class PhaseModel(BaseModel):
    exercise_id: int
    name: str
    start_date: str
    end_date: str
    color: str

class ReqModel(BaseModel):
    exercise_id: int
    category: str
    item: str
    quantity: int
    cost: int
    priority: str
    location: str
    justification: str
    cost_center: str
    phase_needed: str

class UnitModel(BaseModel):
    exercise_id: int
    name: str
    callsign: str
    type: str
    side: str

class EventModel(BaseModel):
    exercise_id: int
    unit_id: int
    type: str
    title: str
    description: str
    time: str
    lat: float
    lng: float
    user: str
    inject_code: Optional[str] = ""
    mission_type: Optional[str] = ""

class LayerModel(BaseModel):
    exercise_id: int
    name: str
    type: str
    geo_json: dict  # Tar emot JSON-objekt från Leaflet
    color: str

class DocModel(BaseModel):
    exercise_id: int
    title: str
    category: str
    content: str
    author: str

class LoginModel(BaseModel):
    username: str
    password: str

# --- API ENDPOINTS (Funktioner) ---

# 1. Övningar
@app.post("/exercises/")
def create_exercise(ex: ExerciseModel):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO exercises (name, type, start_date, end_date, fsor_capability, fsor_target, budget, budget_allocated) VALUES (?,?,?,?,?,?,?,?)",
              (ex.name, ex.type, ex.start_date, ex.end_date, ex.fsor_capability, ex.fsor_target, ex.budget, ex.budget))
    conn.commit()
    conn.close()
    return {"msg": "Exercise created"}

@app.get("/exercises/")
def get_exercises():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM exercises ORDER BY start_date DESC")
    rows = c.fetchall()
    conn.close()
    return rows

# 2. Faser
@app.post("/phases/")
def create_phase(p: PhaseModel):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO phases (exercise_id, name, start_date, end_date, color) VALUES (?,?,?,?,?)",
              (p.exercise_id, p.name, p.start_date, p.end_date, p.color))
    conn.commit()
    conn.close()
    return {"msg": "Phase added"}

@app.get("/phases/{ex_id}")
def get_phases(ex_id: int):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM phases WHERE exercise_id=?", (ex_id,))
    rows = c.fetchall()
    conn.close()
    return rows

# 3. Logistik (SOR)
@app.post("/requirements/")
def add_req(r: ReqModel):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO requirements (exercise_id, category, item, quantity, cost, priority, location, justification, cost_center, phase_needed) VALUES (?,?,?,?,?,?,?,?,?,?)",
              (r.exercise_id, r.category, r.item, r.quantity, r.cost, r.priority, r.location, r.justification, r.cost_center, r.phase_needed))
    conn.commit()
    conn.close()
    return {"msg": "Req added"}

@app.get("/requirements/{ex_id}")
def get_reqs(ex_id: int):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM requirements WHERE exercise_id=?", (ex_id,))
    rows = c.fetchall()
    conn.close()
    return rows

@app.delete("/requirements/{req_id}")
def delete_req(req_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM requirements WHERE id=?", (req_id,))
    conn.commit()
    conn.close()
    return {"msg": "Deleted"}

# 4. Förband (Units) & Manning
@app.post("/units/")
def add_unit(u: UnitModel):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO units (exercise_id, name, callsign, type, side) VALUES (?,?,?,?,?)",
              (u.exercise_id, u.name, u.callsign, u.type, u.side))
    conn.commit()
    conn.close()
    return {"msg": "Unit added"}

@app.get("/units/{ex_id}")
def get_units(ex_id: int):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM units WHERE exercise_id=?", (ex_id,))
    rows = c.fetchall()
    conn.close()
    return rows

@app.put("/units/{unit_id}")
def update_unit(unit_id: int, pax: int, vehicles: int, status: str):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE units SET pax=?, vehicles=?, status=? WHERE id=?", (pax, vehicles, status, unit_id))
    conn.commit()
    conn.close()
    return {"msg": "Updated"}

# 5. Händelser (MEL)
@app.post("/events/")
def add_event(e: EventModel):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO events (exercise_id, unit_id, type, title, description, time, lat, lng, user, inject_code, mission_type) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (e.exercise_id, e.unit_id, e.type, e.title, e.description, e.time, e.lat, e.lng, e.user, e.inject_code, e.mission_type))
    conn.commit()
    conn.close()
    return {"msg": "Event added"}

@app.get("/events/{ex_id}")
def get_events(ex_id: int):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM events WHERE exercise_id=?", (ex_id,))
    rows = c.fetchall()
    conn.close()
    return rows

@app.put("/events/{evt_id}/status")
def update_event_status(evt_id: int, status: str, user: str):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE events SET status=? WHERE id=?", (status, evt_id))
    conn.commit()
    conn.close()
    return {"msg": "Status updated"}

# 6. Kartlager
@app.post("/layers/")
def add_layer(l: LayerModel):
    import json
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    # Spara GeoJSON som textsträng
    c.execute("INSERT INTO layers (exercise_id, name, type, geo_json, color) VALUES (?,?,?,?,?)",
              (l.exercise_id, l.name, l.type, json.dumps(l.geo_json), l.color))
    conn.commit()
    conn.close()
    return {"msg": "Layer saved"}

@app.get("/layers/{ex_id}")
def get_layers(ex_id: int):
    import json
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM layers WHERE exercise_id=?", (ex_id,))
    rows = c.fetchall()
    conn.close()
    
    # Konvertera tillbaka text till JSON för frontend
    clean_rows = []
    for row in rows:
        r = dict(row)
        r['geo_json'] = json.loads(r['geo_json'])
        clean_rows.append(r)
    return clean_rows

# 7. Dokument
@app.post("/documents/")
def add_doc(d: DocModel):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO documents (exercise_id, title, category, content, author) VALUES (?,?,?,?,?)",
              (d.exercise_id, d.title, d.category, d.content, d.author))
    conn.commit()
    conn.close()
    return {"msg": "Doc saved"}

@app.get("/documents/{ex_id}")
def get_docs(ex_id: int):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM documents WHERE exercise_id=?", (ex_id,))
    rows = c.fetchall()
    conn.close()
    return rows

# 8. Login
@app.post("/login/")
def login(creds: LoginModel):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=? AND password=?", (creds.username, creds.password))
    user = c.fetchone()
    conn.close()
    if user:
        return user
    raise HTTPException(status_code=401, detail="Bad credentials")

# --- STATIC FILES ---
# Detta gör att vi kan visa index.html när man går till startsidan
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_root():
    return FileResponse('static/index.html')

# För Render: Kör appen om filen körs direkt (bra för lokal testning också)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
