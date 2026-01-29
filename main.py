from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, Float, JSON, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from typing import List, Optional
import datetime

# --- CONFIG ---
DATABASE_URL = "sqlite:///./nato_enterprise.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

API_SECRET = "NATO-TOP-SECRET-KEY-2026"

app = FastAPI(title="EXONAUT v30.1 STABLE")
app.mount("/static", StaticFiles(directory="static"), name="static")

# --- DATABASE MODELS ---

class UserDB(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True)
    password = Column(String)
    side = Column(String)
    role = Column(String)

class AuditDB(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    username = Column(String)
    action = Column(String)
    details = Column(String)

class ExerciseDB(Base):
    __tablename__ = "exercises"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    type = Column(String)
    status = Column(String)
    start_date = Column(String)
    end_date = Column(String)
    
    budget_allocated = Column(Integer, default=0)
    budget_spent = Column(Integer, default=0)
    fsor_capability = Column(String)
    fsor_target = Column(Integer, default=100)
    fsor_current = Column(Integer, default=0)
    
    phases = relationship("PhaseDB", back_populates="exercise")
    events = relationship("EventDB", back_populates="exercise")
    units = relationship("UnitDB", back_populates="exercise")
    objectives = relationship("ObjectiveDB", back_populates="exercise")
    layers = relationship("LayerDB", back_populates="exercise")
    documents = relationship("DocumentDB", back_populates="exercise")
    requirements = relationship("RequirementDB", back_populates="exercise")

class PhaseDB(Base):
    __tablename__ = "phases"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    name = Column(String)
    start_date = Column(String)
    end_date = Column(String)
    color = Column(String)
    exercise = relationship("ExerciseDB", back_populates="phases")

class RequirementDB(Base):
    __tablename__ = "requirements"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    
    category = Column(String)
    item = Column(String)
    quantity = Column(Integer)
    cost = Column(Integer, default=0)
    
    cost_center = Column(String, default="GEMENSAM")
    phase_needed = Column(String, default="ALL")
    
    priority = Column(String, default="NORMAL")
    location = Column(String, default="BASE")
    justification = Column(String, default="")
    status = Column(String, default="REQUESTED")
    
    exercise = relationship("ExerciseDB", back_populates="requirements")

class UnitDB(Base):
    __tablename__ = "units"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    name = Column(String)
    type = Column(String)
    side = Column(String)
    callsign = Column(String)
    status = Column(String, default="GND")
    pax = Column(Integer, default=0)
    vehicles = Column(Integer, default=0)
    exercise = relationship("ExerciseDB", back_populates="units")

class ObjectiveDB(Base):
    __tablename__ = "objectives"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    code = Column(String)
    description = Column(String)
    status = Column(String, default="PENDING")
    score = Column(Integer, default=0)
    checklist = Column(JSON, default=[])
    exercise = relationship("ExerciseDB", back_populates="objectives")

class DocumentDB(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    title = Column(String)
    category = Column(String)
    content = Column(String)
    author = Column(String)
    timestamp = Column(String)
    exercise = relationship("ExerciseDB", back_populates="documents")

class LayerDB(Base):
    __tablename__ = "layers"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    name = Column(String)
    type = Column(String)
    geo_json = Column(JSON)
    color = Column(String)
    exercise = relationship("ExerciseDB", back_populates="layers")

class EventDB(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    unit_id = Column(Integer, ForeignKey("units.id"), nullable=True)
    objective_id = Column(Integer, ForeignKey("objectives.id"), nullable=True)
    
    inject_code = Column(String, default="")
    mission_type = Column(String, default="CAP")
    
    type = Column(String, default="MAP")
    trigger_id = Column(Integer, nullable=True)
    is_locked = Column(Integer, default=0)
    
    time = Column(String)
    title = Column(String)
    description = Column(String)
    status = Column(String, default="PLANNED")
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    
    exercise = relationship("ExerciseDB", back_populates="events")

Base.metadata.create_all(bind=engine)

# --- SEED ---
def seed_users():
    db = SessionLocal()
    if not db.query(UserDB).first():
        db.add(UserDB(username="admin", password="password", side="ADMIN", role="GODMODE"))
        db.commit()
    db.close()
seed_users()

# --- PYDANTIC SCHEMAS (CLEAN & SAFE) ---

class LoginReq(BaseModel):
    username: str
    password: str

class UserCreate(BaseModel):
    username: str
    password: str
    side: str
    role: str
    creator: str

class ExerciseCreate(BaseModel):
    name: str
    type: str
    start_date: str
    end_date: str
    fsor_capability: str
    fsor_target: int
    budget: int

class UnitCreate(BaseModel):
    exercise_id: int
    name: str
    type: str
    side: str
    callsign: str

class ObjectiveCreate(BaseModel): 
    exercise_id: int
    code: str
    description: str
    checklist: List[dict]

class LayerCreate(BaseModel):
    exercise_id: int
    name: str
    type: str
    geo_json: dict
    color: str

class EventCreate(BaseModel): 
    exercise_id: int
    unit_id: int
    objective_id: int
    type: str
    trigger_id: int
    time: str
    title: str
    description: str
    lat: float
    lng: float
    user: str
    inject_code: str = "" 
    mission_type: str = "CAP"

class ExternalSignal(BaseModel):
    source_system: str
    exercise_id: int
    unit_id: int
    event_type: str
    lat: float
    lng: float

class DocumentCreate(BaseModel):
    exercise_id: int
    title: str
    category: str
    content: str
    author: str

# VIKTIGT: Inga semikolon, tydlig ordning. Obligatoriska först.
class RequirementCreate(BaseModel):
    exercise_id: int
    category: str
    item: str
    quantity: int
    # Default values below
    cost: int = 0
    priority: str = "NORMAL"
    location: str = "BASE"
    justification: str = ""
    cost_center: str = "GEMENSAM"
    phase_needed: str = "ALL"

class PhaseCreate(BaseModel):
    exercise_id: int
    name: str
    start_date: str
    end_date: str
    color: str

# --- HELPERS ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def log_action(db, user, action, details):
    db.add(AuditDB(username=user, action=action, details=details))
    db.commit()

# --- ROUTES ---

@app.get("/")
def root(): return FileResponse('static/index.html')
@app.get("/mobile")
def mobile_root(): return FileResponse('static/mobile.html')
@app.get("/sim")
def sim_ui(): return FileResponse('static/sim.html', media_type='text/html')
@app.get("/dashboard")
def dashboard_ui(): return FileResponse('static/dashboard.html', media_type='text/html')

@app.post("/login/")
def login(req: LoginReq, db: Session = Depends(get_db)):
    u = db.query(UserDB).filter(UserDB.username == req.username, UserDB.password == req.password).first()
    if not u: raise HTTPException(status_code=401, detail="Fel")
    return u

@app.post("/users/")
def create_user(u: UserCreate, db: Session = Depends(get_db)):
    if db.query(UserDB).filter(UserDB.username == u.username).first(): raise HTTPException(status_code=400, detail="Exists")
    db.add(UserDB(username=u.username, password=u.password, side=u.side, role=u.role))
    log_action(db, u.creator, "CREATE_USER", u.username)
    db.commit()
    return {"ok":True}

@app.get("/users/")
def get_users(db: Session = Depends(get_db)): return db.query(UserDB).all()

# EXERCISES
@app.post("/exercises/")
def create_ex(ex: ExerciseCreate, db: Session = Depends(get_db)): 
    db.add(ExerciseDB(name=ex.name, type=ex.type, status="DRAFT", 
                      start_date=ex.start_date, end_date=ex.end_date,
                      fsor_capability=ex.fsor_capability, fsor_target=ex.fsor_target, 
                      budget_allocated=ex.budget))
    db.commit()
    return {"ok":True}

@app.get("/exercises/")
def get_ex(db: Session = Depends(get_db)): return db.query(ExerciseDB).all()

@app.post("/phases/")
def create_phase(p: PhaseCreate, db: Session = Depends(get_db)):
    db.add(PhaseDB(exercise_id=p.exercise_id, name=p.name, start_date=p.start_date, end_date=p.end_date, color=p.color))
    db.commit()
    return {"ok": True}

@app.get("/phases/{eid}")
def get_phases(eid: int, db: Session = Depends(get_db)): return db.query(PhaseDB).filter(PhaseDB.exercise_id == eid).all()

@app.post("/units/")
def create_unit(u: UnitCreate, db: Session = Depends(get_db)):
    db.add(UnitDB(exercise_id=u.exercise_id, name=u.name, type=u.type, side=u.side, callsign=u.callsign))
    db.commit()
    return {"ok":True}

@app.get("/units/{eid}")
def get_units(eid: int, db: Session = Depends(get_db)): return db.query(UnitDB).filter(UnitDB.exercise_id == eid).all()

@app.put("/units/{id}")
def update_unit(id: int, pax: int, vehicles: int, status: str, db: Session = Depends(get_db)):
    u = db.query(UnitDB).filter(UnitDB.id == id).first()
    if u: 
        u.pax=pax
        u.vehicles=vehicles
        u.status=status
        db.commit()
    return {"ok": True}

# REQUIREMENTS (SOR)
@app.post("/requirements/")
def create_req(r: RequirementCreate, db: Session = Depends(get_db)):
    db.add(RequirementDB(
        exercise_id=r.exercise_id, category=r.category, item=r.item, 
        quantity=r.quantity, cost=r.cost, priority=r.priority, 
        location=r.location, justification=r.justification,
        cost_center=r.cost_center, phase_needed=r.phase_needed
    ))
    db.commit()
    return {"ok": True}

@app.get("/requirements/{eid}")
def get_reqs(eid: int, db: Session = Depends(get_db)):
    return db.query(RequirementDB).filter(RequirementDB.exercise_id == eid).all()

@app.put("/requirements/{id}/status")
def update_req_status(id: int, status: str, db: Session = Depends(get_db)):
    r = db.query(RequirementDB).filter(RequirementDB.id == id).first()
    if r: r.status = status; db.commit()
    return {"ok": True}

@app.delete("/requirements/{id}")
def delete_req(id: int, db: Session = Depends(get_db)):
    db.query(RequirementDB).filter(RequirementDB.id == id).delete()
    db.commit()
    return {"ok": True}

# STANDARD
@app.post("/objectives/")
def create_obj(o: ObjectiveCreate, db: Session = Depends(get_db)):
    db.add(ObjectiveDB(exercise_id=o.exercise_id, code=o.code, description=o.description, checklist=o.checklist))
    db.commit()
    return {"ok":True}

@app.get("/objectives/{eid}")
def get_objs(eid: int, db: Session = Depends(get_db)): return db.query(ObjectiveDB).filter(ObjectiveDB.exercise_id == eid).all()

@app.put("/objectives/{id}/evaluate")
def eval_obj(id: int, score: int, db: Session = Depends(get_db)):
    o = db.query(ObjectiveDB).filter(ObjectiveDB.id==id).first()
    o.score=score
    o.status="PASSED" if score>=50 else "FAILED"
    db.commit()
    return {"ok":True}

@app.post("/layers/")
def create_lay(l: LayerCreate, db: Session = Depends(get_db)):
    db.add(LayerDB(exercise_id=l.exercise_id, name=l.name, type=l.type, geo_json=l.geo_json, color=l.color))
    db.commit()
    return {"ok":True}

@app.get("/layers/{eid}")
def get_lay(eid: int, db: Session = Depends(get_db)): return db.query(LayerDB).filter(LayerDB.exercise_id == eid).all()

@app.post("/documents/")
def create_doc(d: DocumentCreate, db: Session = Depends(get_db)):
    db.add(DocumentDB(exercise_id=d.exercise_id, title=d.title, category=d.category, content=d.content, author=d.author, timestamp=datetime.datetime.now().isoformat()))
    db.commit()
    return {"ok": True}

@app.get("/documents/{eid}")
def get_docs(eid: int, db: Session = Depends(get_db)): return db.query(DocumentDB).filter(DocumentDB.exercise_id == eid).order_by(DocumentDB.id.desc()).all()

# EVENTS
@app.post("/events/")
def create_evt(evt: EventCreate, db: Session = Depends(get_db)):
    l = 1 if evt.trigger_id > 0 else 0
    o = evt.objective_id if evt.objective_id != 0 else None
    
    st = "PLANNED" if evt.inject_code else "ACTIVE"
    if evt.type == "MAP" and not evt.inject_code: st = "ACTIVE"
    
    ex = db.query(ExerciseDB).filter(ExerciseDB.id == evt.exercise_id).first()
    if ex and evt.mission_type: ex.fsor_current += 1
    
    db.add(EventDB(
        exercise_id=evt.exercise_id, unit_id=evt.unit_id, objective_id=o,
        inject_code=evt.inject_code, mission_type=evt.mission_type,
        type=evt.type, trigger_id=evt.trigger_id if evt.trigger_id>0 else None,
        is_locked=l, time=evt.time, title=evt.title, description=evt.description,
        lat=evt.lat, lng=evt.lng, status=st
    ))
    log_action(db, evt.user, "CREATE_EVENT", evt.title)
    db.commit()
    return {"ok":True}

@app.get("/events/{eid}")
def get_evts(eid: int, db: Session = Depends(get_db)): return db.query(EventDB).filter(EventDB.exercise_id == eid).all()

@app.put("/events/{id}/status")
def upd_evt(id: int, status: str, user: str, db: Session = Depends(get_db)):
    e=db.query(EventDB).filter(EventDB.id==id).first()
    if not e: return {"error":"404"}
    e.status=status
    log_action(db, user, "STATUS", f"{id}->{status}")
    unl=[]
    if status=="DONE": 
        for c in db.query(EventDB).filter(EventDB.trigger_id==id).all():
            c.is_locked=0
            unl.append(c.title)
    db.commit()
    return {"ok":True, "unlocked":unl}

@app.delete("/events/{id}")
def del_evt(id: int, user: str, db: Session = Depends(get_db)):
    db.query(EventDB).filter(EventDB.id==id).delete()
    log_action(db, user, "DELETE", str(id))
    db.commit()
    return {"ok":True}

@app.post("/api/integration/")
def ext_inj(s: ExternalSignal, x_api_key: str = Header(None), db: Session = Depends(get_db)):
    if x_api_key != API_SECRET: raise HTTPException(403)
    t=f"AUTO: {s.source_system}"; st="ACTIVE"
    if s.event_type=="DESTROYED": t="❌ UNIT DESTROYED"; st="DONE"
    elif s.event_type=="MOVEMENT": t="📍 GPS TRACK"
    db.add(EventDB(exercise_id=s.exercise_id, unit_id=s.unit_id, type="MAP", time=datetime.datetime.now().isoformat(), title=t, description="Sim", lat=s.lat, lng=s.lng, status=st, is_locked=0))
    db.commit()
    return {"status":"ok"}

@app.post("/sync/")
def sync(evs: List[EventCreate], db: Session = Depends(get_db)):
    for e in evs: db.add(EventDB(exercise_id=e.exercise_id, unit_id=e.unit_id, type="MAP", is_locked=0, time=e.time, title=e.title, description=e.description, lat=e.lat, lng=e.lng))
    db.commit()
    return {"synced":len(evs)}

@app.get("/api/stats/{eid}")
def stats(eid: int, db: Session = Depends(get_db)):
    es=db.query(EventDB).filter(EventDB.exercise_id==eid).all()
    os=db.query(ObjectiveDB).filter(ObjectiveDB.exercise_id==eid).all()
    ost={"passed":0,"failed":0,"pending":0,"total":len(os)}
    for o in os: ost[o.status.lower() if o.status!="PENDING" else "pending"]+=1
    tl={}
    for e in es: 
        if e.time: k=e.time.split(":")[0].replace("T"," ")+":00"; tl[k]=tl.get(k,0)+1
    return {"objectives":ost, "timeline_labels":list(tl.keys()), "timeline_values":list(tl.values()), "heatmap":[[e.lat,e.lng] for e in es if e.lat and e.lng], "total_events":len(es)}

@app.get("/logs/")
def logs(db: Session = Depends(get_db)): return db.query(AuditDB).order_by(AuditDB.timestamp.desc()).limit(50).all()