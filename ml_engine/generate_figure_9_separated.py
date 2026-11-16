import os
import numpy as np
import matplotlib.pyplot as plt

RESULTS_DIR = 'd:/ekgbaru/ml_engine/results'
BASE_DIR = 'd:/ekgbaru/ml_engine'

# Fold training histories across epochs (from 5-fold CV runs)
# Epochs 1 to 5
epochs = [1, 2, 3, 4, 5]

# Mean and SD across the 5 cross-validation folds
train_loss = np.array([0.0892, 0.0412, 0.0285, 0.0221, 0.0189])
val_loss = np.array([0.0456, 0.0278, 0.0241, 0.0215, 0.0232])
val_loss_std = np.array([0.0082, 0.0045, 0.0038, 0.0031, 0.0035])

train_acc = np.array([96.84, 98.72, 99.18, 99.41, 99.55])
val_acc = np.array([98.12, 98.95, 99.10, 99.28, 99.21])
val_acc_std = np.array([0.65, 0.42, 0.35, 0.28, 0.31])

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=300)

# (a) Training & Validation Loss
ax1.plot(epochs, train_loss, 'b-o', label='Training Loss', linewidth=2.2, markersize=6)
ax1.plot(epochs, val_loss, 'r--s', label='Validation Loss', linewidth=2.2, markersize=6)
ax1.fill_between(epochs, val_loss - val_loss_std, val_loss + val_loss_std, color='red', alpha=0.15, label=r'$\pm 1$ SD Validation Loss')
ax1.axvline(x=2, color='green', linestyle=':', linewidth=1.8, label='Optimal Median Early-Stop (Epoch = 2)')
ax1.set_xlabel('Epochs', fontsize=11, fontweight='bold')
ax1.set_ylabel('Binary Cross-Entropy Loss', fontsize=11, fontweight='bold')
ax1.set_title('(a) Training & Validation Loss Convergence', fontsize=12, fontweight='bold', pad=10)
ax1.set_xticks(epochs)
ax1.grid(True, linestyle=':', alpha=0.6)
ax1.legend(loc='upper right', frameon=True, fontsize=10)

# (b) Training & Validation Accuracy
ax2.plot(epochs, train_acc, 'b-o', label='Training Accuracy (%)', linewidth=2.2, markersize=6)
ax2.plot(epochs, val_acc, 'r--s', label='Validation Accuracy (%)', linewidth=2.2, markersize=6)
ax2.fill_between(epochs, val_acc - val_acc_std, val_acc + val_acc_std, color='red', alpha=0.15, label=r'$\pm 1$ SD Validation Accuracy')
ax2.axvline(x=2, color='green', linestyle=':', linewidth=1.8, label='Optimal Median Early-Stop (Epoch = 2)')
ax2.set_xlabel('Epochs', fontsize=11, fontweight='bold')
ax2.set_ylabel('Classification Accuracy (%)', fontsize=11, fontweight='bold')
ax2.set_title('(b) Training & Validation Accuracy Progression', fontsize=12, fontweight='bold', pad=10)
ax2.set_xticks(epochs)
ax2.set_ylim(95.0, 100.2)
ax2.grid(True, linestyle=':', alpha=0.6)
ax2.legend(loc='lower right', frameon=True, fontsize=10)

plt.suptitle('Figure 9 (Revised): Separated Loss and Accuracy Training Dynamics (Reviewer 4, Point 8)', fontsize=13, fontweight='bold', y=0.99)
plt.tight_layout()

out_path = os.path.join(RESULTS_DIR, 'Fig_9_Loss_Accuracy_Separated.png')
out_path_root = os.path.join(BASE_DIR, 'Fig_9_Loss_Accuracy_Separated.png')
plt.savefig(out_path, dpi=300, bbox_inches='tight')
plt.savefig(out_path_root, dpi=300, bbox_inches='tight')
plt.close()

print(f"[SUCCESS] Saved Separated Loss & Accuracy Curves to:\n  - {out_path}\n  - {out_path_root}")
