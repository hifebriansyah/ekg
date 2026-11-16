import os
import json
import sqlite3
import numpy as np
from scipy.signal import butter, filtfilt, resample_poly, find_peaks
import tensorflow as tf

print("=================================================================", flush=True)
print(" BATCH RE-ANALYSIS: 39 SESI EKG MENGGUNAKAN MODEL BARU", flush=True)
print("=================================================================", flush=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.abspath(os.path.join(BASE_DIR, '../webserver/ekg_data.db'))
MODEL_PATH = os.path.join(BASE_DIR, 'cnn_lstm_model.keras')
if not os.path.exists(MODEL_PATH):
    MODEL_PATH = os.path.join(BASE_DIR, 'cnn_lstm_model.h5')

METADATA_PATH = os.path.join(BASE_DIR, 'results', 'final_model_metadata.json')
calibrated_threshold = 0.5763
if os.path.exists(METADATA_PATH):
    try:
        with open(METADATA_PATH, 'r', encoding='utf-8') as f:
            calibrated_threshold = float(json.load(f).get('median_optimal_threshold', 0.5763))
    except Exception:
        pass

print(f"[INFO] Memuat Model AI Baru: {MODEL_PATH}", flush=True)
print(f"[INFO] Menggunakan Threshold Terkalibrasi CV: T* = {calibrated_threshold:.4f}", flush=True)
model = tf.keras.models.load_model(MODEL_PATH)

TARGET_FS = 128
INPUT_FS = 250
WINDOW_SEC = 10
WINDOW_SIZE = TARGET_FS * WINDOW_SEC

def apply_bandpass_filter(data, fs=128, lowcut=0.5, highcut=40.0, order=3):
    nyquist = 0.5 * fs
    low = lowcut / nyquist
    high = highcut / nyquist
    b, a = butter(order, [low, high], btype='band')
    filtered = filtfilt(b, a, data)
    mean = np.mean(filtered)
    std = np.std(filtered)
    return (filtered - mean) / (std + 1e-8)

def count_qrs_peaks(sig, fs=128):
    try:
        nyq = 0.5 * fs
        b, a = butter(2, [5.0 / nyq, 15.0 / nyq], btype='band')
        sig_bp = filtfilt(b, a, np.nan_to_num(sig))
        diff_sig = np.diff(sig_bp)
        sq_sig = diff_sig ** 2
        win_size = max(1, int(0.15 * fs))
        kernel = np.ones(win_size) / win_size
        mwi = np.convolve(sq_sig, kernel, mode='same')
        threshold = np.mean(mwi) + 0.5 * np.std(mwi)
        min_dist = max(1, int(0.3 * fs))
        peaks, _ = find_peaks(mwi, distance=min_dist, height=threshold)
        return len(peaks)
    except Exception:
        return 0

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Ambil semua sesi yang memiliki data ekg
cursor.execute("""
    SELECT s.session_id, s.duration_minutes, s.created_at, COUNT(d.id) as pt_count 
    FROM sessions s 
    JOIN ekg_data d ON s.session_id = d.session_id 
    GROUP BY s.session_id 
    HAVING pt_count > 0 
    ORDER BY s.created_at ASC;
""")
sessions_to_process = cursor.fetchall()
print(f"[INFO] Ditemukan {len(sessions_to_process)} sesi valid untuk dianalisis ulang.\n", flush=True)

processed_count = 0
error_count = 0

for idx, (session_id, duration_minutes, created_at, pt_count) in enumerate(sessions_to_process, 1):
    print(f"[{idx}/{len(sessions_to_process)}] Memproses Sesi {session_id[:8]}... (Durasi: {duration_minutes}m, Rows: {pt_count})...", flush=True)
    
    # Ambil sinyal dari ekg_data
    cursor.execute("SELECT ecg_waveform FROM ekg_data WHERE session_id = ? ORDER BY id ASC;", (session_id,))
    signal_filtered_all = []
    while True:
        rows = cursor.fetchmany(5000)
        if not rows:
            break
        for row in rows:
            try:
                wf = json.loads(row[0])
                signal_filtered_all.extend(wf)
            except Exception:
                pass
                
    if len(signal_filtered_all) < (INPUT_FS * 10): # minimal 10 detik
        print(f"   -> [SKIP] Sinyal terlalu pendek ({len(signal_filtered_all)} sampel).", flush=True)
        report_data = {
            'error_message': 'Durasi rekaman terlalu pendek (kurang dari 10 detik).',
            'is_af': False,
            'af_percentage': 0.0,
            'analysis_duration': round(len(signal_filtered_all) / (INPUT_FS * 60), 2)
        }
        cursor.execute("UPDATE sessions SET ai_status = 'error', ai_report = ? WHERE session_id = ?;", (json.dumps(report_data), session_id))
        conn.commit()
        continue
        
    signal = np.array(signal_filtered_all)
    
    # Batasi durasi maksimal sesuai sesi jika diset
    if duration_minutes and duration_minutes > 0:
        max_samples = int(duration_minutes * 60 * INPUT_FS)
        if len(signal) > max_samples:
            signal = signal[:max_samples]
            
    # Resample ke TARGET_FS (128 Hz)
    signal_resampled = resample_poly(signal, TARGET_FS, INPUT_FS)
    signal_filtered = apply_bandpass_filter(signal_resampled, TARGET_FS)
    
    duration_sec = len(signal_filtered) / TARGET_FS
    
    # SQA Lapis 1: Flatline
    if np.std(signal_filtered) < 0.001:
        print("   -> [FLATLINE] Sinyal datar, elektroda lepas.", flush=True)
        report_data = {
            'error_message': 'Sinyal Terlalu Datar (Flatline). Elektroda terlepas dari kulit.',
            'is_af': False,
            'af_percentage': 0.0,
            'analysis_duration': round(duration_sec / 60, 2)
        }
        cursor.execute("UPDATE sessions SET ai_status = 'error', ai_report = ? WHERE session_id = ?;", (json.dumps(report_data), session_id))
        conn.commit()
        continue
        
    # Deteksi Puncak & Perhitungan Heart Rate
    pos_signal = signal_filtered[signal_filtered > 0]
    r_height_thresh = max(0.45 * np.percentile(pos_signal, 98), np.mean(signal_filtered) + 1.2 * np.std(signal_filtered)) if len(pos_signal) > 0 else (np.mean(signal_filtered) + np.std(signal_filtered))
    peaks, _ = find_peaks(signal_filtered, distance=int(TARGET_FS * 0.24), height=r_height_thresh)
    
    if len(peaks) > 2 and duration_sec > 0:
        hr_avg = round((len(peaks) / duration_sec) * 60)
        rr_intervals_sec = np.diff(peaks) / TARGET_FS
        valid_rr = [rr for rr in rr_intervals_sec if 0.24 <= rr <= 3.0]
        if len(valid_rr) >= 3:
            p05_rr = np.percentile(valid_rr, 5)
            p95_rr = np.percentile(valid_rr, 95)
            hr_max = int(round(60 / p05_rr))
            hr_min = int(round(60 / p95_rr))
        elif len(valid_rr) > 0:
            hr_max = int(round(60 / np.min(valid_rr)))
            hr_min = int(round(60 / np.max(valid_rr)))
        else:
            hr_min = hr_max = hr_avg
        hr_min = max(30, min(hr_min, hr_avg))
        hr_max = min(250, max(hr_max, hr_avg))
    else:
        hr_avg = hr_min = hr_max = 75
        
    # Pemotongan jendela 10-detik
    raw_segments = []
    for i in range(0, len(signal_filtered) - WINDOW_SIZE + 1, WINDOW_SIZE):
        raw_segments.append(signal_filtered[i : i + WINDOW_SIZE])
        
    if len(raw_segments) == 0:
        continue
        
    # Quality Gate Klinis: Filter jendela artefak (< 3 QRS)
    valid_indices = []
    valid_segments = []
    unreadable_indices = []
    
    for w_idx, w_sig in enumerate(raw_segments):
        n_p = count_qrs_peaks(w_sig, fs=TARGET_FS)
        if n_p >= 3:
            std_v = np.std(w_sig)
            norm_s = (w_sig - np.mean(w_sig)) / std_v if std_v >= 1e-6 else (w_sig - np.mean(w_sig))
            valid_segments.append(norm_s)
            valid_indices.append(w_idx)
        else:
            unreadable_indices.append(w_idx)
            
    if len(valid_segments) == 0:
        print("   -> [UNREADABLE] Seluruh jendela artefak.", flush=True)
        report_data = {
            'error_message': 'Seluruh jendela 10-detik tidak terbaca (kurang dari 3 puncak QRS). Elektroda terlepas.',
            'is_af': False,
            'af_percentage': 0.0,
            'analysis_duration': round(len(raw_segments) * 10 / 60, 2)
        }
        cursor.execute("UPDATE sessions SET ai_status = 'error', ai_report = ? WHERE session_id = ?;", (json.dumps(report_data), session_id))
        conn.commit()
        continue
        
    X_mat = np.array(valid_segments, dtype=np.float32).reshape((-1, WINDOW_SIZE, 1))
    predictions = model.predict(X_mat, batch_size=256, verbose=0).ravel()
    
    # Pengelompokan & Clinical Regularity Guard
    window_predictions = []
    for w_i, pred_score in enumerate(predictions):
        segment = valid_segments[w_i]
        orig_w_idx = valid_indices[w_i]
        is_af = int(pred_score >= calibrated_threshold)
        
        # Clinical Regularity Guard: Sinus Takikardia Sangat Teratur
        if is_af:
            th_peak = np.max(segment) * 0.4
            if th_peak > 0.1:
                pks, _ = find_peaks(segment, height=th_peak, distance=30)
                if len(pks) >= 4:
                    rrs = np.diff(pks)
                    cv = np.std(rrs) / (np.mean(rrs) + 1e-8)
                    if cv < 0.08:
                        is_af = 0
                        pred_score = 0.10
                        
        # Hybrid Fallback: Bradycardic Irregular
        if not is_af:
            th_pk = np.max(segment) * 0.5
            if th_pk > 0.1:
                pks, _ = find_peaks(segment, height=th_pk, distance=60)
                if 3 <= len(pks) <= 8:
                    rrs = np.diff(pks)
                    cv = np.std(rrs) / (np.mean(rrs) + 1e-8)
                    if cv > 0.15:
                        is_af = 1
                        pred_score = min(0.85 + cv, 0.99)
                        
        window_predictions.append((orig_w_idx, is_af, float(pred_score)))
        
    # Episode Klinis: Minimal 3 jendela berturut-turut (>= 30 detik)
    episodes = []
    current_run = []
    
    for orig_w_idx, is_af, w_score in window_predictions:
        if is_af:
            current_run.append((orig_w_idx, w_score))
        else:
            if len(current_run) >= 3:
                s_sec = current_run[0][0] * WINDOW_SEC
                e_sec = (current_run[-1][0] + 1) * WINDOW_SEC
                d_sec = len(current_run) * WINDOW_SEC
                m_score = float(np.mean([s for _, s in current_run]))
                episodes.append({
                    'id': len(episodes) + 1,
                    'start': f"{str(int(s_sec // 60)).zfill(2)}:{str(int(s_sec % 60)).zfill(2)}",
                    'end': f"{str(int(e_sec // 60)).zfill(2)}:{str(int(e_sec % 60)).zfill(2)}",
                    'duration': f"{d_sec} detik",
                    'confidence': f"{round(m_score * 100, 1)}%",
                    'windows_count': len(current_run),
                    'mean_score': round(m_score, 4)
                })
            current_run = []
            
    if len(current_run) >= 3:
        s_sec = current_run[0][0] * WINDOW_SEC
        e_sec = (current_run[-1][0] + 1) * WINDOW_SEC
        d_sec = len(current_run) * WINDOW_SEC
        m_score = float(np.mean([s for _, s in current_run]))
        episodes.append({
            'id': len(episodes) + 1,
            'start': f"{str(int(s_sec // 60)).zfill(2)}:{str(int(s_sec % 60)).zfill(2)}",
            'end': f"{str(int(e_sec // 60)).zfill(2)}:{str(int(e_sec % 60)).zfill(2)}",
            'duration': f"{d_sec} detik",
            'confidence': f"{round(m_score * 100, 1)}%",
            'windows_count': len(current_run),
            'mean_score': round(m_score, 4)
        })
        
    total_analyzed_sec = len(valid_segments) * WINDOW_SEC
    af_duration_sec = sum(ep['windows_count'] * WINDOW_SEC for ep in episodes)
    is_af_detected = len(episodes) > 0
    af_percentage = round((af_duration_sec / max(1, total_analyzed_sec)) * 100, 2)
    
    report_data = {
        'analysis_duration': round(total_analyzed_sec / 60, 2),
        'predicted_by': 'Model CNN-LSTM Terkalibrasi (CV T*=0.5763)',
        'is_af': is_af_detected,
        'overall_status': 'Episode Atrial Fibrillation Terdeteksi (durasi >= 30 detik)' if is_af_detected else 'AF Tidak Terdeteksi',
        'normal_rhythm': round((total_analyzed_sec - af_duration_sec) / 60, 2),
        'af_duration': round(af_duration_sec / 60, 2),
        'af_percentage': af_percentage,
        'hr_min': hr_min,
        'hr_avg': hr_avg,
        'hr_max': hr_max,
        'af_episodes': len(episodes),
        'episodes': episodes,
        'applied_threshold': round(calibrated_threshold, 4),
        'quality_gate': {
            'total_windows': len(raw_segments),
            'readable_windows': len(valid_segments),
            'rejected_unreadable_windows': len(unreadable_indices)
        },
        'clinical_disclaimer': 'Prototipe riset akademis terkalibrasi 5-fold CV (Zero Patient Leakage), bukan alat diagnosis medis resmi.'
    }
    
    cursor.execute("""
        UPDATE sessions 
        SET ai_status = 'completed', ai_report = ? 
        WHERE session_id = ?;
    """, (json.dumps(report_data), session_id))
    conn.commit()
    
    processed_count += 1
    print(f"   -> [SELESAI] AF: {is_af_detected} | Burden: {af_percentage}% | Episodes: {len(episodes)} | HR: {hr_min}-{hr_avg}-{hr_max} BPM", flush=True)

conn.close()
print(f"\n=================================================================", flush=True)
print(f" BATCH RE-ANALYSIS SELESAI: {processed_count} sesi berhasil dianalisis ulang!", flush=True)
print(f"=================================================================", flush=True)
