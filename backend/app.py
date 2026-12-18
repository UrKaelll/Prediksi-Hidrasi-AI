from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib
import pandas as pd
import os
from pathlib import Path

from google import genai
from google.genai import types


# =====================================================
# 1. INISIALISASI FLASK
# =====================================================

app = Flask(__name__)
CORS(app)


# =====================================================
# 2. MEMUAT MODEL GRADIENT BOOSTING
# =====================================================

# Mengambil lokasi folder tempat app.py berada
BASE_DIR = Path(__file__).resolve().parent

# Model berada satu folder dengan app.py
MODEL_PATH = BASE_DIR / "model_hidrasi.pkl"

# Memeriksa keberadaan file model
if not MODEL_PATH.exists():
    raise FileNotFoundError(
        f"File model tidak ditemukan: {MODEL_PATH}. "
        "Pastikan model_hidrasi.pkl berada di folder backend."
    )

# Memuat model yang telah dilatih
model = joblib.load(MODEL_PATH)

print("Model Gradient Boosting berhasil dimuat!")
print(f"Lokasi model: {MODEL_PATH}")


# =====================================================
# 3. KONFIGURASI GEMINI API
# =====================================================

# Gunakan environment variable, bukan menuliskan API Key
# langsung di dalam kode.

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

client = None

if GEMINI_API_KEY:
    try:
        client = genai.Client(api_key=GEMINI_API_KEY)
        print("Konfigurasi Gemini API berhasil disiapkan!")
    except Exception as e:
        print(f"Gagal menginisialisasi Gemini API: {e}")
else:
    print("Gemini API Key belum diatur. HydroAgent menggunakan mode cadangan lokal.")


# Ambang notifikasi prediksi
AMBANG_NOTIFIKASI_ML = 200.0


# =====================================================
# 4. ENDPOINT ROOT & PEMERIKSAAN KONEKSI API
# =====================================================

@app.route('/', methods=['GET'])
def index():
    return jsonify({
        'status': 'ok',
        'service': 'HydroAgent Python API',
        'model_loaded': model is not None,
        'gemini_configured': client is not None,
        'endpoints': {
            'health': 'GET /health',
            'predict': 'POST /predict',
            'chat': 'POST /agent/chat'
        }
    })


@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'ok',
        'message': 'API Python berjalan',
        'model_loaded': model is not None
    })


# =====================================================
# 5. FUNGSI ANALISIS CEPAT HYDROAGENT
# =====================================================

def analisis_cepat(data, prediksi_ml):
    """Analisis kondisi pengguna tanpa memanggil Gemini API."""

    langkah = data.get('langkah', 0)
    suhu = data.get('suhu', 27)
    intensitas = data.get('intensitas', 2.5)
    durasi_luar = data.get('durasi_luar', 0)
    waktu_sejak_minum = data.get('waktu_sejak_minum', 0)

    lokasi = "luar ruangan" if durasi_luar > 0 else "dalam ruangan"

    faktor = []

    if langkah >= 1000:
        faktor.append(f"aktivitas tinggi ({langkah} langkah)")

    if suhu >= 31:
        faktor.append(f"suhu panas ({suhu}°C di {lokasi})")

    if intensitas >= 3.5:
        faktor.append("intensitas olahraga")

    if waktu_sejak_minum >= 45:
        faktor.append(f"jeda minum {waktu_sejak_minum} menit")

    alasan = (
        ", ".join(faktor)
        if faktor
        else "aktivitas ringan dan suhu stabil"
    )

    if prediksi_ml >= AMBANG_NOTIFIKASI_ML:
        return (
            "PERLU_MINUM",
            f"🚨 Prediksi AI mencapai {prediksi_ml:.1f} ml "
            f"karena {alasan}. Waktunya minum air!"
        )

    elif prediksi_ml >= 150:
        return (
            "WASPADA",
            f"⚠️ Prediksi AI {prediksi_ml:.1f} ml "
            f"({alasan}). Siapkan air minum segera."
        )

    else:
        return (
            "AMAN",
            f"✅ Kondisi aman (prediksi {prediksi_ml:.1f} ml) "
            f"dengan {alasan}."
        )


# =====================================================
# 6. ENDPOINT PREDIKSI MACHINE LEARNING
# =====================================================

@app.route('/predict', methods=['POST'])
def predict():
    try:
        payload = request.get_json(silent=True)

        if not payload:
            return jsonify({
                'error': 'Data input tidak ditemukan.'
            }), 400

        fitur_wajib = [
            'langkah',
            'intensitas',
            'suhu',
            'kelembapan',
            'durasi_luar',
            'waktu_sejak_minum'
        ]

        for fitur in fitur_wajib:
            if fitur not in payload:
                return jsonify({
                    'error': f'Fitur {fitur} tidak ditemukan.'
                }), 400

        # Menyiapkan data untuk model Gradient Boosting
        fitur = pd.DataFrame([{
            'langkah_sejak_minum': payload['langkah'],
            'skor_intensitas': payload['intensitas'],
            'suhu_c': payload['suhu'],
            'kelembapan_persen': payload['kelembapan'],
            'durasi_luar_ruangan': payload['durasi_luar'],
            'waktu_sejak_minum': payload['waktu_sejak_minum']
        }])

        # Melakukan prediksi
        prediksi_ml = float(model.predict(fitur)[0])

        # Analisis kondisi oleh HydroAgent
        status, saran_agent = analisis_cepat(
            payload,
            prediksi_ml
        )

        tampilkan_popup = (
            prediksi_ml >= AMBANG_NOTIFIKASI_ML
        )

        return jsonify({
            'prediksi_ml': round(prediksi_ml, 1),
            'tampilkan_popup': tampilkan_popup,
            'status_agent': status,
            'saran_agent': saran_agent
        })

    except Exception as e:
        print(f"ERROR PREDIKSI: {e}")
        return jsonify({
            'error': str(e)
        }), 500


# =====================================================
# 7. ENDPOINT CHAT HYDROAGENT
# =====================================================

@app.route('/agent/chat', methods=['POST'])
def agent_chat():
    payload = request.get_json(silent=True) or {}

    pertanyaan_user = payload.get('pesan', '').strip()
    state = payload.get('state', {})

    if not pertanyaan_user:
        return jsonify({
            'balasan': 'Silakan masukkan pertanyaan terlebih dahulu.'
        }), 400

    if not isinstance(state, dict):
        state = {}

    # Instruksi sistem HydroAgent
    system_instruction = f"""
    Kamu adalah HydroAgent, asisten kecerdasan buatan pada
    aplikasi simulasi pengingat minum air berbasis Supervised Learning.

    PERAN SISTEM:

    - Model prediksi utama menggunakan Gradient Boosting Regressor.
    - Tugasmu menjelaskan kondisi pengguna berdasarkan data sensor
      dan hasil prediksi Machine Learning.
    - Gunakan Bahasa Indonesia yang ramah dan mudah dipahami.
    - Kamu merupakan asisten pengingat hidrasi, BUKAN alat diagnosis
      medis atau pendeteksi dehidrasi klinis.

    DATA PENGGUNA SAAT INI:

    - Jumlah langkah: {state.get('langkah', 0)} langkah.
    - Intensitas aktivitas: {state.get('intensitas', 2.5)}.
    - Suhu lingkungan: {state.get('suhu', 27)}°C.
    - Kelembapan udara: {state.get('kelembapan', 60)}%.
    - Durasi luar ruangan: {state.get('durasi_luar', 0)} menit.
    - Waktu sejak minum: {state.get('waktu_sejak_minum', 0)} menit.
    - Prediksi konsumsi air: {state.get('prediksi_ml', 0)} ml.

    Ambang notifikasi adalah >= 200 ml.

    Jawab pertanyaan secara langsung dan hubungkan dengan kondisi
    pengguna jika relevan.

    Gunakan maksimal 3-4 kalimat.
    """

    # Mencoba menggunakan Gemini API
    daftar_model = [
        'gemini-3.5-flash-lite',
        'gemini-3.0-flash',
        'gemini-2.5-flash-lite'
    ]

    if client is not None:
        for nama_model in daftar_model:
            try:
                response = client.models.generate_content(
                    model=nama_model,
                    contents=pertanyaan_user,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=0.5
                    )
                )

                if response.text:
                    return jsonify({
                        'balasan': response.text
                    })

            except Exception as e:
                print(
                    f"Gemini model {nama_model} gagal: {e}"
                )

    # MODE CADANGAN LOKAL
    prediksi = float(state.get('prediksi_ml', 0) or 0)

    _, saran_lokal = analisis_cepat(
        state,
        prediksi
    )

    balasan = (
        f"(Mode Cadangan Lokal) {saran_lokal} "
        f"Saat ini tercatat {state.get('langkah', 0)} langkah "
        f"pada suhu {state.get('suhu', 27)}°C dengan "
        f"prediksi konsumsi {prediksi:.1f} ml."
    )

    return jsonify({
        'balasan': balasan
    })


# =====================================================
# 8. MENJALANKAN SERVER PYTHON
# =====================================================

if __name__ == '__main__':
    print("\n======================================")
    print(" HYDROAGENT PYTHON API")
    print("======================================")
    print("API Root   : http://127.0.0.1:5000/")
    print("API Health : http://127.0.0.1:5000/health")
    print("API Predict: http://127.0.0.1:5000/predict")
    print("API Chat   : http://127.0.0.1:5000/agent/chat")
    print("======================================\n")

    app.run(
        host='127.0.0.1',
        port=5000,
        debug=True
    )