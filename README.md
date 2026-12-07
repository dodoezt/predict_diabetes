# Diabetes Screening

Aplikasi web lokal untuk memasukkan data pasien, melihat prediksi model Decision Tree diabetes, dan menyimpan riwayat pemeriksaan pada SQLite lokal.

> **Penting:** Prediksi menggunakan artefak model di folder `models`. Model notebook ini bersifat edukasional dan bukan alat diagnosis klinis mandiri.

## Kebutuhan

- Python 3.10 atau lebih baru
- `pip`

## Menjalankan aplikasi

Buka terminal di folder proyek, lalu jalankan:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload
```

> Jika PowerShell menolak aktivasi environment, jalankan `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` pada terminal tersebut, lalu aktifkan kembali `.venv`.

Buka **http://127.0.0.1:8000** di browser. Tekan **Isi contoh acak** untuk mengisi form dengan salah satu contoh pasien yang masuk akal, lalu simpan untuk mencoba hasil dan riwayat.

Untuk memulai di terminal lain atau setelah komputer dinyalakan ulang, aktifkan kembali environment dengan `.\.venv\Scripts\Activate.ps1`, lalu jalankan `python -m uvicorn app:app --reload`.

## Endpoint REST

- `GET /api/health` — status API dan status model.
- `POST /api/predict` — menerima identitas pasien dan 8 pengukuran; menghasilkan prediksi model dan menyimpan satu pemeriksaan.
- `GET /api/patients` — daftar pasien yang dikelompokkan berdasarkan kombinasi nama + ID.
- `GET /api/patients/{patient_row_id}/checks` — seluruh input dan hasil pemeriksaan pasien.
- `GET /docs` — dokumentasi REST interaktif dari FastAPI.

Contoh body untuk `POST /api/predict`:

```json
{
  "name": "Siti Rahmawati",
  "patient_id": "RM-00125",
  "pregnancies": 1,
  "glucose": 96,
  "blood_pressure": 70,
  "skin_thickness": 24,
  "insulin": 85,
  "bmi": 24.5,
  "diabetes_pedigree_function": 0.3,
  "age": 29
}
```

## Integrasi model

Backend sekarang memuat model dari `models/diabetes_decision_tree_model.joblib` saat server mulai. Bundle tersebut berisi `model`, `imputer`, `feature_names`, `invalid_zero_cols`, dan `label_map`; preprocessing input dilakukan dengan mengganti nol ke NaN pada lima kolom yang ditetapkan notebook, lalu menerapkan imputer hasil training. Hasil prediksi dan probabilitas diabetes disimpan ke riwayat SQLite.

Dependensi model sudah dicantumkan di `requirements.txt`. Versi scikit-learn dipatok ke `1.8.0`, sama dengan versi pembuat artefak, agar format model cocok. Setelah menambah atau mengganti artefak model, pasang dependensi dengan `python -m pip install -r requirements.txt`, lalu mulai ulang server. Periksa `GET /api/health`; nilai `model_status` harus `ready`. Jika file tidak ditemukan atau bundle tidak cocok, endpoint prediksi akan menampilkan pesan model belum siap.

Riwayat dari pemeriksaan lama yang berstatus `placeholder` tetap ditandai `DEMO`; pemeriksaan baru memakai status `ready` dan badge `MODEL`. Model notebook ini bersifat edukasional, bukan alat diagnosis klinis mandiri.
## Penyimpanan

Database dibuat otomatis di `diabetes_history.sqlite3` pada folder proyek setelah server mulai. Satu pasien diidentifikasi dengan kombinasi nama dan ID. Untuk menghapus semua data lokal, hentikan server dan hapus file database tersebut.
