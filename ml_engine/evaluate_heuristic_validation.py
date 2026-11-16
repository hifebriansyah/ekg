import os
import glob
import math
import json
import numpy as np
import pandas as pd
import wfdb
from scipy.signal import butter, filtfilt, resample_poly, find_peaks
from sklearn.metrics import accuracy_score, recall_score, precision_score, f1_score, confusion_matrix
import tensorflow as tf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AFDB_DIR = os.path.join(BASE_DIR, 'raw_data', 'afdb')
MODEL_PATH = os.path.join(BASE_DIR, 'cnn_lstm_model.keras')
if not os.path.exists(MODEL_PATH):
    MODEL_PATH = os.path.join(BASE_DIR, 'cnn_lstm_model.h5')
RESULTS_DIR = os.path.join(BASE_DIR, 'results')

TARGET_FS = 128
WINDOW_SEC = 10
WINDOW_SIZE = TARGET_FS * WINDOW_SEC
THRESHOLD = 0.5763

def apply_bandpass_filter(data, fs=250, lowcut=0.5, highcut=40.0, order=3):
    nyquist = 0.5 * fs
    low = lowcut / nyquist
    high = highcut / nyquist
    b, a = butter(order, [low, high], btype='band')
    return filtfilt(b, a, data)

def process_record(rec_path):
    record = wfdb.rdrecord(rec_path)
    ann = wfdb.rdann(rec_path, 'atr')
    fs = record.fs
    sig = record.p_signal[:, 0]
    
    if np.any(np.isnan(sig)) or np.any(np.isinf(sig)):
        sig = np.nan_to_num(sig, nan=0.0, posinf=0.0, neginf=0.0)
        
    sig_filtered = apply_bandpass_filter(sig, fs=fs)
    g = math.gcd(TARGET_FS, int(round(fs)))
    up = TARGET_FS // g
    down = int(round(fs)) // g
    sig_resampled = resample_poly(sig_filtered, up, down)
    ann_samples = np.round(ann.sample * up / down).astype(int)
    
    labels = np.zeros(len(sig_resampled), dtype=np.int32)
    current_label = 0
    aux_notes = getattr(ann, 'aux_note', None)
    
    for i, sample in enumerate(ann_samples):
        note = aux_notes[i] if aux_notes is not None and i < len(aux_notes) else ''
        clean = note.replace('\x00', '').strip().upper() if isinstance(note, str) else ''
        if clean.startswith('('):
            current_label = 1 if clean.startswith(('(AFIB', '(AFL')) else 0
            
        next_sample = ann_samples[i + 1] if i + 1 < len(ann_samples) else len(sig_resampled)
        start_idx = max(0, min(sample, len(labels)))
        end_idx = max(0, min(next_sample, len(labels)))
        if start_idx < end_idx:
            labels[start_idx:end_idx] = current_label
            
    X_segs, y_segs = [], []
    for i in range(0, len(sig_resampled) - WINDOW_SIZE + 1, WINDOW_SIZE):
        w_sig = sig_resampled[i : i + WINDOW_SIZE]
        w_lbl = labels[i : i + WINDOW_SIZE]
        std_val = np.std(w_sig)
        norm_sig = (w_sig - np.mean(w_sig)) / std_val if std_val >= 1e-6 else (w_sig - np.mean(w_sig))
        is_afib = 1 if np.mean(w_lbl) >= 0.5 else 0
        X_segs.append(norm_sig.astype(np.float32))
        y_segs.append(is_afib)
        
    return np.array(X_segs), np.array(y_segs)

# --- FUNGSI HEURISTIK DARI 3_api_server.py ---
def apply_heuristics(segment, raw_score, threshold=0.5763):
    is_af = (raw_score >= threshold)
    override_reason = "NONE"
    final_score = raw_score
    
    # 1. Clinical Regularity Guard (Tachycardia Regularity Check)
    # Jika AI mendeteksi potensi AFib namun irama terbukti SANGAT TERATUR (CV_RR < 8%),
    # maka ini adalah Sinus Takikardia Normal (bukan Atrial Fibrilasi).
    if is_af:
        th_peak = np.max(segment) * 0.4
        if th_peak > 0.1:
            peaks, _ = find_peaks(segment, height=th_peak, distance=30)
            if len(peaks) >= 4:
                rr_intervals = np.diff(peaks)
                cv = np.std(rr_intervals) / (np.mean(rr_intervals) + 1e-8)
                if cv < 0.08:
                    is_af = False
                    final_score = 0.10
                    override_reason = "REGULARITY_GUARD"
                    
    # 2. Hybrid Fallback (Bradycardic AFib)
    if not is_af:
        th_brady = np.max(segment) * 0.5
        if th_brady > 0.1:
            peaks, _ = find_peaks(segment, height=th_brady, distance=60)
            if 3 <= len(peaks) <= 8:
                rr_intervals = np.diff(peaks)
                mean_rr = np.mean(rr_intervals)
                cv = np.std(rr_intervals) / (mean_rr + 1e-8)
                if cv > 0.15:
                    is_af = True
                    final_score = min(0.85 + cv, 0.99)
                    override_reason = "HYBRID_FALLBACK"
                    
    return int(is_af), float(final_score), override_reason

def get_metrics(yt, yp):
    cm = confusion_matrix(yt, yp)
    tn, fp, fn, tp = cm.ravel()
    acc = accuracy_score(yt, yp)
    sens = recall_score(yt, yp)
    spec = tn / (tn + fp)
    prec = precision_score(yt, yp, zero_division=0)
    f1 = f1_score(yt, yp, zero_division=0)
    return {
        'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp),
        'accuracy': round(acc * 100, 2),
        'sensitivity': round(sens * 100, 2),
        'specificity': round(spec * 100, 2),
        'precision': round(prec * 100, 2),
        'f1_score': round(f1 * 100, 2)
    }

print("==========================================================================", flush=True)
print(" ITEM 4b: VALIDASI LAYER HEURISTIK (CLINICAL REGULARITY GUARD + FALLBACK)", flush=True)
print(" Evaluasi Komparatif Raw vs Heuristik pada MIT-BIH AFDB (84,334 Windows)", flush=True)
print("==========================================================================", flush=True)

model = tf.keras.models.load_model(MODEL_PATH)
rec_files = sorted(glob.glob(os.path.join(AFDB_DIR, '*.dat')))
valid_files = [f for f in rec_files if not os.path.basename(f).startswith('00735')]

all_y_true = []
all_raw_preds = []
all_heuristic_preds = []
override_counts = {"REGULARITY_GUARD": 0, "HYBRID_FALLBACK": 0, "NONE": 0}

for r_idx, fpath in enumerate(valid_files, 1):
    base_name = os.path.splitext(fpath)[0]
    rec_id = os.path.basename(base_name)
    X_r, y_r = process_record(base_name)
    
    probs = model.predict(X_r[..., np.newaxis], batch_size=256, verbose=0).ravel()
    raw_pred = (probs >= THRESHOLD).astype(int)
    
    heur_pred = []
    for i in range(len(raw_pred)):
        seg = X_r[i]
        score = probs[i]
        h_pred, _, reason = apply_heuristics(seg, score, THRESHOLD)
        heur_pred.append(h_pred)
        override_counts[reason] += 1
        
    all_y_true.extend(y_r)
    all_raw_preds.extend(raw_pred)
    all_heuristic_preds.extend(heur_pred)
    print(f"   [{r_idx:02d}/{len(valid_files)}] Record {rec_id} ({len(y_r):,} windows) processed.", flush=True)

y_true = np.array(all_y_true)
p_raw = np.array(all_raw_preds)
p_heur = np.array(all_heuristic_preds)

m_raw = get_metrics(y_true, p_raw)
m_heur = get_metrics(y_true, p_heur)

summary_data = [
    {
        'configuration': '1. Raw Classifier Only (No Heuristics)',
        'threshold': THRESHOLD,
        'tn': m_raw['tn'], 'fp': m_raw['fp'], 'fn': m_raw['fn'], 'tp': m_raw['tp'],
        'accuracy': m_raw['accuracy'],
        'sensitivity': m_raw['sensitivity'],
        'specificity': m_raw['specificity'],
        'precision': m_raw['precision'],
        'f1_score': m_raw['f1_score']
    },
    {
        'configuration': '2. Proposed System (Raw Classifier + Heuristic Layer)',
        'threshold': THRESHOLD,
        'tn': m_heur['tn'], 'fp': m_heur['fp'], 'fn': m_heur['fn'], 'tp': m_heur['tp'],
        'accuracy': m_heur['accuracy'],
        'sensitivity': m_heur['sensitivity'],
        'specificity': m_heur['specificity'],
        'precision': m_heur['precision'],
        'f1_score': m_heur['f1_score']
    }
]

df_res = pd.DataFrame(summary_data)
out_csv = os.path.join(RESULTS_DIR, 'heuristic_layer_validation_table8b.csv')
df_res.to_csv(out_csv, index=False)

out_json = os.path.join(RESULTS_DIR, 'heuristic_layer_validation_table8b.json')
with open(out_json, 'w', encoding='utf-8') as f:
    json.dump({
        'study': 'Item 4b: Empirical Validation of Clinical Regularity Guard and Hybrid Fallback',
        'dataset': 'PhysioNet MIT-BIH Atrial Fibrillation Database (AFDB, 23 records, 84,334 windows)',
        'operating_threshold': THRESHOLD,
        'override_events': override_counts,
        'metrics_comparison': summary_data
    }, f, indent=4)

print("\n=== HASIL EMPIRIS TABLE 8b (VALIDASI LAYER HEURISTIK) ===")
print(df_res.to_string(index=False))
print(f"\nOverride Events Count: {override_counts}")
