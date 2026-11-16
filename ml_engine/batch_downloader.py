import os
import sys
import time
import glob
import urllib.request
import wfdb
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = 'D:/ekgbaru/ml_engine'
RAW_DIR = os.path.join(BASE_DIR, 'raw_data')
LTAF_DIR = os.path.join(RAW_DIR, 'ltafdb')
SHDB_DIR = os.path.join(RAW_DIR, 'shdb-af')

USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'

def download_chunk(url, start_byte, end_byte, part_path):
    headers = {
        'User-Agent': USER_AGENT,
        'Range': f'bytes={start_byte}-{end_byte}'
    }
    req = urllib.request.Request(url, headers=headers)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp, open(part_path, 'wb') as f:
                while True:
                    buf = resp.read(128 * 1024)
                    if not buf:
                        break
                    f.write(buf)
            return True
        except Exception:
            time.sleep(1)
    return False

def download_segmented_file(url, local_path, num_parts=8):
    if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
        sz_mb = os.path.getsize(local_path) / (1024 * 1024)
        return True, f"Sudah ada ({sz_mb:.2f} MB)"
        
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            total_size = int(resp.headers.get('Content-Length', 0))
    except Exception as e:
        return False, f"Gagal membaca header: {e}"
        
    if total_size == 0:
        return False, "File kosong"
        
    chunk_size = total_size // num_parts
    parts = []
    
    t0 = time.time()
    fname = os.path.basename(local_path)
    
    with ThreadPoolExecutor(max_workers=num_parts) as executor:
        futures = []
        for i in range(num_parts):
            start_b = i * chunk_size
            end_b = total_size - 1 if i == num_parts - 1 else (i + 1) * chunk_size - 1
            part_path = f"{local_path}.part{i}"
            parts.append(part_path)
            futures.append(executor.submit(download_chunk, url, start_b, end_b, part_path))
            
        for f in futures:
            if not f.result():
                # Bersihkan part jika gagal
                for p in parts:
                    if os.path.exists(p):
                        try: os.remove(p)
                        except: pass
                return False, "Gagal mengunduh bagian file"
                
    # Gabungkan partisi
    tmp_final = local_path + ".tmp"
    with open(tmp_final, 'wb') as outfile:
        for part in parts:
            with open(part, 'rb') as infile:
                outfile.write(infile.read())
            if os.path.exists(part):
                os.remove(part)
                
    if os.path.exists(local_path):
        os.remove(local_path)
    os.rename(tmp_final, local_path)
    
    t1 = time.time()
    dur = t1 - t0
    speed = (total_size / (1024 * 1024)) / dur if dur > 0 else 0
    return True, f"Selesai dalam {dur:.1f}s ({speed:.2f} MB/s)"

def select_and_download_records(target_subjects=22):
    print("=================================================================")
    print(" MEMULAI PENGUNDUHAN DATASET KLINIS LENGKAP DARI PHYSIONET")
    print(f" Target Subjek Representatif: {target_subjects} Pasien Klinis")
    print("=================================================================")
    
    # 1. Identifikasi rekaman yang memiliki AFIB dan Normal
    ltaf_atr = glob.glob(os.path.join(LTAF_DIR, "*.atr"))
    shdb_atr = glob.glob(os.path.join(SHDB_DIR, "*.atr"))
    
    ltaf_afib, ltaf_norm = [], []
    for f in ltaf_atr:
        rec = os.path.splitext(f)[0]
        try:
            ann = wfdb.rdann(rec, 'atr')
            notes = [n.upper() for n in ann.aux_note if n]
            if any('AFIB' in n or 'AFL' in n for n in notes):
                ltaf_afib.append(os.path.basename(rec))
            else:
                ltaf_norm.append(os.path.basename(rec))
        except: pass
        
    shdb_afib, shdb_norm = [], []
    for f in shdb_atr:
        rec = os.path.splitext(f)[0]
        try:
            ann = wfdb.rdann(rec, 'atr')
            notes = [n.upper() for n in ann.aux_note if n]
            if any('AFIB' in n or 'AFL' in n for n in notes):
                shdb_afib.append(os.path.basename(rec))
            else:
                shdb_norm.append(os.path.basename(rec))
        except: pass
        
    print(f"[STATUS] ltafdb: {len(ltaf_afib)} AFib, {len(ltaf_norm)} Normal")
    print(f"[STATUS] shdb-af: {len(shdb_afib)} AFib, {len(shdb_norm)} Normal")
    
    # Ambil seimbang: 10 AFib ltafdb, 6 Normal ltafdb, 4 AFib shdb-af, 2 Normal shdb-af = 22 Subjek total
    selected_downloads = []
    for r in ltaf_afib[:10]:
        selected_downloads.append(('ltafdb', r, f"https://physionet.org/files/ltafdb/1.0.0/{r}.dat", os.path.join(LTAF_DIR, f"{r}.dat")))
    for r in ltaf_norm[:6]:
        selected_downloads.append(('ltafdb', r, f"https://physionet.org/files/ltafdb/1.0.0/{r}.dat", os.path.join(LTAF_DIR, f"{r}.dat")))
    for r in shdb_afib[:4]:
        selected_downloads.append(('shdb-af', r, f"https://physionet.org/files/shdb-af/1.0.1/{r}.dat", os.path.join(SHDB_DIR, f"{r}.dat")))
    for r in shdb_norm[:2]:
        selected_downloads.append(('shdb-af', r, f"https://physionet.org/files/shdb-af/1.0.1/{r}.dat", os.path.join(SHDB_DIR, f"{r}.dat")))
        
    print(f"\n[INFO] Total {len(selected_downloads)} rekaman klinis dipilih untuk diunduh:")
    for idx, (db, r, url, dest) in enumerate(selected_downloads, 1):
        print(f"  {idx}. [{db}] Rekaman {r}")
        
    # Download data secara terkelola (3 rekaman paralel, masing-masing 8 koneksi = 24 partisi)
    print("\n[PROSES] Mengunduh rekaman sinyal EKG...")
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {}
        for db, r, url, dest in selected_downloads:
            f = executor.submit(download_segmented_file, url, dest, num_parts=8)
            futures[f] = f"{db}_{r}"
            
        done_count = 0
        total_recs = len(futures)
        for f in as_completed(futures):
            done_count += 1
            rec_id = futures[f]
            ok, msg = f.result()
            print(f"[{done_count}/{total_recs}] {rec_id} -> {msg}")
            
    print("\n[SUKSES] Pengunduhan seluruh subjek klinis PhysioNet telah selesai!")

if __name__ == '__main__':
    select_and_download_records()
