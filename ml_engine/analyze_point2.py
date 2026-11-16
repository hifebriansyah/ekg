import os
import json
import glob
import wfdb
import numpy as np
import pandas as pd
from scipy.signal import butter, filtfilt, resample_poly, find_peaks
import concurrent.futures

BASE_DIR = r"d:\ekgbaru\ml_engine"
PROCESSED_DIR = os.path.join(BASE_DIR, "processed")

def pt_continuous(sig, fs=128):
    nyq = 0.5 * fs
    b, a = butter(2, [5.0 / nyq, 15.0 / nyq], btype='band')
    sig_bp = filtfilt(b, a, np.nan_to_num(sig))
    diff_sig = np.diff(sig_bp) ** 2
    win_size = max(1, int(0.15 * fs))
    kernel = np.ones(win_size) / win_size
    mwi = np.convolve(diff_sig, kernel, mode='same')
    th = np.mean(mwi) + 0.5 * np.std(mwi)
    peaks, _ = find_peaks(mwi, distance=max(1, int(0.3 * fs)), height=th)
    return peaks

def analyze_rec_rejections(args):
    rec_tag, r_info = args
    db = r_info['database']
    rec = r_info['record']
    best_ch = r_info['best_channel']
    
    db_dir = os.path.join(BASE_DIR, "raw_data", db)
    rec_path = os.path.join(db_dir, rec)
    
    record = wfdb.rdrecord(rec_path)
    ann = wfdb.rdann(rec_path, 'atr')
    fs = record.fs
    sig = record.p_signal[:, best_ch]
    
    nyquist = 0.5 * fs
    b, a = butter(3, [0.5 / nyquist, 40.0 / nyquist], btype='band')
    sig_filt = filtfilt(b, a, np.nan_to_num(sig))
    
    if int(round(fs)) != 128:
        from math import gcd
        g = gcd(128, int(round(fs)))
        up = 128 // g
        down = int(round(fs)) // g
        sig_res = resample_poly(sig_filt, up, down)
        ann_samples = np.round(ann.sample * up / down).astype(int)
    else:
        sig_res = sig_filt
        ann_samples = ann.sample
        
    peaks = pt_continuous(sig_res, fs=128)
    
    aux_notes = getattr(ann, 'aux_note', None)
    labels = np.zeros(len(sig_res), dtype=np.int32)
    curr_lbl = 0
    for i, s_idx in enumerate(ann_samples):
        note = aux_notes[i] if aux_notes is not None and i < len(aux_notes) else ''
        clean = note.replace('\x00', '').strip().upper() if isinstance(note, str) else ''
        if clean.startswith('('):
            curr_lbl = 1 if clean.startswith(('(AFIB', '(AFL')) else 0
        next_idx = ann_samples[i + 1] if i + 1 < len(ann_samples) else len(sig_res)
        st = max(0, min(s_idx, len(labels)))
        en = max(0, min(next_idx, len(labels)))
        if st < en:
            labels[st:en] = curr_lbl
            
    n_win = len(sig_res) // 1280
    af_ret = 0
    af_rej = 0
    non_af_ret = 0
    non_af_rej = 0
    
    for w in range(n_win):
        st = w * 1280
        en = st + 1280
        w_p = peaks[(peaks >= st) & (peaks < en)] - st
        is_af = 1 if np.mean(labels[st:en]) >= 0.5 else 0
        
        if len(w_p) < 3:
            if is_af == 1:
                af_rej += 1
            else:
                non_af_rej += 1
        else:
            if is_af == 1:
                af_ret += 1
            else:
                non_af_ret += 1
                
    first_sample = ann_samples[0] if len(ann_samples) > 0 else 0
    return db, rec, af_ret, af_rej, non_af_ret, non_af_rej, first_sample

if __name__ == '__main__':
    with open(os.path.join(PROCESSED_DIR, "summary.json")) as f:
        summary = json.load(f)
        
    rec_details = summary['record_details']
    tasks = [(k, v) for k, v in rec_details.items()]
    print(f"Menganalisis penolakan jendela per kelas untuk {len(tasks)} rekaman...")
    
    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=14) as ex:
        futs = [ex.submit(analyze_rec_rejections, t) for t in tasks]
        for f in concurrent.futures.as_completed(futs):
            results.append(f.result())
            
    df_res = pd.DataFrame(results, columns=['db', 'rec', 'af_ret', 'af_rej', 'non_af_ret', 'non_af_rej', 'first_ann_sample'])
    
    print("\n=== HASIL REJECTION RATE PER KELAS ===")
    for db in ['ltafdb', 'shdb-af']:
        sub_df = df_res[df_res['db'] == db]
        tot_af_raw = sub_df['af_ret'].sum() + sub_df['af_rej'].sum()
        tot_non_af_raw = sub_df['non_af_ret'].sum() + sub_df['non_af_rej'].sum()
        
        rej_af = sub_df['af_rej'].sum()
        rej_non_af = sub_df['non_af_rej'].sum()
        
        pct_rej_af = (rej_af / max(1, tot_af_raw)) * 100.0
        pct_rej_non_af = (rej_non_af / max(1, tot_non_af_raw)) * 100.0
        
        print(f"\nBasis Data: [{db.upper()}]")
        print(f"  Total Jendela AF Mentah    : {tot_af_raw:,}")
        print(f"  Jendela AF Ditolak         : {rej_af:,} ({pct_rej_af:.2f}%)")
        print(f"  Total Jendela Non-AF Mentah: {tot_non_af_raw:,}")
        print(f"  Jendela Non-AF Ditolak     : {rej_non_af:,} ({pct_rej_non_af:.2f}%)")
        print(f"  Rasio Penolakan (AF / Non-AF): {pct_rej_af / max(1e-5, pct_rej_non_af):.2f}x")

    tot_af_raw = df_res['af_ret'].sum() + df_res['af_rej'].sum()
    tot_non_af_raw = df_res['non_af_ret'].sum() + df_res['non_af_rej'].sum()
    rej_af = df_res['af_rej'].sum()
    rej_non_af = df_res['non_af_rej'].sum()
    pct_rej_af = (rej_af / max(1, tot_af_raw)) * 100.0
    pct_rej_non_af = (rej_non_af / max(1, tot_non_af_raw)) * 100.0

    print(f"\nAgregat Seluruh Basis Data:")
    print(f"  Total Jendela AF Mentah    : {tot_af_raw:,}")
    print(f"  Jendela AF Ditolak         : {rej_af:,} ({pct_rej_af:.2f}%)")
    print(f"  Total Jendela Non-AF Mentah: {tot_non_af_raw:,}")
    print(f"  Jendela Non-AF Ditolak     : {rej_non_af:,} ({pct_rej_non_af:.2f}%)")
    print(f"  Rasio Penolakan (AF / Non-AF): {pct_rej_af / max(1e-5, pct_rej_non_af):.2f}x")

    records_100 = ['12', '17', '18', '202', '203', '208', '34', '43', '48']
    print("\n=== DETAIL 9 REKAMAN DENGAN AF BURDEN 100% ===")
    for r in records_100:
        row = df_res[(df_res['db'] == 'ltafdb') & (df_res['rec'] == r)].iloc[0]
        print(f"Record {r}: AF Ret={row['af_ret']}, AF Rej={row['af_rej']} | Non-AF Ret={row['non_af_ret']}, Non-AF Rej={row['non_af_rej']} | First Ann Sample={row['first_ann_sample']} ({row['first_ann_sample']/128:.1f}s)")
