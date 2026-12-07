from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATABASE_PATH = BASE_DIR / "diabetes_history.sqlite3"
MODEL_PATH = BASE_DIR / "models" / "diabetes_decision_tree_model.joblib"
API_TO_MODEL_COLUMNS = {
    "Pregnancies": "pregnancies",
    "Glucose": "glucose",
    "BloodPressure": "blood_pressure",
    "SkinThickness": "skin_thickness",
    "Insulin": "insulin",
    "BMI": "bmi",
    "DiabetesPedigreeFunction": "diabetes_pedigree_function",
    "Age": "age",
}

app = FastAPI(
    title="Diabetes Screening API",
    description="API lokal untuk model Decision Tree diabetes dari notebook.",
    version="0.2.0",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
MODEL_BUNDLE: dict | None = None
MODEL_LOAD_ERROR: str | None = None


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
    model_status: Literal["ready"] = "ready"
    model_message: str = "Prediksi dihitung menggunakan model Decision Tree."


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


def load_model_bundle() -> None:
    global MODEL_BUNDLE, MODEL_LOAD_ERROR
    MODEL_BUNDLE = None
    MODEL_LOAD_ERROR = None
    try:
        if not MODEL_PATH.is_file():
            raise FileNotFoundError(f"Artefak model tidak ditemukan: {MODEL_PATH}")
        bundle = joblib.load(MODEL_PATH)
        required_keys = {"model", "imputer", "feature_names", "invalid_zero_cols", "label_map"}
        missing_keys = required_keys.difference(bundle) if isinstance(bundle, dict) else required_keys
        if missing_keys:
            raise ValueError(f"Bundle model kurang berisi: {', '.join(sorted(missing_keys))}")
        feature_names = list(bundle["feature_names"])
        if set(feature_names) != set(API_TO_MODEL_COLUMNS):
            raise ValueError("Kolom fitur pada model tidak cocok dengan input API.")
        if not callable(getattr(bundle["model"], "predict", None)):
            raise ValueError("Artefak tidak memiliki model dengan fungsi predict().")
        if not callable(getattr(bundle["model"], "predict_proba", None)):
            raise ValueError("Artefak tidak memiliki model dengan fungsi predict_proba().")
        MODEL_BUNDLE = bundle
    except Exception as exc:
        MODEL_LOAD_ERROR = f"{type(exc).__name__}: {exc}"
        print(f"Gagal memuat model dari {MODEL_PATH}: {MODEL_LOAD_ERROR}")


@app.on_event("startup")
def startup() -> None:
    init_database()
    load_model_bundle()


def predict_diabetes(patient: PatientInput) -> PredictionResult:
    if MODEL_BUNDLE is None:
        raise HTTPException(status_code=503, detail=f"Model belum siap. {MODEL_LOAD_ERROR or ''}".strip())

    bundle = MODEL_BUNDLE
    values = patient.model_dump()
    feature_names = list(bundle["feature_names"])
    row = {name: values[API_TO_MODEL_COLUMNS[name]] for name in feature_names}
    features = pd.DataFrame([row], columns=feature_names)

    invalid_zero_cols = list(bundle["invalid_zero_cols"])
    features[invalid_zero_cols] = features[invalid_zero_cols].replace(0, np.nan)
    transformed = bundle["imputer"].transform(features)
    prepared_features = pd.DataFrame(transformed, columns=feature_names)

    model = bundle["model"]
    predicted_class = int(model.predict(prepared_features)[0])
    classes = list(model.classes_)
    try:
        diabetes_index = classes.index(1)
    except ValueError as exc:
        raise HTTPException(status_code=500, detail="Model tidak memiliki kelas diabetes (label 1).") from exc
    probability = float(model.predict_proba(prepared_features)[0, diabetes_index])
    label_map = bundle["label_map"]
    diagnosis = label_map.get(predicted_class)
    if diagnosis not in {"Healthy", "Diabetes"}:
        raise HTTPException(status_code=500, detail="Label hasil model tidak dikenali.")

    return PredictionResult(diagnosis=diagnosis, probability=probability)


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
def health() -> dict[str, str | None]:
    return {
        "status": "ok",
        "model_status": "ready" if MODEL_BUNDLE is not None else "unavailable",
        "model_message": "Model berhasil dimuat." if MODEL_BUNDLE is not None else MODEL_LOAD_ERROR,
    }


@app.post("/api/predict")
def create_prediction(patient: PatientInput) -> dict:
    name = patient.name.strip()
    patient_id = patient.patient_id.strip()
    if not name or not patient_id:
        raise HTTPException(status_code=422, detail="Nama dan ID pasien wajib diisi.")

    result = predict_diabetes(patient)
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