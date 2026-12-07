const form = document.querySelector('#patient-form');
const formError = document.querySelector('#form-error');
const submitButton = document.querySelector('#submit-button');
const resultCard = document.querySelector('#result-card');
const patientList = document.querySelector('#patient-list');
const historyDetail = document.querySelector('#history-detail');
const searchInput = document.querySelector('#history-search');

let patients = [];
let activePatientRowId = null;

const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[char]));

function formatDate(value) {
  return new Intl.DateTimeFormat('id-ID', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));
}

function showError(message) {
  formError.textContent = message;
  formError.hidden = false;
}

function clearError() {
  formError.textContent = '';
  formError.hidden = true;
}

async function refreshPatients() {
  const response = await fetch('/api/patients');
  if (!response.ok) throw new Error('Riwayat pasien gagal dimuat.');
  patients = await response.json();
  renderPatients();
}

function renderPatients() {
  const query = searchInput.value.trim().toLocaleLowerCase('id');
  const filtered = patients.filter((patient) => `${patient.name} ${patient.patient_id}`.toLocaleLowerCase('id').includes(query));
  document.querySelector('#patient-count').textContent = patients.length;

  if (!filtered.length) {
    patientList.innerHTML = `<div class="empty-state"><span aria-hidden="true">▤</span><p>${patients.length ? 'Pasien tidak ditemukan' : 'Belum ada pemeriksaan'}</p><small>${patients.length ? 'Coba kata pencarian lain.' : 'Riwayat akan tampil di sini setelah pemeriksaan disimpan.'}</small></div>`;
    return;
  }

  patientList.innerHTML = filtered.map((patient) => {
    const initials = patient.name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toLocaleUpperCase('id');
    return `<button class="patient-item ${activePatientRowId === patient.id ? 'active' : ''}" data-patient-id="${patient.id}" type="button">
      <span class="patient-item-top"><span class="avatar">${escapeHtml(initials)}</span><span><span class="patient-name">${escapeHtml(patient.name)}</span><span class="patient-id">ID: ${escapeHtml(patient.patient_id)}</span></span></span>
      <span class="patient-meta"><span>${patient.check_count} pemeriksaan</span><span>${patient.last_checked_at ? formatDate(patient.last_checked_at) : ''}</span></span>
    </button>`;
  }).join('');

  patientList.querySelectorAll('[data-patient-id]').forEach((button) => {
    button.addEventListener('click', () => loadPatientHistory(Number(button.dataset.patientId)));
  });
}

async function loadPatientHistory(patientRowId) {
  try {
    const response = await fetch(`/api/patients/${patientRowId}/checks`);
    if (!response.ok) throw new Error('Riwayat pemeriksaan gagal dimuat.');
    const data = await response.json();
    activePatientRowId = patientRowId;
    renderPatients();
    historyDetail.hidden = false;
    historyDetail.innerHTML = `<div class="detail-title"><span>Riwayat (${data.checks.length})</span><button type="button" id="close-history" aria-label="Tutup detail riwayat">Tutup</button></div>
      ${data.checks.map((check) => `<article class="check-card">
        <div class="check-date">${formatDate(check.checked_at)}</div>
        <div class="check-result"><span>${escapeHtml(check.diagnosis)} ${check.model_status === 'ready' ? '<span class="model-pill">MODEL</span>' : '<span class="demo-pill">DEMO</span>'}</span><span>${Math.round(check.probability * 100)}%</span></div>
        <div class="check-values">Kehamilan ${check.inputs.pregnancies} · Glukosa ${check.inputs.glucose} mg/dL · Tekanan darah ${check.inputs.blood_pressure} mmHg<br>Ketebalan kulit ${check.inputs.skin_thickness} mm · Insulin ${check.inputs.insulin} mu U/mL · BMI ${check.inputs.bmi} kg/m²<br>Pedigree ${check.inputs.diabetes_pedigree_function} · Usia ${check.inputs.age} tahun</div>
      </article>`).join('')}
      ${data.checks.some((check) => check.model_status !== 'ready') ? '<p class="demo-hint">Riwayat bertanda DEMO dibuat sebelum model terintegrasi; hasil tersebut bukan keluaran model.</p>' : ''}`;
    document.querySelector('#close-history').addEventListener('click', () => {
      activePatientRowId = null;
      historyDetail.hidden = true;
      renderPatients();
    });
  } catch (error) {
    showError(error.message);
  }
}

function inputPayload() {
  const values = Object.fromEntries(new FormData(form).entries());
  return {
    name: values.name.trim(), patient_id: values.patient_id.trim(),
    pregnancies: Number(values.pregnancies), glucose: Number(values.glucose),
    blood_pressure: Number(values.blood_pressure), skin_thickness: Number(values.skin_thickness),
    insulin: Number(values.insulin), bmi: Number(values.bmi),
    diabetes_pedigree_function: Number(values.diabetes_pedigree_function), age: Number(values.age)
  };
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearError();
  submitButton.disabled = true;
  submitButton.textContent = 'Memproses...';
  try {
    const response = await fetch('/api/predict', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(inputPayload())
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'Pemeriksaan gagal disimpan.');
    document.querySelector('#result-diagnosis').textContent = data.check.diagnosis;
    document.querySelector('#result-probability').textContent = `${Math.round(data.check.probability * 100)}%`;
    document.querySelector('#probability-bar').style.width = `${data.check.probability * 100}%`;
    document.querySelector('#result-note').textContent = `${data.model_message} Data input dan hasil sudah disimpan untuk ${data.patient.name} (ID ${data.patient.patient_id}).`;
    resultCard.hidden = false;
    await refreshPatients();
  } catch (error) {
    showError(error.message || 'Tidak dapat menghubungi API lokal. Pastikan server sedang berjalan.');
  } finally {
    submitButton.disabled = false;
    submitButton.innerHTML = 'Simpan &amp; lihat hasil <span aria-hidden="true">→</span>';
  }
});

document.querySelector('#random-fill').addEventListener('click', () => {
  const examples = [
    { name: 'Siti Rahmawati', id: 'RM-00125', pregnancies: 1, glucose: 96, bp: 70, skin: 24, insulin: 85, bmi: 24.5, dpf: 0.3, age: 29 },
    { name: 'Budi Santoso', id: 'RM-00218', pregnancies: 4, glucose: 148, bp: 82, skin: 32, insulin: 130, bmi: 31.4, dpf: 0.62, age: 51 },
    { name: 'Dewi Lestari', id: 'RM-00307', pregnancies: 0, glucose: 112, bp: 68, skin: 28, insulin: 92, bmi: 27.1, dpf: 0.41, age: 36 },
    { name: 'Agus Pratama', id: 'RM-00442', pregnancies: 6, glucose: 164, bp: 84, skin: 35, insulin: 0, bmi: 36.2, dpf: 0.65, age: 48 },
    { name: 'Maya Putri', id: 'RM-00563', pregnancies: 2, glucose: 121, bp: 74, skin: 30, insulin: 110, bmi: 29.2, dpf: 0.37, age: 33 }
  ];
  const example = examples[Math.floor(Math.random() * examples.length)];
  const values = {
    name: example.name, patient_id: example.id, pregnancies: example.pregnancies,
    glucose: example.glucose, blood_pressure: example.bp, skin_thickness: example.skin,
    insulin: example.insulin, bmi: example.bmi,
    diabetes_pedigree_function: example.dpf, age: example.age
  };
  for (const [name, value] of Object.entries(values)) form.elements[name].value = value;
  clearError();
  form.elements.glucose.focus();
});

searchInput.addEventListener('input', renderPatients);
refreshPatients().catch((error) => showError(error.message));
