import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score

# 1. Simulasi Dataset Historis (1.000 catatan aktivitas & konsumsi air)
np.random.seed(42)
n_samples = 1000

data = pd.DataFrame({
    'langkah_sejak_minum': np.random.randint(0, 3000, n_samples),
    'skor_intensitas': np.random.uniform(1.0, 5.0, n_samples),     # 1=istirahat, 5=lari
    'suhu_c': np.random.uniform(22.0, 38.0, n_samples),
    'kelembapan_persen': np.random.uniform(40.0, 90.0, n_samples),
    'durasi_luar_ruangan': np.random.randint(0, 60, n_samples),    # menit
    'waktu_sejak_minum': np.random.randint(5, 180, n_samples)      # menit
})

# Target: Konsumsi air aktual (ml) dengan pola non-linear + noise alami
noise = np.random.normal(0, 15, n_samples)
data['konsumsi_air_ml'] = (
    50
    + (data['langkah_sejak_minum'] * 0.08)
    + (data['skor_intensitas'] * 18)
    + (np.maximum(0, data['suhu_c'] - 26) * 12)
    + (data['durasi_luar_ruangan'] * 1.1)
    + (data['waktu_sejak_minum'] * 0.9)
    + noise
).clip(50, 700)

# 2. Pembagian Data Latih (80%) dan Data Uji (20%)
X = data.drop(columns=['konsumsi_air_ml'])
y = data['konsumsi_air_ml']
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 3. Pelatihan Model Gradient Boosting Regressor
model = GradientBoostingRegressor(n_estimators=150, learning_rate=0.08, max_depth=4, random_state=42)
model.fit(X_train, y_train)

# 4. Evaluasi Performa Model
y_pred = model.predict(X_test)
print("=== Hasil Evaluasi Model Gradient Boosting ===")
print(f"MAE  : {mean_absolute_error(y_test, y_pred):.2f} ml")
print(f"RMSE : {root_mean_squared_error(y_test, y_pred):.2f} ml")
print(f"R²   : {r2_score(y_test, y_pred):.4f}")

# 5. Simpan Model
joblib.dump(model, 'backend/model_hidrasi.pkl')
print("Model berhasil disimpan ke backend/model_hidrasi.pkl")