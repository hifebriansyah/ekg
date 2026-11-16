import os
import sys
import time
import subprocess

BASE_DIR = 'D:/ekgbaru/ml_engine'

def run_step(script_name, description):
    print("\n" + "=" * 70, flush=True)
    print(f" [PIPELINE] {description} ({script_name})", flush=True)
    print("=" * 70, flush=True)
    
    script_path = os.path.join(BASE_DIR, script_name)
    python_exe = sys.executable
    
    t0 = time.time()
    res = subprocess.run([python_exe, "-u", script_path], cwd=BASE_DIR)
    dur = time.time() - t0
    
    if res.returncode != 0:
        print(f"\n[ERROR] Langkah {script_name} gagal dengan kode exit {res.returncode}!", flush=True)
        return False
        
    print(f"\n[SELESAI] Langkah {script_name} sukses dalam {dur:.1f} detik!", flush=True)
    return True

def main():
    print("=================================================================", flush=True)
    print(" MEMULAI PIPELINE END-TO-END MACHINE LEARNING REVISI JURNAL", flush=True)
    print("=================================================================", flush=True)
    
    # 1. Pastikan Download Dataset Lengkap
    if not run_step("segmented_batch_download.py", "Tahap 1: Pengunduhan Dataset Klinis PhysioNet"):
        print("[GAGAL] Pengunduhan dataset gagal.")
        return
        
    # 2. Eksekusi Preprocessing Sinyal & Subject-Level Extraction
    if not run_step("1_preprocess.py", "Tahap 2: Preprocessing Sinyal & Segmentasi 10-Detik"):
        print("[GAGAL] Preprocessing sinyal gagal.")
        return
        
    # 3. Pelatihan Model CNN-LSTM Bebas Leakage & Ekspor Fig 8/9
    if not run_step("2_train_model.py", "Tahap 3: Pelatihan CNN-LSTM & Evaluasi Metrik Jurnal"):
        print("[GAGAL] Pelatihan model gagal.")
        return
        
    print("\n" + "=" * 70, flush=True)
    print(" SELURUH PROSES PIPELINE MACHINE LEARNING TELAH SELESAI 100%!", flush=True)
    print(" Model Baru: D:/ekgbaru/ml_engine/cnn_lstm_model.h5", flush=True)
    print(" Laporan & Grafik Jurnal: D:/ekgbaru/ml_engine/results/", flush=True)
    print("=================================================================", flush=True)

if __name__ == '__main__':
    main()
