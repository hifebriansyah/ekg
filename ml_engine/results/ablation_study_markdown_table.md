### Table R6: Comprehensive 4-Stage Preprocessing & Imbalance Mitigation Ablation Study
*Empirical evaluation across 3 independent random patient-level shuffles with zero patient leakage. Results reported as Mean ± SD (sample standard deviation, ddof=1).*

| Preprocessing Stage | Balancing Strategy | Calibrated $T^*$ | ROC-AUC | F1-Score (%) | Accuracy (%) | Sensitivity (%) | Specificity (%) | Precision (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Raw ECG** | Unweighted | 0.52 | **0.7967 ± 0.2116** | 17.94% ± 21.02% | 78.07% ± 30.72% | 43.95% ± 50.43% | 74.04% ± 39.57% | 11.27% ± 13.28% |
| **Bandpass-Only** | Unweighted | 0.45 | **0.7036 ± 0.3299** | 13.57% ± 22.33% | 76.04% ± 32.66% | 33.50% ± 56.74% | 71.79% ± 42.23% | 8.61% ± 13.83% |
| **Bandpass + Notches** | Unweighted | 0.51 | **0.6516 ± 0.5360** | 50.38% ± 49.43% | 87.15% ± 20.97% | 46.50% ± 49.03% | 87.84% ± 20.83% | 56.63% ± 51.27% |
| **Full DSP Cascade** | Unweighted | 0.50 | **0.7406 ± 0.3350** | 23.69% ± 24.10% | 83.38% ± 22.94% | 40.47% ± 51.92% | 80.61% ± 29.77% | 18.43% ± 16.50% |
| **Full DSP Cascade + SMOTE Oversampling** | Smote | 0.63 | **0.6878 ± 0.5095** | 20.75% ± 30.97% | 74.29% ± 21.04% | 65.60% ± 56.83% | 71.91% ± 23.48% | 14.09% ± 21.83% |
| **Full DSP Cascade + Cost-Sensitive Weight** | Class Weight | 0.78 | **0.8017 ± 0.3020** | 53.73% ± 50.13% | 98.30% ± 1.93% | 50.32% ± 49.38% | 99.04% ± 1.42% | 58.63% ± 52.14% |
