import os
import numpy as np
import wfdb
from scipy.signal import butter, filtfilt, find_peaks

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LTAFDB_DIR = os.path.join(BASE_DIR, 'raw_data', 'ltafdb')

def pan_tompkins_style_continuous(sig, fs=128):
    nyq = 0.5 * fs
    b, a = butter(2, [5.0 / nyq, 15.0 / nyq], btype='band')
    sig_bp = filtfilt(b, a, sig)
    
    diff_sig = np.diff(sig_bp)
    sq_sig = diff_sig ** 2
    
    win_size = max(1, int(0.15 * fs))
    kernel = np.ones(win_size) / win_size
    mwi = np.convolve(sq_sig, kernel, mode='same')
    
    threshold = np.mean(mwi) + 0.5 * np.std(mwi)
    min_dist = max(1, int(0.3 * fs))
    peaks, _ = find_peaks(mwi, distance=min_dist, height=threshold)
    return peaks

def evaluate_qrs_detector(rec_name, tolerance_ms=150):
    rec_path = os.path.join(LTAFDB_DIR, rec_name)
    record = wfdb.rdrecord(rec_path)
    ann = wfdb.rdann(rec_path, 'atr')
    
    fs = record.fs # 128 Hz
    sig = record.p_signal[:, 0]
    if np.any(np.isnan(sig)):
        sig = np.nan_to_num(sig)
        
    detected_peaks = pan_tompkins_style_continuous(sig, fs=fs)
    ref_peaks = ann.sample
    
    tol_samples = int(tolerance_ms * fs / 1000.0) # ~19 sampel
    
    # Matching within tolerance
    tp = 0
    ref_matched = np.zeros(len(ref_peaks), dtype=bool)
    
    # Binary search or searchsorted for efficiency
    for det in detected_peaks:
        idx = np.searchsorted(ref_peaks, det)
        matched = False
        for neighbor in [idx - 1, idx, idx + 1]:
            if 0 <= neighbor < len(ref_peaks):
                if not ref_matched[neighbor] and abs(ref_peaks[neighbor] - det) <= tol_samples:
                    ref_matched[neighbor] = True
                    matched = True
                    break
        if matched:
            tp += 1
            
    fp = len(detected_peaks) - tp
    fn = len(ref_peaks) - int(np.sum(ref_matched))
    
    sensitivity = (tp / max(1, tp + fn)) * 100
    ppv = (tp / max(1, tp + fp)) * 100
    
    return len(ref_peaks), len(detected_peaks), tp, fp, fn, sensitivity, ppv

def main():
    print("=======================================================================")
    print(" Evaluasi Benchmark Detektor QRS Pan-Tompkins vs Anotasi Manual (LTAFDB)")
    print(" Standar ANSI/AAMI EC57 Toleransi +/- 150 ms")
    print("=======================================================================")
    
    # Evaluasi pada 10 rekaman representatif (berbagai tingkat beban AF & normal)
    sample_recs = ['00', '01', '03', '05', '06', '10', '11', '12', '18', '20']
    
    total_ref = 0
    total_det = 0
    total_tp = 0
    total_fp = 0
    total_fn = 0
    
    for rec in sample_recs:
        n_ref, n_det, tp, fp, fn, se, ppv = evaluate_qrs_detector(rec)
        total_ref += n_ref
        total_det += n_det
        total_tp += tp
        total_fp += fp
        total_fn += fn
        print(f" Rekaman {rec}: Ref={n_ref:,} | Det={n_det:,} | TP={tp:,} | Sensitivitas={se:.2f}% | PPV={ppv:.2f}%")
        
    overall_se = (total_tp / (total_tp + total_fn)) * 100
    overall_ppv = (total_tp / (total_tp + total_fp)) * 100
    print("-----------------------------------------------------------------------")
    print(f" AGREGAT BENCHMARK DETEKTOR QRS (N={len(sample_recs)} Holter 24-jam):")
    print(f"   - Total Detak Jantung Referensi : {total_ref:,} beats")
    print(f"   - True Positives (TP)           : {total_tp:,} beats")
    print(f"   - Sensitivitas (Sensitivity)    : {overall_se:.2f}%")
    print(f"   - Nilai Prediktif Positif (+P)  : {overall_ppv:.2f}%")
    print("=======================================================================")

if __name__ == '__main__':
    main()
