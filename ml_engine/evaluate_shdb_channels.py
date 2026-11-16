import os
import numpy as np
import pandas as pd
import wfdb
from scipy.signal import butter, filtfilt, find_peaks

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SHDB_DIR = os.path.join(BASE_DIR, 'raw_data', 'shdb-af')

# Load patient mapping
shdb_csv = os.path.join(SHDB_DIR, 'AdditionalData.csv')
df_meta = pd.read_csv(shdb_csv)
rec_to_pat = {}
for _, row in df_meta.iterrows():
    rec_id = f"{int(row['Data_ID']):03d}"
    rec_to_pat[rec_id] = str(row['Subject_ID']).strip()

def pan_tompkins(sig, fs=200):
    if len(sig) == 0:
        return np.array([], dtype=int)
    nyq = 0.5 * fs
    b, a = butter(2, [5.0 / nyq, 15.0 / nyq], btype='band')
    sig_clean = np.nan_to_num(sig)
    sig_bp = filtfilt(b, a, sig_clean)
    diff_sig = np.diff(sig_bp) ** 2
    
    win_size = max(1, int(0.15 * fs))
    # Menggunakan moving average via cumsum agar jauh lebih cepat dari np.convolve
    cumsum = np.cumsum(np.insert(diff_sig, 0, 0))
    mwi = (cumsum[win_size:] - cumsum[:-win_size]) / win_size
    # pad agar panjangnya sama
    pad_left = win_size // 2
    pad_right = len(diff_sig) - len(mwi) - pad_left
    mwi = np.pad(mwi, (pad_left, pad_right), mode='edge')
    
    threshold = np.mean(mwi) + 0.5 * np.std(mwi)
    min_dist = max(1, int(0.3 * fs))
    peaks, _ = find_peaks(mwi, distance=min_dist, height=threshold)
    return peaks

def calc_fallback(peaks, sig_len, fs=200, win_sec=10):
    win = int(win_sec * fs)
    n = sig_len // win
    if n == 0:
        return 0, 0, 0.0
    bins = np.arange(n + 1) * win
    counts, _ = np.histogram(peaks, bins=bins)
    fb = int(np.sum(counts < 3))
    return fb, n, (fb / n) * 100.0

recs = sorted([f[:-4] for f in os.listdir(SHDB_DIR) if f.endswith('.hea') and os.path.exists(os.path.join(SHDB_DIR, f[:-4]+'.atr'))])
print(f"Total SHDB-AF beranotasi: {len(recs)} rekaman", flush=True)

results = []
for idx, r in enumerate(recs, 1):
    rec_path = os.path.join(SHDB_DIR, r)
    record = wfdb.rdrecord(rec_path)
    fs = record.fs
    s0 = record.p_signal[:, 0]
    s1 = record.p_signal[:, 1]
    
    p0 = pan_tompkins(s0, fs)
    p1 = pan_tompkins(s1, fs)
    
    fb0, n0, pct0 = calc_fallback(p0, len(s0), fs)
    fb1, n1, pct1 = calc_fallback(p1, len(s1), fs)
    
    best_ch = 0 if pct0 <= pct1 else 1
    best_pct = pct0 if best_ch == 0 else pct1
    best_peaks = len(p0) if best_ch == 0 else len(p1)
    
    # Hitung AF burden dari anotasi atr
    ann = wfdb.rdann(rec_path, 'atr')
    win_len = int(10 * fs)
    n_win = len(s0) // win_len
    # Bangun label jendela dari aux_note
    current_label = 0
    sample_labels = np.zeros(len(s0), dtype=np.int8)
    for s_idx, note in zip(ann.sample, ann.aux_note):
        clean_note = note.strip().strip('\x00').strip()
        if '(AFIB' in clean_note or '(AFL' in clean_note:
            current_label = 1
        elif '(' in clean_note:
            current_label = 0
        if s_idx < len(s0):
            sample_labels[s_idx:] = current_label
    af_wins = 0
    for w in range(n_win):
        w_mid = w * win_len + win_len // 2
        if sample_labels[w_mid] == 1:
            af_wins += 1
    af_burden = (af_wins / max(1, n_win)) * 100.0
    
    pat_id = rec_to_pat.get(r, r)
    
    results.append({
        'record': r,
        'patient_id': f"shdb-af_patient_{pat_id}",
        'fs': fs,
        'ch0_peaks': len(p0),
        'ch0_fallback_pct': round(pct0, 2),
        'ch1_peaks': len(p1),
        'ch1_fallback_pct': round(pct1, 2),
        'best_channel': best_ch,
        'best_fallback_pct': round(best_pct, 2),
        'best_peaks': best_peaks,
        'af_burden_pct': round(af_burden, 2),
        'total_windows': n0
    })
    
    if idx % 20 == 0 or idx == len(recs):
        print(f" Progres SHDB-AF: {idx}/{len(recs)}...", flush=True)

df_out = pd.DataFrame(results)
csv_path = os.path.join(BASE_DIR, 'shdb_98_channel_comparison.csv')
df_out.to_csv(csv_path, index=False)
print(f"[SELESAI] Hasil tersimpan di {csv_path}", flush=True)

# Ringkasan
print("\n=== RINGKASAN PEMILIHAN KANAL SHDB-AF ===")
print(f"Total Rekaman : {len(df_out)}")
print(f"Pilih Kanal 0 : {sum(df_out['best_channel'] == 0)}")
print(f"Pilih Kanal 1 : {sum(df_out['best_channel'] == 1)}")
print(f"Rekaman dengan fallback Ch0 >= 20% : {len(df_out[df_out['ch0_fallback_pct'] >= 20.0])}")
print(f"Rekaman dengan fallback Best Ch >= 20% : {len(df_out[df_out['best_fallback_pct'] >= 20.0])}")
if len(df_out[df_out['best_fallback_pct'] >= 20.0]) > 0:
    print("\nRekaman SHDB-AF dengan Best Fallback >= 20%:")
    print(df_out[df_out['best_fallback_pct'] >= 20.0][['record', 'patient_id', 'best_channel', 'best_fallback_pct', 'af_burden_pct']])
