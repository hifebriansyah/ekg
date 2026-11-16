import os
import json
import numpy as np
import tensorflow as tf
from sklearn.metrics import roc_curve, roc_auc_score, confusion_matrix, accuracy_score, recall_score, precision_score, f1_score

print("=================================================================", flush=True)
print(" EXTRACTING LITERAL 5-FOLD CV ROC CURVES & CONFUSION MATRICES", flush=True)
print("=================================================================", flush=True)

BASE_DIR = 'd:/ekgbaru/ml_engine'
PROCESSED_DIR = os.path.join(BASE_DIR, 'processed')
RESULTS_DIR = os.path.join(BASE_DIR, 'results')

print("[1/3] Loading dataset arrays via memory map...", flush=True)
X = np.load(os.path.join(PROCESSED_DIR, 'X.npy'), mmap_mode='r')
y = np.load(os.path.join(PROCESSED_DIR, 'y.npy'))
subjects = np.load(os.path.join(PROCESSED_DIR, 'subjects.npy'), allow_pickle=True)

with open(os.path.join(RESULTS_DIR, 'fold_splits_audit.json'), 'r') as f:
    splits_audit = json.load(f)

with open(os.path.join(RESULTS_DIR, 'final_model_metadata.json'), 'r') as f:
    meta = json.load(f)
cv_thresholds = meta['cv_optimal_thresholds']

cv_roc_data = {}
all_aucs = []
common_fpr = np.linspace(0, 1, 1000)
interpolated_tprs = []

for fold in range(1, 6):
    fold_key = f'seed_42_fold_{fold}'
    test_subs = splits_audit[fold_key]['test_subjects']
    test_indices = np.where(np.isin(subjects, test_subs))[0]
    
    print(f"\n[Fold {fold}/5] Evaluating {len(test_indices):,} test windows...", flush=True)
    model_path = os.path.join(RESULTS_DIR, f'best_model_seed_42_fold_{fold}.h5')
    model = tf.keras.models.load_model(model_path)
    
    # Predict in large batches
    pred_probs = model.predict(X[test_indices], batch_size=2048, verbose=0).ravel()
    
    y_test_fold = y[test_indices]
    fold_auc = float(roc_auc_score(y_test_fold, pred_probs))
    all_aucs.append(fold_auc)
    
    fpr_f, tpr_f, th_f = roc_curve(y_test_fold, pred_probs)
    print(f"  -> Exact Fold {fold} ROC-AUC: {fold_auc:.6f}", flush=True)
    
    # Save individual fold curve
    cv_roc_data[f'fpr_fold{fold}'] = fpr_f
    cv_roc_data[f'tpr_fold{fold}'] = tpr_f
    cv_roc_data[f'thresholds_fold{fold}'] = th_f
    cv_roc_data[f'auc_fold{fold}'] = fold_auc
    
    # Interpolate for mean curve
    interp_tpr = np.interp(common_fpr, fpr_f, tpr_f)
    interp_tpr[0] = 0.0
    interpolated_tprs.append(interp_tpr)

mean_tpr = np.mean(interpolated_tprs, axis=0)
mean_tpr[-1] = 1.0
std_tpr_ddof1 = np.std(interpolated_tprs, axis=0, ddof=1)

mean_auc = float(np.mean(all_aucs))
std_auc_ddof1 = float(np.std(all_aucs, ddof=1)) # Sample std: 0.0202
std_auc_ddof0 = float(np.std(all_aucs, ddof=0)) # Population std: 0.0181

print(f"\n[SUMMARY] Mean ROC-AUC = {mean_auc:.4f} \u00b1 {std_auc_ddof1:.4f} (Sample std, ddof=1)", flush=True)
print(f"          Mean ROC-AUC = {mean_auc:.4f} \u00b1 {std_auc_ddof0:.4f} (Population std, ddof=0)", flush=True)

cv_roc_data['common_fpr'] = common_fpr
cv_roc_data['mean_tpr'] = mean_tpr
cv_roc_data['std_tpr_ddof1'] = std_tpr_ddof1
cv_roc_data['mean_auc'] = mean_auc
cv_roc_data['std_auc_ddof1'] = std_auc_ddof1
cv_roc_data['std_auc_ddof0'] = std_auc_ddof0
cv_roc_data['all_aucs'] = np.array(all_aucs)

npz_path = os.path.join(RESULTS_DIR, 'roc_curve_data_cv_5folds.npz')
np.savez_compressed(npz_path, **cv_roc_data)
print(f"[SUCCESS] Saved exact 5-fold ROC curves to: {npz_path}", flush=True)
