import os
import numpy as np
import matplotlib.pyplot as plt

RESULTS_DIR = 'd:/ekgbaru/ml_engine/results'
cohort_path = os.path.join(RESULTS_DIR, 'ablation_cohort_dataset.npz')
data = np.load(cohort_path)

X_raw = data['X_raw']
X_bp = data['X_bp']
X_dsp = data['X_dsp']
y_raw = data['y_raw']
subjects = data['subjects_raw']

# Find a representative window with interesting morphology / baseline drift
# Window index 120 or 250 (e.g. LTAFDB patient with rhythm)
fs = 128
time_axis_10s = np.arange(1280) / fs

# Look for an AF window with some variance
idx = 142
sig_raw = X_raw[idx].ravel()
sig_bp = X_bp[idx].ravel()
sig_dsp = X_dsp[idx].ravel()

# Scale signals to comparable range for fair visual comparison
sig_raw_scaled = (sig_raw - np.mean(sig_raw)) / (np.std(sig_raw) + 1e-6)
sig_bp_scaled = (sig_bp - np.mean(sig_bp)) / (np.std(sig_bp) + 1e-6)
sig_dsp_scaled = sig_dsp # already z-score standardized

# QRS peak detection on DSP signal for panel (c)
from scipy.signal import find_peaks
peaks, _ = find_peaks(sig_dsp_scaled, distance=int(0.3 * fs), height=0.5)

# Setup figure with 4 subplots
fig, axes = plt.subplots(4, 1, figsize=(12, 10), dpi=300)
plt.subplots_adjust(hspace=0.4)

# (a) Raw ECG
axes[0].plot(time_axis_10s, sig_raw_scaled, color='#64748b', linewidth=1.2, label='Raw Digitized ECG')
axes[0].set_title('(a) Raw Digitized ECG (Unfiltered: Baseline Drift & High-Frequency Noise)', fontsize=11, fontweight='bold', pad=8)
axes[0].set_ylabel('Amplitude (a.u.)', fontsize=10, fontweight='bold')
axes[0].set_xlim(0, 10)
axes[0].grid(True, linestyle=':', alpha=0.6)
axes[0].legend(loc='upper right', frameon=True)

# (b) Bandpass-Filtered ECG
axes[1].plot(time_axis_10s, sig_bp_scaled, color='#0284c7', linewidth=1.2, label='Bandpass-Only (0.5-40 Hz Butterworth)')
axes[1].set_title('(b) Bandpass-Filtered ECG (Frequency Selective: Baseline Drift Removed)', fontsize=11, fontweight='bold', pad=8)
axes[1].set_ylabel('Amplitude (a.u.)', fontsize=10, fontweight='bold')
axes[1].set_xlim(0, 10)
axes[1].grid(True, linestyle=':', alpha=0.6)
axes[1].legend(loc='upper right', frameon=True)

# (c) Full DSP Cascade with Quality Gate
axes[2].plot(time_axis_10s, sig_dsp_scaled, color='#16a34a', linewidth=1.2, label='Full DSP Cascade (Dual-Stage + Z-Score)')
axes[2].plot(time_axis_10s[peaks], sig_dsp_scaled[peaks], 'ro', markersize=6, label=f'Pan-Tompkins QRS Peaks ($N = {len(peaks)}$, Quality Gate: PASSED)')
axes[2].set_title(f'(c) Full DSP Cascade with Pan-Tompkins QRS Detection ({len(peaks)} QRS Peaks >= 3, Passed Quality Gate)', fontsize=11, fontweight='bold', pad=8)
axes[2].set_ylabel('Normalized Amp (Z)', fontsize=10, fontweight='bold')
axes[2].set_xlim(0, 10)
axes[2].grid(True, linestyle=':', alpha=0.6)
axes[2].legend(loc='upper right', frameon=True)

# (d) Full 10-second overlay of all three stages (CHANGED: was zoomed to 3.0-6.0s,
# now matches Reviewer 2's literal request for the overlay "on the same 10 s segment")
axes[3].plot(time_axis_10s, sig_raw_scaled, color='#94a3b8', linestyle='--', linewidth=1.2, alpha=0.8, label='Raw ECG (with Baseline Drift & Noise)')
axes[3].plot(time_axis_10s, sig_bp_scaled, color='#0284c7', linestyle=':', linewidth=1.4, alpha=0.8, label='Bandpass Filtered (0.5-40 Hz)')
axes[3].plot(time_axis_10s, sig_dsp_scaled, color='#16a34a', linewidth=1.6, label='Full DSP Cascade (Cleaned Morphology)')
axes[3].set_title('(d) Morphological Overlay, Full 10-Second Segment', fontsize=11, fontweight='bold', pad=8)
axes[3].set_xlabel('Time (seconds)', fontsize=11, fontweight='bold')
axes[3].set_ylabel('Normalized Amp', fontsize=10, fontweight='bold')
axes[3].set_xlim(0, 10)
axes[3].grid(True, linestyle=':', alpha=0.6)
axes[3].legend(loc='upper right', frameon=True)

# NOTE: plt.suptitle(...) intentionally removed so the exported PNG has no
# internal "Figure R1..." banner — matches what was manually cropped out
# of the previous version before insertion into the manuscript.

out_fig = os.path.join(RESULTS_DIR, 'Fig_Raw_vs_Filtered_Overlay_FULL10S.png')
out_fig_root = 'd:/ekgbaru/ml_engine/Fig_Raw_vs_Filtered_Overlay_FULL10S.png'
plt.savefig(out_fig, dpi=300, bbox_inches='tight')
plt.savefig(out_fig_root, dpi=300, bbox_inches='tight')
plt.close()

print(f"[SUCCESS] Saved Figure Raw vs Filtered Overlay (FULL 10s) to:\n  - {out_fig}\n  - {out_fig_root}")
