from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATABASE_PATH = BASE_DIR / "diabetes_history.sqlite3"

app = FastAPI(
    title="Diabetes Screening API",
    description="API lokal dengan placeholder untuk integrasi model prediksi diabetes.",
    version="0.1.0",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class PatientInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    patient_id: str = Field(min_length=1, max_length=64)
    pregnancies: int = Field(ge=0, le=30)
    glucose: float = Field(ge=0, le=500)
    blood_pressure: float = Field(ge=0, le=300)
    skin_thickness: float = Field(ge=0, le=150)
    insulin: float = Field(ge=0, le=3000)
    bmi: float = Field(ge=0, le=100)
    diabetes_pedigree_function: float = Field(ge=0, le=10)
    age: int = Field(ge=1, le=120)


class PredictionResult(BaseModel):
    diagnosis: Literal["Healthy", "Diabetes"]
    probability: float = Field(ge=0, le=1)
    model_status: Literal["placeholder"] = "placeholder"
    model_message: str = "Hasil demo; model prediksi belum diintegrasikan."


def init_database() -> None:
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                patient_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(name, patient_id)
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_row_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
                checked_at TEXT NOT NULL,
                pregnancies INTEGER NOT NULL,
                glucose REAL NOT NULL,
                blood_pressure REAL NOT NULL,
                skin_thickness REAL NOT NULL,
                insulin REAL NOT NULL,
                bmi REAL NOT NULL,
                diabetes_pedigree_function REAL NOT NULL,
                age INTEGER NOT NULL,
                diagnosis TEXT NOT NULL,
                probability REAL NOT NULL,
                model_status TEXT NOT NULL
            )"""
        )
        connection.commit()


@app.on_event("startup")
def startup() -> None:
    init_database()


def predict_diabetes_placeholder(patient: PatientInput) -> PredictionResult:
    """Demo only. Replace with the trained model and its preprocessing."""
    # A transparent, deterministic mock keeps the UI flow usable until a real model is added.
    score = 0.0
    score += max(0, patient.glucose - 100) * 0.004
    score += max(0, patient.bmi - 25) * 0.012
    score += max(0, patient.age - 30) * 0.003
    score += max(0, patient.diabetes_pedigree_function - 0.3) * 0.12
    probability = max(0.08, min(0.92, 0.12 + score))
    diagnosis = "Diabetes" if probability >= 0.5 else "Healthy"
    return PredictionResult(diagnosis=diagnosis, probability=round(probability, 4))


def serialize_check(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "checked_at": row["checked_at"],
        "inputs": {
            "pregnancies": row["pregnancies"],
            "glucose": row["glucose"],
            "blood_pressure": row["blood_pressure"],
            "skin_thickness": row["skin_thickness"],
            "insulin": row["insulin"],
            "bmi": row["bmi"],
            "diabetes_pedigree_function": row["diabetes_pedigree_function"],
            "age": row["age"],
        },
        "diagnosis": row["diagnosis"],
        "probability": row["probability"],
        "model_status": row["model_status"],
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model_status": "placeholder"}


@app.post("/api/predict")
def create_prediction(patient: PatientInput) -> dict:
    name = patient.name.strip()
    patient_id = patient.patient_id.strip()
    if not name or not patient_id:
        raise HTTPException(status_code=422, detail="Nama dan ID pasien wajib diisi.")

    result = predict_diabetes_placeholder(patient)
    checked_at = datetime.now(timezone.utc).isoformat()
    input_values = patient.model_dump(exclude={"name", "patient_id"})

    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            "INSERT OR IGNORE INTO patients (name, patient_id, created_at) VALUES (?, ?, ?)",
            (name, patient_id, checked_at),
        )
        patient_row = connection.execute(
            "SELECT id FROM patients WHERE name = ? AND patient_id = ?", (name, patient_id)
        ).fetchone()
        columns = ", ".join(input_values.keys())
        placeholders = ", ".join("?" for _ in input_values)
        cursor = connection.execute(
            f"""INSERT INTO checks (
                patient_row_id, checked_at, {columns}, diagnosis, probability, model_status
            ) VALUES (?, ?, {placeholders}, ?, ?, ?)""",
            (
                patient_row["id"], checked_at, *input_values.values(),
                result.diagnosis, result.probability, result.model_status,
            ),
        )
        row = connection.execute("SELECT * FROM checks WHERE id = ?", (cursor.lastrowid,)).fetchone()

    return {
        "patient": {"name": name, "patient_id": patient_id},
        "check": serialize_check(row),
        "model_message": result.model_message,
    }


@app.get("/api/patients")
def list_patients() -> list[dict]:
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """SELECT p.id, p.name, p.patient_id,
                      COUNT(c.id) AS check_count, MAX(c.checked_at) AS last_checked_at
               FROM patients p LEFT JOIN checks c ON c.patient_row_id = p.id
               GROUP BY p.id ORDER BY last_checked_at DESC, p.name COLLATE NOCASE"""
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/patients/{patient_row_id}/checks")
def patient_checks(patient_row_id: int) -> dict:
    with sqlite3.connect(DATABASE_PATH) as connection:
        connection.row_factory = sqlite3.Row
        patient = connection.execute(
            "SELECT id, name, patient_id FROM patients WHERE id = ?", (patient_row_id,)
        ).fetchone()
        if patient is None:
            raise HTTPException(status_code=404, detail="Pasien tidak ditemukan.")
        rows = connection.execute(
            "SELECT * FROM checks WHERE patient_row_id = ? ORDER BY checked_at DESC",
            (patient_row_id,),
        ).fetchall()
    return {"patient": dict(patient), "checks": [serialize_check(row) for row in rows]}
