from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# ==========================================
# 1. DATABASE SETUP
# ==========================================
SQLALCHEMY_DATABASE_URL = "sqlite:///./medical_triage.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ==========================================
# 2. UPGRADED DATABASE MODEL
# ==========================================
class PatientDB(Base):
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    age = Column(Integer)
    gender = Column(String)
    contact = Column(String)
    symptoms = Column(String)
    triage_level = Column(String)
    recommended_action = Column(String) # <--- NEW FIELD

Base.metadata.create_all(bind=engine)

# ==========================================
# 3. PYDANTIC SCHEMAS
# ==========================================
class PatientCreate(BaseModel):
    name: str
    age: int
    gender: str
    contact: str
    symptoms: str

class PatientResponse(PatientCreate):
    id: int
    triage_level: str
    recommended_action: str # <--- NEW FIELD

    class Config:
        from_attributes = True

# ==========================================
# 4. ADVANCED CLINICAL LOGIC
# ==========================================
app = FastAPI(title="Enterprise Medical Triage API")

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def analyze_symptoms(symptoms: str):
    """Returns a tuple of (Priority Level, Suggested Action)"""
    symptoms_lower = symptoms.lower()
    
    # Priority mapping: 1 is highest, 4 is lowest. 
    # The number at the start allows our frontend to easily sort them!
    protocols = {
        "unconscious": ("1 - Critical", "Code Blue: Assess Airway, Breathing, Circulation. Prepare for intubation."),
        "chest pain":  ("1 - Critical", "Administer Aspirin 300mg (if no allergies). Attach ECG immediately."),
        "stroke":      ("1 - Critical", "Perform FAST assessment. Alert neurology for urgent CT Brain."),
        "heart":       ("1 - Critical", "Attach ECG monitor. Prepare nitroglycerin sublingual."),
        "breathing":   ("2 - Urgent", "Provide Oxygen at 15L/min via mask. Check SpO2 levels."),
        "bleeding":    ("2 - Urgent", "Apply direct firm pressure to wound. Prepare IV fluid access."),
        "pain":        ("3 - Elevated", "Assess pain score (1-10). Offer standard analgesics (e.g., Ibuprofen)."),
        "fever":       ("3 - Elevated", "Administer Paracetamol 1g. Monitor core temperature."),
    }
    
    for keyword, (level, action) in protocols.items():
        if keyword in symptoms_lower:
            return level, action
            
    return "4 - Routine", "Record baseline vitals. Await standard physician review."

# ==========================================
# 5. API ROUTES
# ==========================================
@app.get("/", response_class=FileResponse)
def serve_frontend(): return "index.html"

@app.post("/patients/", response_model=PatientResponse)
def register_patient(patient: PatientCreate, db: Session = Depends(get_db)):
    # Run the advanced logic
    level, action = analyze_symptoms(patient.symptoms)
    
    db_patient = PatientDB(
        **patient.model_dump(), 
        triage_level=level, 
        recommended_action=action
    )
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    return db_patient

@app.get("/patients/", response_model=list[PatientResponse])
def get_all_patients(db: Session = Depends(get_db)):
    return db.query(PatientDB).all()

@app.get("/analytics/")
def get_analytics(db: Session = Depends(get_db)):
    total = db.query(PatientDB).count()
    critical = db.query(PatientDB).filter(PatientDB.triage_level.startswith("1")).count()
    routine = total - critical
    return {"total_patients": total, "critical_cases": critical, "routine_cases": routine}