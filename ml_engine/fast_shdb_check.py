import os
import numpy as np
import pandas as pd
import wfdb
from scipy.signal import butter, filtfilt, find_peaks

SHDB_DIR = r'd:\ekgbaru\ml_engine\raw_data\shdb-af'

def pt(sig, fs=200):
    if len(sig) == 0:
        return np.array([], dtype=int)
    nyq = 0.5 * fs
    b, a = butter(2, [5.0 / nyq, 15.0 / nyq], btype='band')
    sig_clean = np.nan_to_num(sig)
    sig_bp = filtfilt(b, a, sig_clean)
    diff_sig = np.diff(sig_bp) ** 2
    win_size = max(1, int(0.15 * fs))
    cumsum = np.cumsum(np.insert(diff_sig, 0, 0))
    mwi = (cumsum[win_size:] - cumsum[:-win_size]) / win_size
    pad_left = win_size // 2
    pad_right = len(diff_sig) - len(mwi) - pad_left
    mwi = np.pad(mwi, (pad_left, pad_right), mode='edge')
    th = np.mean(mwi) + 0.5 * np.std(mwi)
    peaks, _ = find_peaks(mwi, distance=int(0.3 * fs), height=th)
    return peaks

def calc_fb(peaks, sig_len, fs=200):
    win = int(10 * fs)
    n = sig_len // win
    if n == 0:
        return 0, 0, 0.0
    bins = np.arange(n + 1) * win
    counts, _ = np.histogram(peaks, bins=bins)
    fb = int(np.sum(counts < 3))
    return fb, n, (fb / n) * 100.0

recs = sorted([f[:-4] for f in os.listdir(SHDB_DIR) if f.endswith('.hea') and os.path.exists(os.path.join(SHDB_DIR, f[:-4] + '.atr'))])
ch0_sel = 0
ch1_sel = 0
res = []
for r in recs:
    rec = wfdb.rdrecord(os.path.join(SHDB_DIR, r))
    fs = rec.fs
    s0 = rec.p_signal[:, 0]
    s1 = rec.p_signal[:, 1]
    p0 = pt(s0, fs)
    p1 = pt(s1, fs)
    _, _, pct0 = calc_fb(p0, len(s0), fs)
    _, _, pct1 = calc_fb(p1, len(s1), fs)
    best_ch = 0 if pct0 <= pct1 else 1
    best_pct = pct0 if best_ch == 0 else pct1
    if best_ch == 0:
        ch0_sel += 1
    else:
        ch1_sel += 1
    res.append({'record': r, 'ch0_fb': round(pct0, 2), 'ch1_fb': round(pct1, 2), 'best_ch': best_ch, 'best_fb': round(best_pct, 2)})

df = pd.DataFrame(res)
df.to_csv(r'd:\ekgbaru\ml_engine\shdb_fast_channels.csv', index=False)
print(f"Total SHDB-AF records: {len(df)}")
print(f"Pilih Kanal 0: {ch0_sel}")
print(f"Pilih Kanal 1: {ch1_sel}")
print(f"Rekaman SHDB-AF dengan best_fb >= 20.0%: {len(df[df['best_fb'] >= 20.0])}")
print("\nTop 5 SHDB-AF highest best_fb:")
print(df.sort_values(by='best_fb', ascending=False).head(5))
