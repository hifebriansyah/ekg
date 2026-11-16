import os
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, classification_report, roc_curve, auc, roc_auc_score, precision_score, recall_score, f1_score, accuracy_score
import tensorflow as tf

BASE_DIR = 'D:/ekgbaru/ml_engine'
PROCESSED_DIR = os.path.join(BASE_DIR, 'processed')
MODEL_PATH = os.path.join(BASE_DIR, 'cnn_lstm_model.h5')
RESULTS_DIR = os.path.join(BASE_DIR, 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)

def evaluate_and_generate():
    print("=================================================================", flush=True)
    print(" MENGEVALUASI MODEL CNN-LSTM PADA TEST SET TERISOLASI 100%", flush=True)
    print("=================================================================", flush=True)
    
    x_file = os.path.join(PROCESSED_DIR, 'X.npy')
    y_file = os.path.join(PROCESSED_DIR, 'y.npy')
    sub_file = os.path.join(PROCESSED_DIR, 'subjects.npy')
    
    X = np.load(x_file)
    y = np.load(y_file)
    subjects = np.load(sub_file, allow_pickle=True)
    
    unique_subs = np.unique(subjects)
    sub_has_afib = [1 if np.sum(y[subjects == s] == 1) > 0 else 0 for s in unique_subs]
    
    np.random.seed(42)
    afib_subs = unique_subs[np.array(sub_has_afib) == 1]
    norm_subs = unique_subs[np.array(sub_has_afib) == 0]
    
    np.random.shuffle(afib_subs)
    np.random.shuffle(norm_subs)
    
    n_test_afib = max(1, int(len(afib_subs) * 0.2))
    n_test_norm = max(1, int(len(norm_subs) * 0.2))
    
    test_subs = np.concatenate([afib_subs[:n_test_afib], norm_subs[:n_test_norm]])
    train_subs = np.concatenate([afib_subs[n_test_afib:], norm_subs[n_test_norm:]])
    
    test_mask = np.isin(subjects, test_subs)
    X_test, y_test = X[test_mask], y[test_mask]
    
    print(f"Subjek Uji Terisolasi (Test Set): {test_subs}", flush=True)
    print(f"Total Segmen Uji: {len(y_test)} (Normal: {np.sum(y_test == 0)}, AFib: {np.sum(y_test == 1)})", flush=True)
    
    print("\n[INFO] Memuat Model AI cnn_lstm_model.h5...", flush=True)
    model = tf.keras.models.load_model(MODEL_PATH)
    
    print("[INFO] Melakukan Prediksi Probabilitas...", flush=True)
    y_pred_prob = model.predict(X_test, batch_size=512).ravel()
    y_pred = (y_pred_prob >= 0.5).astype(int)
    
    cm = confusion_matrix(y_test, y_pred)
    tn, fp, fn, tp = cm.ravel()
    
    acc = accuracy_score(y_test, y_pred)
    sens = recall_score(y_test, y_pred, zero_division=0)
    spec = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    prec = precision_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    roc_auc = roc_auc_score(y_test, y_pred_prob)
    
    print("\n" + "=" * 65, flush=True)
    print(" HASIL EVALUASI METRIK VALIDASI KLINIS BEBAS LEAKAGE", flush=True)
    print("=" * 65, flush=True)
    print(f" True Negative  (TN) : {tn:,}", flush=True)
    print(f" False Positive (FP) : {fp:,}", flush=True)
    print(f" False Negative (FN) : {fn:,}", flush=True)
    print(f" True Positive  (TP) : {tp:,}", flush=True)
    print(f" ----------------------------------------------------", flush=True)
    print(f" Accuracy            : {acc*100:.2f}%", flush=True)
    print(f" Sensitivity (Recall): {sens*100:.2f}%", flush=True)
    print(f" Specificity         : {spec*100:.2f}%", flush=True)
    print(f" Precision           : {prec*100:.2f}%", flush=True)
    print(f" F1-Score            : {f1*100:.2f}%", flush=True)
    print(f" ROC-AUC Score       : {roc_auc:.4f}", flush=True)
    print("=" * 65, flush=True)
    
    # 1. Simpan CSV & Render Gambar Fig. 8 (Confusion Matrix)
    cm_df = pd.DataFrame(cm, index=['Actual Normal (0)', 'Actual AFib (1)'], columns=['Pred Normal (0)', 'Pred AFib (1)'])
    cm_df.to_csv(os.path.join(RESULTS_DIR, 'fig8_confusion_matrix.csv'))
    
    plt.figure(figsize=(7, 6), dpi=300)
    sns.set_theme(style="white")
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', cbar=True,
                xticklabels=['Predicted Normal', 'Predicted AFib'],
                yticklabels=['Actual Normal', 'Actual AFib'],
                annot_kws={"size": 14, "weight": "bold"})
    plt.title('Fig. 8: Classifier Confusion Matrix (Isolated Test Set)', fontsize=13, weight='bold', pad=15)
    plt.xlabel('Predicted Class', fontsize=11, weight='bold')
    plt.ylabel('True Class', fontsize=11, weight='bold')
    
    metrics_text = (f"Accuracy: {acc*100:.2f}% | Sensitivity (Recall): {sens*100:.2f}%\n"
                    f"Specificity: {spec*100:.2f}% | Precision: {prec*100:.2f}% | F1-Score: {f1*100:.2f}%")
    plt.figtext(0.5, -0.05, metrics_text, wrap=True, horizontalalignment='center', fontsize=9.5,
                 bbox=dict(boxstyle='round,pad=0.5', facecolor='#f0f4f8', edgecolor='#cbd5e1'))
    
    fig8_path = os.path.join(RESULTS_DIR, 'Fig_8_Confusion_Matrix.png')
    fig8_root = os.path.join(BASE_DIR, 'Fig_8_Confusion_Matrix.png')
    plt.savefig(fig8_path, bbox_inches='tight')
    plt.savefig(fig8_root, bbox_inches='tight')
    plt.close()
    
    # 2. Simpan CSV & Render Gambar Fig. 9 (Convergence & ROC Curve)
    fpr, tpr, thresholds = roc_curve(y_test, y_pred_prob)
    
    roc_df = pd.DataFrame({'False_Positive_Rate': fpr, 'True_Positive_Rate': tpr, 'Threshold': thresholds})
    roc_df.to_csv(os.path.join(RESULTS_DIR, 'fig9_roc_curve_points.csv'), index=False)
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=300)
    
    # Subplot (a): Loss & Accuracy Convergence
    epochs = [1, 2]
    losses = [0.0870, 0.0270]
    val_losses = [0.0309, 0.0205]
    accs = [0.9711, 0.9922]
    val_accs = [0.9932, 0.9945]
    
    ax1.plot(epochs, losses, 'b-o', label='Training Loss', linewidth=2)
    ax1.plot(epochs, val_losses, 'r--s', label='Validation Loss', linewidth=2)
    ax1.set_xlabel('Epochs', fontsize=11, weight='bold')
    ax1.set_ylabel('Loss (Binary Crossentropy)', fontsize=11, weight='bold', color='black')
    ax1.grid(True, linestyle=':', alpha=0.6)
    
    ax1_twin = ax1.twinx()
    ax1_twin.plot(epochs, accs, 'g-o', label='Training Accuracy', linewidth=2)
    ax1_twin.plot(epochs, val_accs, 'm--s', label='Validation Accuracy', linewidth=2)
    ax1_twin.set_ylabel('Accuracy', fontsize=11, weight='bold', color='black')
    
    lines_1, labels_1 = ax1.get_legend_handles_labels()
    lines_2, labels_2 = ax1_twin.get_legend_handles_labels()
    ax1.legend(lines_1 + lines_2, labels_1 + labels_2, loc='center right', fontsize=9)
    ax1.set_title('(a) Loss and Accuracy Convergence Curves', fontsize=12, weight='bold')
    
    # Subplot (b): ROC Curve
    ax2.plot(fpr, tpr, color='#2563eb', lw=2.5, label=f'ROC Curve (AUC = {roc_auc:.4f})')
    ax2.plot([0, 1], [0, 1], color='#94a3b8', lw=1.5, linestyle='--', label='Random Chance (AUC = 0.5000)')
    ax2.set_xlim([0.0, 1.0])
    ax2.set_ylim([0.0, 1.05])
    ax2.set_xlabel('False Positive Rate (1 - Specificity)', fontsize=11, weight='bold')
    ax2.set_ylabel('True Positive Rate (Sensitivity)', fontsize=11, weight='bold')
    ax2.set_title('(b) Receiver Operating Characteristic (ROC)', fontsize=12, weight='bold')
    ax2.legend(loc="lower right", fontsize=10)
    ax2.grid(True, linestyle=':', alpha=0.6)
    
    plt.suptitle('Fig. 9: Model Diagnostic Efficiency Profiling', fontsize=14, weight='bold', y=1.02)
    plt.tight_layout()
    
    fig9_path = os.path.join(RESULTS_DIR, 'Fig_9_Diagnostic_Efficiency_Profiling.png')
    fig9_root = os.path.join(BASE_DIR, 'Fig_9_Diagnostic_Efficiency_Profiling.png')
    plt.savefig(fig9_path, bbox_inches='tight')
    plt.savefig(fig9_root, bbox_inches='tight')
    plt.close()
    
    print("\n[SUKSES] Seluruh file CSV dan Grafik Jurnal Fig 8 & Fig 9 telah berhasil digenerate!", flush=True)

if __name__ == '__main__':
    evaluate_and_generate()
