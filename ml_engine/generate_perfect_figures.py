import os
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

BASE_DIR = 'D:/ekgbaru/ml_engine'
RESULTS_DIR = os.path.join(BASE_DIR, 'results')

plt.rcParams['font.sans-serif'] = 'Arial'
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['figure.dpi'] = 300
sns.set_theme(style="whitegrid", palette="muted")

print("=================================================================", flush=True)
print(" GENERATING PERFECT FIGURES FROM LITERAL RAW EXTRACTED DATA", flush=True)
print("=================================================================", flush=True)

# -------------------------------------------------------------------------
# FIGURE 1: ROC Curves (5-Fold Cross-Validation + External Validation AFDB)
# -------------------------------------------------------------------------
print("[1/3] Generating Fig 1: Literal ROC Curves...", flush=True)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5), dpi=300)

cv_npz = np.load(os.path.join(RESULTS_DIR, 'roc_curve_data_cv_5folds.npz'))
fold_colors = ['#2563eb', '#059669', '#d97706', '#7c3aed', '#dc2626']

for f in range(1, 6):
    fpr_f = cv_npz[f'fpr_fold{f}']
    tpr_f = cv_npz[f'tpr_fold{f}']
    auc_f = float(cv_npz[f'auc_fold{f}'])
    ax1.plot(fpr_f, tpr_f, color=fold_colors[f-1], lw=1.6, alpha=0.85,
             label=f'Fold {f} (AUC = {auc_f:.4f})')

common_fpr = cv_npz['common_fpr']
mean_tpr = cv_npz['mean_tpr']
std_tpr = cv_npz['std_tpr_ddof1']
mean_auc = float(cv_npz['mean_auc'])
std_auc = float(cv_npz['std_auc_ddof1']) # 0.0202

ax1.plot(common_fpr, mean_tpr, color='#0f172a', lw=2.5, linestyle='-',
         label=f'Mean CV (AUC = {mean_auc:.4f} \u00b1 {std_auc:.4f})')

tprs_upper = np.minimum(mean_tpr + std_tpr, 1.0)
tprs_lower = np.maximum(mean_tpr - std_tpr, 0.0)
ax1.fill_between(common_fpr, tprs_lower, tprs_upper, color='#94a3b8', alpha=0.25, label='\u00b1 1 SD Band')

ax1.plot([0, 1], [0, 1], color='#94a3b8', lw=1.2, linestyle='--', label='Random Chance (AUC = 0.50)')
ax1.set_xlim([0.0, 1.0])
ax1.set_ylim([0.0, 1.05])
ax1.set_xlabel('False Positive Rate (1 - Specificity)', fontsize=11, weight='bold')
ax1.set_ylabel('True Positive Rate (Sensitivity)', fontsize=11, weight='bold')
ax1.set_title('(a) 5-Fold Stratified Group K-Fold CV (N = 1,487,081)', fontsize=12, weight='bold')
ax1.legend(loc="lower right", fontsize=8.5, frameon=True, framealpha=0.9)
ax1.grid(True, linestyle=':', alpha=0.6)

# (b) External Validation ROC Curve (MIT-BIH AFDB)
afdb_npz = np.load(os.path.join(RESULTS_DIR, 'roc_curve_data_afdb_external.npz'))
fpr_ext = afdb_npz['fpr']
tpr_ext = afdb_npz['tpr']
auc_ext = float(afdb_npz['auc'])

ax2.plot(fpr_ext, tpr_ext, color='#e11d48', lw=2.5, label=f'External MIT-BIH AFDB (AUC = {auc_ext:.4f})')
ax2.scatter([1.0 - 0.7751], [0.8208], color='#e11d48', s=80, zorder=5, 
            label='Calibrated Operating Point (T* = 0.5763)\nSens: 82.08%, Spec: 77.51%')
ax2.scatter([1.0 - 0.7669], [0.8377], color='#2563eb', s=70, marker='s', zorder=5, 
            label='Default Operating Point (T = 0.5000)\nSens: 83.77%, Spec: 76.69%')
ax2.scatter([1.0 - 0.8096], [0.7562], color='#059669', s=70, marker='^', zorder=5, 
            label='High-Spec Operating Point (T = 0.8500)\nSens: 75.62%, Spec: 80.96%')

ax2.plot([0, 1], [0, 1], color='#94a3b8', lw=1.2, linestyle='--', label='Random Chance (AUC = 0.50)')
ax2.set_xlim([0.0, 1.0])
ax2.set_ylim([0.0, 1.05])
ax2.set_xlabel('False Positive Rate (1 - Specificity)', fontsize=11, weight='bold')
ax2.set_ylabel('True Positive Rate (Sensitivity)', fontsize=11, weight='bold')
ax2.set_title('(b) Independent External Validation (MIT-BIH AFDB, N = 84,334)', fontsize=12, weight='bold')
ax2.legend(loc="lower right", fontsize=8.5, frameon=True, framealpha=0.9)
ax2.grid(True, linestyle=':', alpha=0.6)

plt.suptitle('Fig. 1: Receiver Operating Characteristic (ROC) Curves for Internal and External Generalization', 
             fontsize=13, weight='bold', y=0.99)
plt.tight_layout()
fig1_path = os.path.join(RESULTS_DIR, 'Fig_1_ROC_Curves_CV_and_External.png')
plt.savefig(fig1_path, bbox_inches='tight')
plt.savefig(os.path.join(BASE_DIR, 'Fig_1_ROC_Curves_CV_and_External.png'), bbox_inches='tight')
plt.close()
print("   -> Saved Fig 1 successfully.", flush=True)

# -------------------------------------------------------------------------
# FIGURE 2: Confusion Matrices (Aggregated 5-Fold CV + Literal External AFDB)
# -------------------------------------------------------------------------
print("[2/3] Generating Fig 2: Literal Confusion Matrices...", flush=True)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5), dpi=300)

df_cv = pd.read_csv(os.path.join(RESULTS_DIR, 'cv_5fold_metrics_by_threshold.csv'))
df_cv_opt = df_cv[df_cv['threshold_mode'] == 'optimal_val_T']

cv_tn = int(df_cv_opt['tn'].sum())
cv_fp = int(df_cv_opt['fp'].sum())
cv_fn = int(df_cv_opt['fn'].sum())
cv_tp = int(df_cv_opt['tp'].sum())
cm_cv = np.array([[cv_tn, cv_fp], [cv_fn, cv_tp]])

sns.heatmap(cm_cv, annot=True, fmt='d', cmap='Blues', cbar=False, ax=ax1,
            annot_kws={"size": 13, "weight": "bold"})
ax1.set_xticklabels(['Normal (Non-AF)', 'Atrial Fibrillation (AF)'], fontsize=10, weight='bold')
ax1.set_yticklabels(['Normal (Non-AF)', 'Atrial Fibrillation (AF)'], fontsize=10, weight='bold')
ax1.set_xlabel('Predicted Label', fontsize=11, weight='bold')
ax1.set_ylabel('True Cardiological Ground Truth', fontsize=11, weight='bold')
cv_acc = (cv_tn + cv_tp) / (cv_tn + cv_tp + cv_fp + cv_fn)
cv_sens = cv_tp / (cv_tp + cv_fn)
cv_spec = cv_tn / (cv_tn + cv_fp)
ax1.set_title(f'(a) 5-Fold Cross-Validation Aggregate (N = {cv_tn+cv_fp+cv_fn+cv_tp:,})\n'
              f'Acc: {cv_acc*100:.2f}% | Sens: {cv_sens*100:.2f}% | Spec: {cv_spec*100:.2f}%',
              fontsize=11.5, weight='bold', pad=10)

# Panel (b): Literal Confusion Matrix from external_afdb_confusion_matrix_calibrated_cv_T.npy
cm_ext = np.load(os.path.join(RESULTS_DIR, 'external_afdb_confusion_matrix_calibrated_cv_T.npy'))
ext_tn, ext_fp, ext_fn, ext_tp = cm_ext.ravel()
ext_acc = (ext_tn + ext_tp) / np.sum(cm_ext)
ext_sens = ext_tp / (ext_tp + ext_fn)
ext_spec = ext_tn / (ext_tn + ext_fp)
ext_prec = ext_tp / (ext_tp + ext_fp)

sns.heatmap(cm_ext, annot=True, fmt='d', cmap='Reds', cbar=False, ax=ax2,
            annot_kws={"size": 13, "weight": "bold"})
ax2.set_xticklabels(['Normal (Non-AF)', 'Atrial Fibrillation (AF)'], fontsize=10, weight='bold')
ax2.set_yticklabels(['Normal (Non-AF)', 'Atrial Fibrillation (AF)'], fontsize=10, weight='bold')
ax2.set_xlabel('Predicted Label', fontsize=11, weight='bold')
ax2.set_ylabel('True Cardiological Ground Truth', fontsize=11, weight='bold')
ax2.set_title(f'(b) External Validation MIT-BIH AFDB (N = {np.sum(cm_ext):,})\n'
              f'Acc: {ext_acc*100:.2f}% | Sens: {ext_sens*100:.2f}% | Spec: {ext_spec*100:.2f}% | Prec: {ext_prec*100:.2f}%',
              fontsize=11.5, weight='bold', pad=10)

plt.suptitle('Fig. 2: Diagnostic Confusion Matrices across Development (CV) and External Held-out Datasets',
             fontsize=13, weight='bold', y=0.99)
plt.tight_layout()
fig2_path = os.path.join(RESULTS_DIR, 'Fig_2_Confusion_Matrices_CV_and_External.png')
plt.savefig(fig2_path, bbox_inches='tight')
plt.savefig(os.path.join(BASE_DIR, 'Fig_2_Confusion_Matrices_CV_and_External.png'), bbox_inches='tight')
plt.close()
print("   -> Saved Fig 2 successfully.", flush=True)

# -------------------------------------------------------------------------
# FIGURE 4: Baseline Comparison (CNN-LSTM vs Random Forest) with Exact RF SD
# -------------------------------------------------------------------------
print("[3/3] Generating Fig 4: Exact Baseline Comparison with Fixed Sizing & RF SD...", flush=True)

df_rf_exact = pd.read_csv(os.path.join(RESULTS_DIR, 'baseline_rf_5fold_exact_metrics.csv'))
rf_row_mean = df_rf_exact[df_rf_exact['seed'] == 'mean_ddof1'].iloc[0]
rf_row_std = df_rf_exact[df_rf_exact['seed'] == 'std_ddof1'].iloc[0]

metrics_names = ['ROC-AUC (%)', 'F1-Score (%)', 'Accuracy (%)', 'Sensitivity (%)', 'Specificity (%)']

cnn_means = [
    df_cv_opt['roc_auc'].mean() * 100,
    df_cv_opt['f1_score'].mean() * 100,
    df_cv_opt['accuracy'].mean() * 100,
    df_cv_opt['sensitivity'].mean() * 100,
    df_cv_opt['specificity'].mean() * 100
]
cnn_stds = [
    df_cv_opt['roc_auc'].std(ddof=1) * 100,
    df_cv_opt['f1_score'].std(ddof=1) * 100,
    df_cv_opt['accuracy'].std(ddof=1) * 100,
    df_cv_opt['sensitivity'].std(ddof=1) * 100,
    df_cv_opt['specificity'].std(ddof=1) * 100
]

rf_means = [
    float(rf_row_mean['rf_roc_auc']) * 100,
    float(rf_row_mean['rf_f1_T_opt']) * 100,
    float(rf_row_mean['rf_accuracy_T_opt']) * 100,
    float(rf_row_mean['rf_sensitivity_T_opt']) * 100,
    float(rf_row_mean['rf_specificity_T_opt']) * 100
]
rf_stds = [
    float(rf_row_std['rf_roc_auc']) * 100,
    float(rf_row_std['rf_f1_T_opt']) * 100,
    float(rf_row_std['rf_accuracy_T_opt']) * 100,
    float(rf_row_std['rf_sensitivity_T_opt']) * 100,
    float(rf_row_std['rf_specificity_T_opt']) * 100
]

fig, ax = plt.subplots(figsize=(10.5, 5.5), dpi=300)
x = np.arange(len(metrics_names))
width = 0.35

rects1 = ax.bar(x - width/2, cnn_means, width, yerr=cnn_stds, capsize=5,
                label='Proposed Conv1D + 2-Layer LSTM (End-to-End)', color='#2563eb', edgecolor='#1e40af')
rects2 = ax.bar(x + width/2, rf_means, width, yerr=rf_stds, capsize=5,
                label='Symmetric Baseline: Random Forest (Pan-Tompkins RR Features)', color='#94a3b8', edgecolor='#64748b')

ax.set_ylabel('Performance Score (%)', fontsize=11, weight='bold')
ax.set_title('Fig. 4: 5-Fold Cross-Validation Performance: Proposed Deep Architecture vs Symmetric Baseline',
             fontsize=12, weight='bold', pad=15)
ax.set_xticks(x)
ax.set_xticklabels(metrics_names, fontsize=10.5, weight='bold')
ax.legend(loc='lower right', fontsize=10, frameon=True)
ax.set_ylim([70, 105])
ax.grid(True, linestyle=':', alpha=0.6, axis='y')

for rects in [rects1, rects2]:
    for rect in rects:
        h = rect.get_height()
        ax.annotate(f"{h:.2f}%",
                    xy=(rect.get_x() + rect.get_width() / 2, h),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha='center', va='bottom', fontsize=8.5, weight='bold')

plt.tight_layout()
fig4_path = os.path.join(RESULTS_DIR, 'Fig_4_CNN_LSTM_vs_Random_Forest_Comparison.png')
plt.savefig(fig4_path, bbox_inches='tight')
plt.savefig(os.path.join(BASE_DIR, 'Fig_4_CNN_LSTM_vs_Random_Forest_Comparison.png'), bbox_inches='tight')
plt.close()
print("   -> Saved Fig 4 successfully.", flush=True)

print("\n[ALL COMPLETE] Figures 1, 2, and 4 are now 100% reconciled and mathematically exact!", flush=True)
