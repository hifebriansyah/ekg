import os
import glob
import math
import json
import numpy as np
import pandas as pd
import wfdb
from scipy.signal import butter, filtfilt, resample_poly
from sklearn.metrics import accuracy_score, recall_score, precision_score, f1_score, roc_auc_score, confusion_matrix, roc_curve
import tensorflow as tf

BASE_DIR = 'd:/ekgbaru/ml_engine'
AFDB_DIR = os.path.join(BASE_DIR, 'raw_data', 'afdb')
MODEL_PATH = os.path.join(BASE_DIR, 'cnn_lstm_model.keras')
RESULTS_DIR = os.path.join(BASE_DIR, 'results')
METADATA_PATH = os.path.join(RESULTS_DIR, 'final_model_metadata.json')

TARGET_FS = 128
WINDOW_SEC = 10
WINDOW_SIZE = TARGET_FS * WINDOW_SEC

def apply_bandpass_filter(data, fs=250, lowcut=0.5, highcut=40.0, order=3):
    nyquist = 0.5 * fs
    low = lowcut / nyquist
    high = highcut / nyquist
    b, a = butter(order, [low, high], btype='band')
    return filtfilt(b, a, data)

def process_afdb_record(rec_path):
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
        label_val = 1 if np.mean(w_lbl) >= 0.5 else 0
        X_segs.append(norm_sig)
        y_segs.append(label_val)
        
    return X_segs, y_segs

def find_record_dir(root):
    max_dats = 0
    candidate = root
    for dirpath, _, files in os.walk(root):
        dats = sum(1 for f in files if f.endswith('.dat'))
        if dats > max_dats:
            max_dats = dats
            candidate = dirpath
    return candidate

print("=================================================================", flush=True)
print(" RUNNING EXACT AFDB EVALUATION & EXTRACTING LITERAL METRICS", flush=True)
print("=================================================================", flush=True)

target_afdb_dir = find_record_dir(AFDB_DIR)
hea_files = sorted(glob.glob(os.path.join(target_afdb_dir, "*.hea")))
valid_records = [os.path.splitext(os.path.basename(h))[0] for h in hea_files 
                 if os.path.exists(os.path.join(target_afdb_dir, os.path.splitext(os.path.basename(h))[0] + '.dat'))]

all_X, all_y = [], []
for r in valid_records:
    x_rec, y_rec = process_afdb_record(os.path.join(target_afdb_dir, r))
    all_X.extend(x_rec)
    all_y.extend(y_rec)

X_arr = np.array(all_X, dtype=np.float32).reshape((-1, WINDOW_SIZE, 1))
y_arr = np.array(all_y, dtype=np.int32)

print(f"Total Segmen AFDB: {len(y_arr):,} (AF: {sum(y_arr):,}, Non-AF: {len(y_arr)-sum(y_arr):,})", flush=True)

model = tf.keras.models.load_model(MODEL_PATH)
pred_probs = model.predict(X_arr, batch_size=1024, verbose=0).ravel()

# Exact ROC curve
fpr_ext, tpr_ext, th_ext = roc_curve(y_arr, pred_probs)
auc_ext = float(roc_auc_score(y_arr, pred_probs))
print(f"Exact AFDB ROC-AUC: {auc_ext:.6f}", flush=True)

# Save exact ROC curve .npz
np.savez_compressed(
    os.path.join(RESULTS_DIR, 'roc_curve_data_afdb_external.npz'),
    fpr=fpr_ext, tpr=tpr_ext, thresholds=th_ext, auc=auc_ext
)

# Exact confusion matrices for all 3 operational thresholds
th_list = [('calibrated_cv_T', 0.5763), ('default_0.50', 0.50), ('operational_0.85', 0.85)]
for mode_name, th_val in th_list:
    preds = (pred_probs >= th_val).astype(int)
    cm = confusion_matrix(y_arr, preds)
    tn, fp, fn, tp = cm.ravel()
    acc = accuracy_score(y_arr, preds)
    sens = recall_score(y_arr, preds, zero_division=0)
    spec = float(tn) / float(tn + fp)
    prec = precision_score(y_arr, preds, zero_division=0)
    f1 = f1_score(y_arr, preds, zero_division=0)
    
    print(f"\n--- [{mode_name} (T={th_val:.4f})] ---")
    print(f"  Confusion Matrix: TN={tn:,}, FP={fp:,}, FN={fn:,}, TP={tp:,}")
    print(f"  Acc: {acc*100:.2f}% | Sens: {sens*100:.2f}% | Spec: {spec*100:.2f}% | Prec: {prec*100:.2f}% | F1: {f1*100:.2f}%")
    
    # Simpan npy dan json
    np.save(os.path.join(RESULTS_DIR, f'external_afdb_confusion_matrix_{mode_name}.npy'), cm)
    cm_detail = {
        'threshold_mode': mode_name,
        'threshold_val': th_val,
        'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp),
        'accuracy': float(acc), 'sensitivity': float(sens), 'specificity': float(spec),
        'precision': float(prec), 'f1_score': float(f1), 'roc_auc': float(auc_ext)
    }
    with open(os.path.join(RESULTS_DIR, f'external_afdb_confusion_matrix_{mode_name}.json'), 'w') as f:
        json.dump(cm_detail, f, indent=4)

print("\n[SUCCESS] Exact AFDB data exported!", flush=True)
