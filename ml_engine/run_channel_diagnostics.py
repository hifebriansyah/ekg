import os
import numpy as np
import pandas as pd
import wfdb
import matplotlib.pyplot as plt
from scipy.signal import butter, filtfilt, find_peaks

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LTAFDB_DIR = os.path.join(BASE_DIR, 'raw_data', 'ltafdb')
SHDB_DIR = os.path.join(BASE_DIR, 'raw_data', 'shdb-af')
PLOTS_DIR = os.path.join(BASE_DIR, 'diagnostic_plots')
os.makedirs(PLOTS_DIR, exist_ok=True)

def pan_tompkins_style_continuous(sig, fs=128):
    if len(sig) == 0:
        return np.array([], dtype=int)
    nyq = 0.5 * fs
    b, a = butter(2, [5.0 / nyq, 15.0 / nyq], btype='band')
    sig_clean = np.nan_to_num(sig)
    sig_bp = filtfilt(b, a, sig_clean)
    
    diff_sig = np.diff(sig_bp)
    sq_sig = diff_sig ** 2
    
    win_size = max(1, int(0.15 * fs))
    kernel = np.ones(win_size) / win_size
    mwi = np.convolve(sq_sig, kernel, mode='same')
    
    threshold = np.mean(mwi) + 0.5 * np.std(mwi)
    min_dist = max(1, int(0.3 * fs))
    peaks, _ = find_peaks(mwi, distance=min_dist, height=threshold)
    return peaks

def evaluate_detection(detected_peaks, ref_peaks, fs, tolerance_ms=150):
    tol_samples = int(tolerance_ms * fs / 1000.0)
    tp = 0
    ref_matched = np.zeros(len(ref_peaks), dtype=bool)
    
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
    se = (tp / max(1, tp + fn)) * 100
    ppv = (tp / max(1, tp + fp)) * 100
    return tp, fp, fn, se, ppv

def count_window_fallback(peaks, sig_len, fs, window_sec=10):
    win_samples = int(window_sec * fs)
    n_windows = sig_len // win_samples
    if n_windows == 0:
        return 0, 0, 0.0
    bins = np.arange(n_windows + 1) * win_samples
    counts, _ = np.histogram(peaks, bins=bins)
    fallback_count = int(np.sum(counts < 3))
    return fallback_count, n_windows, (fallback_count / n_windows) * 100.0

def main():
    print("=======================================================================", flush=True)
    print(" DIAGNOSTIK MENYELURUH KANAL 0 VS KANAL 1 (LTAFDB & SHDB-AF)", flush=True)
    print("=======================================================================", flush=True)
    
    # -------------------------------------------------------------------------
    # 1. Analisis 5 Rekaman Bermasalah LTAFDB: Ref vs Ch0 vs Ch1
    # -------------------------------------------------------------------------
    problem_ltafdb = ['74', '56', '45', '24', '117']
    print("\n--- 1. ANALISIS 5 REKAMAN LTAFDB BERMASALAH ---", flush=True)
    print(f"{'Record':<8} | {'Ref Beats':<10} | {'Ch0 Det':<10} | {'Ch0 Se%':<8} | {'Ch0 FB%':<8} | {'Ch1 Det':<10} | {'Ch1 Se%':<8} | {'Ch1 FB%':<8}")
    print("-" * 88)
    
    for r in problem_ltafdb:
        rec_path = os.path.join(LTAFDB_DIR, r)
        record = wfdb.rdrecord(rec_path)
        ann = wfdb.rdann(rec_path, 'atr')
        ref_peaks = ann.sample
        fs = record.fs
        
        sig0 = record.p_signal[:, 0]
        sig1 = record.p_signal[:, 1]
        
        peaks0 = pan_tompkins_style_continuous(sig0, fs=fs)
        peaks1 = pan_tompkins_style_continuous(sig1, fs=fs)
        
        _, _, _, se0, _ = evaluate_detection(peaks0, ref_peaks, fs)
        _, _, _, se1, _ = evaluate_detection(peaks1, ref_peaks, fs)
        
        fb0, n_win0, pct0 = count_window_fallback(peaks0, len(sig0), fs)
        fb1, n_win1, pct1 = count_window_fallback(peaks1, len(sig1), fs)
        
        print(f"{r:<8} | {len(ref_peaks):<10,d} | {len(peaks0):<10,d} | {se0:<8.2f} | {pct0:<8.2f} | {len(peaks1):<10,d} | {se1:<8.2f} | {pct1:<8.2f}")
        
    # -------------------------------------------------------------------------
    # 2. Analisis Rekaman Bermasalah SHDB-AF: Ch0 vs Ch1
    # -------------------------------------------------------------------------
    problem_shdb = ['131', '113', '134', '021', '037']
    print("\n--- 2. ANALISIS 5 REKAMAN SHDB-AF BERMASALAH ---", flush=True)
    print(f"{'Record':<8} | {'Ch0 Det':<10} | {'Ch0 FB%':<8} | {'Ch1 Det':<10} | {'Ch1 FB%':<8} | {'Ch0 Std(mV)':<12} | {'Ch1 Std(mV)':<12}")
    print("-" * 80)
    
    for r in problem_shdb:
        rec_path = os.path.join(SHDB_DIR, r)
        record = wfdb.rdrecord(rec_path)
        fs = record.fs
        
        sig0 = record.p_signal[:, 0]
        sig1 = record.p_signal[:, 1]
        
        peaks0 = pan_tompkins_style_continuous(sig0, fs=fs)
        peaks1 = pan_tompkins_style_continuous(sig1, fs=fs)
        
        fb0, n_win0, pct0 = count_window_fallback(peaks0, len(sig0), fs)
        fb1, n_win1, pct1 = count_window_fallback(peaks1, len(sig1), fs)
        
        std0 = np.std(np.nan_to_num(sig0))
        std1 = np.std(np.nan_to_num(sig1))
        
        print(f"{r:<8} | {len(peaks0):<10,d} | {pct0:<8.2f} | {len(peaks1):<10,d} | {pct1:<8.2f} | {std0:<12.4f} | {std1:<12.4f}")

    # -------------------------------------------------------------------------
    # 3. Plot Segmen 10-Detik Berdampingan (Ch 0 vs Ch 1)
    # -------------------------------------------------------------------------
    print("\n--- 3. MEMBUAT PLOT PERBANDINGAN SEGMEN KANAL 0 VS KANAL 1 ---", flush=True)
    for r in ['74', '56', '45', '24', '117']:
        rec_path = os.path.join(LTAFDB_DIR, r)
        record = wfdb.rdrecord(rec_path)
        fs = record.fs
        ann = wfdb.rdann(rec_path, 'atr')
        
        # Cari segmen 10 detik yang ada beat di anotasi tapi detektor ch0 gagal
        # Kita ambil segmen di tengah rekaman (misal detik 1000 - 1010)
        start_sec = 3600 # 1 jam ke dalam rekaman
        start_samp = int(start_sec * fs)
        end_samp = start_samp + int(10 * fs)
        
        t = np.linspace(0, 10, int(10 * fs), endpoint=False)
        s0 = record.p_signal[start_samp:end_samp, 0]
        s1 = record.p_signal[start_samp:end_samp, 1]
        
        # Cari detak referensi dalam jendela ini
        ref_in_win = ann.sample[(ann.sample >= start_samp) & (ann.sample < end_samp)] - start_samp
        
        # Puncak deteksi
        p0_win = pan_tompkins_style_continuous(s0, fs=fs)
        p1_win = pan_tompkins_style_continuous(s1, fs=fs)
        
        fig, axes = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
        axes[0].plot(t, s0, color='#1f77b4', lw=1.2, label=f'Kanal 0 ({record.sig_name[0]})')
        if len(p0_win) > 0:
            axes[0].scatter(t[p0_win], s0[p0_win], color='red', marker='o', s=40, label=f'Deteksi Ch0 ({len(p0_win)} beats)')
        if len(ref_in_win) > 0:
            axes[0].scatter(t[ref_in_win], [np.min(s0)]*len(ref_in_win), color='green', marker='^', s=40, label=f'Ref Atr ({len(ref_in_win)} beats)')
        axes[0].set_title(f'LTAFDB Rekaman {r} (Detik {start_sec}-{start_sec+10}) - KANAL 0')
        axes[0].set_ylabel('Amplitudo (mV)')
        axes[0].grid(True, alpha=0.3)
        axes[0].legend(loc='upper right')
        
        axes[1].plot(t, s1, color='#2ca02c', lw=1.2, label=f'Kanal 1 ({record.sig_name[1]})')
        if len(p1_win) > 0:
            axes[1].scatter(t[p1_win], s1[p1_win], color='red', marker='o', s=40, label=f'Deteksi Ch1 ({len(p1_win)} beats)')
        if len(ref_in_win) > 0:
            axes[1].scatter(t[ref_in_win], [np.min(s1)]*len(ref_in_win), color='green', marker='^', s=40, label=f'Ref Atr ({len(ref_in_win)} beats)')
        axes[1].set_title(f'LTAFDB Rekaman {r} (Detik {start_sec}-{start_sec+10}) - KANAL 1')
        axes[1].set_xlabel('Waktu (detik)')
        axes[1].set_ylabel('Amplitudo (mV)')
        axes[1].grid(True, alpha=0.3)
        axes[1].legend(loc='upper right')
        
        plot_file = os.path.join(PLOTS_DIR, f'ltafdb_{r}_channel_comparison.png')
        plt.tight_layout()
        plt.savefig(plot_file, dpi=120)
        plt.close()
        print(f" Plot tersimpan: {plot_file}", flush=True)

    # Plot untuk SHDB-AF bermasalah (131 & 113)
    for r in ['131', '113']:
        rec_path = os.path.join(SHDB_DIR, r)
        record = wfdb.rdrecord(rec_path)
        fs = record.fs
        
        start_sec = 3600
        start_samp = int(start_sec * fs)
        end_samp = start_samp + int(10 * fs)
        t = np.linspace(0, 10, int(10 * fs), endpoint=False)
        s0 = record.p_signal[start_samp:end_samp, 0]
        s1 = record.p_signal[start_samp:end_samp, 1]
        
        p0_win = pan_tompkins_style_continuous(s0, fs=fs)
        p1_win = pan_tompkins_style_continuous(s1, fs=fs)
        
        fig, axes = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
        axes[0].plot(t, s0, color='#1f77b4', lw=1.2, label=f'Kanal 0 ({record.sig_name[0]})')
        if len(p0_win) > 0:
            axes[0].scatter(t[p0_win], s0[p0_win], color='red', marker='o', s=40, label=f'Deteksi Ch0 ({len(p0_win)} beats)')
        axes[0].set_title(f'SHDB-AF Rekaman {r} (Detik {start_sec}-{start_sec+10}) - KANAL 0')
        axes[0].set_ylabel('Amplitudo (mV)')
        axes[0].grid(True, alpha=0.3)
        axes[0].legend(loc='upper right')
        
        axes[1].plot(t, s1, color='#2ca02c', lw=1.2, label=f'Kanal 1 ({record.sig_name[1]})')
        if len(p1_win) > 0:
            axes[1].scatter(t[p1_win], s1[p1_win], color='red', marker='o', s=40, label=f'Deteksi Ch1 ({len(p1_win)} beats)')
        axes[1].set_title(f'SHDB-AF Rekaman {r} (Detik {start_sec}-{start_sec+10}) - KANAL 1')
        axes[1].set_xlabel('Waktu (detik)')
        axes[1].set_ylabel('Amplitudo (mV)')
        axes[1].grid(True, alpha=0.3)
        axes[1].legend(loc='upper right')
        
        plot_file = os.path.join(PLOTS_DIR, f'shdb_{r}_channel_comparison.png')
        plt.tight_layout()
        plt.savefig(plot_file, dpi=120)
        plt.close()
        print(f" Plot tersimpan: {plot_file}", flush=True)

    # -------------------------------------------------------------------------
    # 4. Evaluasi Seluruh 84 Rekaman LTAFDB: Kanal 0 vs Kanal 1
    # -------------------------------------------------------------------------
    print("\n--- 4. EVALUASI SELURUH 84 REKAMAN LTAFDB (KANAL 0 VS KANAL 1) ---", flush=True)
    all_ltafdb_records = sorted([f[:-4] for f in os.listdir(LTAFDB_DIR) if f.endswith('.hea')])
    
    results_84 = []
    for idx, r in enumerate(all_ltafdb_records, 1):
        rec_path = os.path.join(LTAFDB_DIR, r)
        record = wfdb.rdrecord(rec_path)
        ann = wfdb.rdann(rec_path, 'atr')
        ref_peaks = ann.sample
        fs = record.fs
        
        sig0 = record.p_signal[:, 0]
        sig1 = record.p_signal[:, 1]
        
        p0 = pan_tompkins_style_continuous(sig0, fs=fs)
        p1 = pan_tompkins_style_continuous(sig1, fs=fs)
        
        tp0, fp0, fn0, se0, ppv0 = evaluate_detection(p0, ref_peaks, fs)
        tp1, fp1, fn1, se1, ppv1 = evaluate_detection(p1, ref_peaks, fs)
        
        fb0, n_win0, pct0 = count_window_fallback(p0, len(sig0), fs)
        fb1, n_win1, pct1 = count_window_fallback(p1, len(sig1), fs)
        
        # Kriteria Pemilihan Kanal Otomatis (Label-Blind):
        # Pilih kanal dengan persentase fallback terendah (kualitas sinyal terbaik)
        if pct0 <= pct1:
            best_ch = 0
            best_se = se0
            best_ppv = ppv0
            best_fb = pct0
        else:
            best_ch = 1
            best_se = se1
            best_ppv = ppv1
            best_fb = pct1
            
        results_84.append({
            'record': r,
            'ref_beats': len(ref_peaks),
            'ch0_det': len(p0),
            'ch0_se': se0,
            'ch0_ppv': ppv0,
            'ch0_fallback_pct': pct0,
            'ch1_det': len(p1),
            'ch1_se': se1,
            'ch1_ppv': ppv1,
            'ch1_fallback_pct': pct1,
            'best_channel_by_quality': best_ch,
            'best_se': best_se,
            'best_ppv': best_ppv,
            'best_fallback_pct': best_fb
        })
        
        if idx % 10 == 0 or idx == len(all_ltafdb_records):
            print(f"  Progres evaluasi: {idx}/{len(all_ltafdb_records)} rekaman...", flush=True)
            
    df_84 = pd.DataFrame(results_84)
    csv_out = os.path.join(BASE_DIR, 'ltafdb_84_channel_comparison.csv')
    df_84.to_csv(csv_out, index=False)
    print(f"\n[HASIL TERSIMPAN] Rangkuman 84 rekaman LTAFDB ke {csv_out}", flush=True)
    
    print("\n=======================================================================", flush=True)
    print(" RANGKUMAN AGREGAT 84 REKAMAN LTAFDB", flush=True)
    print("=======================================================================", flush=True)
    print(f"HANYA KANAL 0 (Pendekatan Awal):")
    print(f"  - Sensitivitas Rata-rata : {df_84['ch0_se'].mean():.2f}% (Median: {df_84['ch0_se'].median():.2f}%)")
    print(f"  - PPV Rata-rata          : {df_84['ch0_ppv'].mean():.2f}% (Median: {df_84['ch0_ppv'].median():.2f}%)")
    print(f"  - Fallback Rate Rata-rata: {df_84['ch0_fallback_pct'].mean():.2f}% (Median: {df_84['ch0_fallback_pct'].median():.2f}%)")
    print(f"  - Rekaman dengan Se < 80%: {len(df_84[df_84['ch0_se'] < 80])} dari 84 rekaman")
    print(f"  - Rekaman dengan FB >=20%: {len(df_84[df_84['ch0_fallback_pct'] >= 20])} dari 84 rekaman")
    
    print(f"\nHANYA KANAL 1:")
    print(f"  - Sensitivitas Rata-rata : {df_84['ch1_se'].mean():.2f}% (Median: {df_84['ch1_se'].median():.2f}%)")
    print(f"  - PPV Rata-rata          : {df_84['ch1_ppv'].mean():.2f}% (Median: {df_84['ch1_ppv'].median():.2f}%)")
    print(f"  - Fallback Rate Rata-rata: {df_84['ch1_fallback_pct'].mean():.2f}% (Median: {df_84['ch1_fallback_pct'].median():.2f}%)")
    print(f"  - Rekaman dengan Se < 80%: {len(df_84[df_84['ch1_se'] < 80])} dari 84 rekaman")
    
    print(f"\nPILIHAN KANAL OPTIMAL (Label-Blind Signal Quality Criterion):")
    print(f"  - Sensitivitas Rata-rata : {df_84['best_se'].mean():.2f}% (Median: {df_84['best_se'].median():.2f}%)")
    print(f"  - PPV Rata-rata          : {df_84['best_ppv'].mean():.2f}% (Median: {df_84['best_ppv'].median():.2f}%)")
    print(f"  - Fallback Rate Rata-rata: {df_84['best_fallback_pct'].mean():.2f}% (Median: {df_84['best_fallback_pct'].median():.2f}%)")
    print(f"  - Rekaman dengan Se < 80%: {len(df_84[df_84['best_se'] < 80])} dari 84 rekaman")
    print(f"  - Rekaman dengan FB >=20%: {len(df_84[df_84['best_fallback_pct'] >= 20])} dari 84 rekaman")
    print(f"  - Frekuensi Pemilihan    : Kanal 0 dipilih {sum(df_84['best_channel_by_quality']==0)} kali, Kanal 1 dipilih {sum(df_84['best_channel_by_quality']==1)} kali")
    print("=======================================================================", flush=True)

if __name__ == '__main__':
    main()
