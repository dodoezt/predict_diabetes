# Diabetes Screening (Demo)

Aplikasi web lokal untuk memasukkan data pasien, melihat hasil dari placeholder model, dan menyimpan riwayat pemeriksaan pada SQLite lokal.

> **Penting:** Model prediksi yang sebenarnya belum terintegrasi. Hasil saat ini dibuat oleh fungsi demo dan tidak boleh digunakan untuk diagnosis atau keputusan klinis. Ganti fungsi `predict_diabetes_placeholder()` di `app.py` dengan model dan preprocessing yang sudah divalidasi sebelum pemakaian klinis.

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
- `POST /api/predict` — menerima identitas pasien dan 8 pengukuran; menghasilkan respons demo dan menyimpan satu pemeriksaan.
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

## Integrasi model nanti

`predict_diabetes_placeholder(patient)` di `app.py` adalah titik integrasi model. Ganti isi fungsi tersebut dengan pemanggilan model dan preprocessing yang sama dengan saat training, lalu kembalikan `PredictionResult` berisi `diagnosis` (`Healthy` atau `Diabetes`) serta `probability` antara `0` dan `1`. Endpoint, penyimpanan pemeriksaan, dan frontend sudah memanggil fungsi ini.

Input mengikuti kolom notebook: `Pregnancies`, `Glucose`, `BloodPressure`, `SkinThickness`, `Insulin`, `BMI`, `DiabetesPedigreeFunction`, dan `Age`. Notebook memperlakukan nilai nol pada glukosa, tekanan darah, ketebalan kulit, insulin, dan BMI sebagai data yang tidak tersedia; terapkan imputasi pelatihan model yang sesuai saat integrasi.

## Penyimpanan

Database dibuat otomatis di `diabetes_history.sqlite3` pada folder proyek setelah server mulai. Satu pasien diidentifikasi dengan kombinasi nama dan ID. Untuk menghapus semua data lokal, hentikan server dan hapus file database tersebut.
