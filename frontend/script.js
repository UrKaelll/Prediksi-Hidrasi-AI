const API_BASE_URL = 'https://prediksi-hidrasi-ai-crmz.vercel.app';

let langkah = 0;
let waktuSejakMinum = 5;
let durasiLuar = 0;
let totalMinum = 0;
let prediksiTerakhir = 0;
let sedangBerjalan = true;
let jedaNotifikasi = false;

const walker = document.getElementById('walker');
const sceneBg = document.getElementById('scene-bg');
const modeSelect = document.getElementById('mode-aktivitas');
const lokasiSelect = document.getElementById('lokasi');
const suhuInput = document.getElementById('input-suhu');
const kelembapanInput = document.getElementById('input-kelembapan');

suhuInput.addEventListener('input', () => {
  document.getElementById('val-suhu').textContent = suhuInput.value;
  updateWeatherBadge();
  kirimPrediksiKeAI();
});

kelembapanInput.addEventListener('input', () => {
  document.getElementById('val-kelembapan').textContent = kelembapanInput.value;
  updateWeatherBadge();
  kirimPrediksiKeAI();
});

lokasiSelect.addEventListener('change', () => {
  const isOutdoor = lokasiSelect.value === 'outdoor';
  sceneBg.classList.toggle('outdoor', isOutdoor);
  document.getElementById('env-badge').textContent = isOutdoor ? '☀️ Luar Ruangan' : '🏢 Dalam Ruangan';
  kirimPrediksiKeAI();
});

modeSelect.addEventListener('change', () => {
  const speed = parseInt(modeSelect.selectedOptions[0].dataset.speed);
  if (speed === 0) {
    walker.classList.remove('walking');
    sceneBg.classList.add('paused');
  } else if (sedangBerjalan) {
    walker.classList.add('walking');
    sceneBg.classList.remove('paused');
  }
  kirimPrediksiKeAI();
});

document.getElementById('btn-toggle').addEventListener('click', (e) => {
  sedangBerjalan = !sedangBerjalan;
  walker.classList.toggle('walking', sedangBerjalan);
  sceneBg.classList.toggle('paused', !sedangBerjalan);
  e.target.textContent = sedangBerjalan ? '⏸ Jeda Jalan' : '▶️ Lanjut Jalan';
});

function updateWeatherBadge() {
  document.getElementById('weather-badge').textContent = `🌡️ ${suhuInput.value}°C | 💧 ${kelembapanInput.value}%`;
}

setInterval(() => {
  if (!sedangBerjalan) return;
  const speed = parseInt(modeSelect.selectedOptions[0].dataset.speed);
  if (speed > 0) {
    langkah += speed * 4;
    waktuSejakMinum += 1;
    if (lokasiSelect.value === 'outdoor') durasiLuar += 1;
    perbaruiTampilan();
    kirimPrediksiKeAI();
  }
}, 1000);

function tambahLangkahCepat(jumlah) {
  langkah += jumlah;
  waktuSejakMinum += Math.round(jumlah / 50);
  if (lokasiSelect.value === 'outdoor') durasiLuar += Math.round(jumlah / 50);
  perbaruiTampilan();
  kirimPrediksiKeAI();
}

function perbaruiTampilan() {
  document.getElementById('disp-langkah').textContent = langkah.toLocaleString('id-ID');
  document.getElementById('disp-waktu').textContent = `${waktuSejakMinum} mnt`;
  document.getElementById('disp-total-minum').textContent = `${totalMinum} ml`;
}

function getCurrentState() {
  return {
    langkah: langkah,
    intensitas: parseFloat(modeSelect.value),
    suhu: parseFloat(suhuInput.value),
    kelembapan: parseFloat(kelembapanInput.value),
    durasi_luar: durasiLuar,
    waktu_sejak_minum: waktuSejakMinum,
    prediksi_ml: prediksiTerakhir
  };
}

async function kirimPrediksiKeAI() {
  try {
    const res = await fetch(`${API_BASE_URL}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(getCurrentState())
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const hasil = await res.json();
    prediksiTerakhir = hasil.prediksi_ml;

    document.getElementById('api-status').className = 'badge badge-online';
    document.getElementById('api-status').textContent = '● API Python Terhubung';

    // Update UI Prediksi & Penalaran Agent
    document.getElementById('disp-prediksi').textContent = hasil.prediksi_ml;
    document.getElementById('agent-live-thought').textContent = hasil.saran_agent;
    document.getElementById('agent-state-badge').textContent = `Status: ${hasil.status_agent}`;

    const persen = Math.min(100, (hasil.prediksi_ml / 250) * 100);
    const bar = document.getElementById('pred-bar');
    bar.style.width = `${persen}%`;
    bar.style.background = hasil.tampilkan_popup ? '#dc2626' : '#2563eb';

    if (hasil.tampilkan_popup && !jedaNotifikasi) {
      document.getElementById('popup-reason').textContent = hasil.saran_agent;
      document.getElementById('popup-modal').classList.remove('hidden');
    }
  } catch (err) {
    document.getElementById('api-status').className = 'badge badge-offline';
    document.getElementById('api-status').textContent = '● API Python Terputus';
  }
}

// Fitur Chat Interaktif dengan Artificial Agent
document.getElementById('chat-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const input = document.getElementById('chat-input');
  const teks = input.value.trim();
  if (!teks) return;
  input.value = '';
  await kirimPesanChat(teks);
});

function tanyaCepat(pertanyaan) {
  kirimPesanChat(pertanyaan);
}

async function kirimPesanChat(pesan) {
  const chatBox = document.getElementById('chat-box');
  chatBox.innerHTML += `<div class="msg user">${pesan}</div>`;
  chatBox.scrollTop = chatBox.scrollHeight;

  try {
    const res = await fetch(`${API_BASE_URL}/agent/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pesan: pesan, state: getCurrentState() })
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    chatBox.innerHTML += `<div class="msg agent"><strong>HydroAgent:</strong> ${data.balasan}</div>`;
    chatBox.scrollTop = chatBox.scrollHeight;
  } catch (err) {
    chatBox.innerHTML += `<div class="msg agent"><strong>HydroAgent:</strong> Gagal terhubung ke server Python.</div>`;
  }
}

function catatMinum(ml) {
  totalMinum += ml;
  langkah = 0;
  waktuSejakMinum = 0;
  durasiLuar = 0;
  jedaNotifikasi = false;
  document.getElementById('popup-modal').classList.add('hidden');
  perbaruiTampilan();
  kirimPrediksiKeAI();
}

function tutupPopup() {
  document.getElementById('popup-modal').classList.add('hidden');
  jedaNotifikasi = true;
  setTimeout(() => { jedaNotifikasi = false; }, 10000);
}

perbaruiTampilan();
kirimPrediksiKeAI();