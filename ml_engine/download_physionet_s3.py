import os
import sys
import hashlib
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, 'raw_data')

DATABASES = {
    'ltafdb': {
        'name': 'PhysioNet Long-Term Atrial Fibrillation Database (84 subjek, 128 Hz)',
        's3_url': 'https://physionet-open.s3.amazonaws.com/ltafdb/1.0.0/',
        'dest_dir': os.path.join(RAW_DIR, 'ltafdb'),
        'required_exts': ['.hea', '.dat', '.atr']
    },
    'shdb-af': {
        'name': 'SHDB-AF: A Japanese Holter ECG Database of Atrial Fibrillation (98 subjek beranotasi)',
        's3_url': 'https://physionet-open.s3.amazonaws.com/shdb-af/1.0.1/',
        'dest_dir': os.path.join(RAW_DIR, 'shdb-af'),
        'required_exts': ['.hea', '.dat', '.atr', '.csv']
    },
    'afdb': {
        'name': 'PhysioNet MIT-BIH Atrial Fibrillation Database (External Validation, 23 subjek)',
        's3_url': 'https://physionet-open.s3.amazonaws.com/afdb/1.0.0/',
        'dest_dir': os.path.join(RAW_DIR, 'afdb'),
        'required_exts': ['.hea', '.dat', '.atr']
    }
}

def verify_file_sha256(file_path, expected_hash):
    if not os.path.exists(file_path):
        return False
    try:
        h = hashlib.sha256()
        with open(file_path, 'rb') as f:
            while chunk := f.read(1024 * 1024):
                h.update(chunk)
        return h.hexdigest().lower() == expected_hash.lower()
    except Exception:
        return False

def download_single_file(url, dest_path, expected_hash, max_retries=3):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    tmp_path = dest_path + '.part'
    
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r, open(tmp_path, 'wb') as out:
                while chunk := r.read(512 * 1024):
                    out.write(chunk)
            
            # Verifikasi hash
            if verify_file_sha256(tmp_path, expected_hash):
                if os.path.exists(dest_path):
                    os.remove(dest_path)
                os.rename(tmp_path, dest_path)
                return True, os.path.getsize(dest_path)
            else:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
        except Exception:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            time.sleep(1)
            
    return False, 0

def sync_database(db_key, db_info, max_workers=6):
    print(f"\n=======================================================================", flush=True)
    print(f" Menyelaraskan Basis Data: [{db_key.upper()}]", flush=True)
    print(f" Deskripsi : {db_info['name']}", flush=True)
    print(f" Folder    : {db_info['dest_dir']}", flush=True)
    print(f"=======================================================================", flush=True)
    
    dest_dir = db_info['dest_dir']
    os.makedirs(dest_dir, exist_ok=True)
    s3_base = db_info['s3_url']
    
    # 1. Unduh SHA256SUMS.txt
    sha_dest = os.path.join(dest_dir, 'SHA256SUMS.txt')
    try:
        req = urllib.request.Request(s3_base + 'SHA256SUMS.txt', headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as r, open(sha_dest, 'wb') as f:
            f.write(r.read())
        print(f"  [OK] SHA256SUMS.txt berhasil diunduh.", flush=True)
    except Exception as e:
        print(f"  [ERROR] Gagal mengunduh SHA256SUMS.txt: {e}", flush=True)
        return False
        
    # 2. Parse file yang perlu diunduh
    lines = open(sha_dest, 'r', encoding='utf-8', errors='ignore').read().splitlines()
    sha_map = {}
    for l in lines:
        parts = l.strip().split(maxsplit=1)
        if len(parts) == 2:
            sha_map[parts[1]] = parts[0]
            
    files_to_download = []
    for fname, exp_hash in sha_map.items():
        ext = os.path.splitext(fname)[1].lower()
        
        # Ekstensi yang relevan untuk penelitian EKG
        if ext not in db_info['required_exts']:
            continue
            
        file_path = os.path.join(dest_dir, fname)
        if verify_file_sha256(file_path, exp_hash):
            continue # Sudah ada dan hash cocok
            
        files_to_download.append((fname, exp_hash))
        
    print(f"  Total berkas diperlukan : {len(files_to_download)} berkas baru/perlu diperbarui.", flush=True)
    if not files_to_download:
        print(f"  [SELESAI] Seluruh berkas {db_key.upper()} sudah lengkap dan terverifikasi 100%!", flush=True)
        return True
        
    total_bytes = 0
    t0 = time.time()
    completed = 0
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(download_single_file, s3_base + fname, os.path.join(dest_dir, fname), exp_hash): fname
            for fname, exp_hash in files_to_download
        }
        
        for future in as_completed(futures):
            fname = futures[future]
            ok, sz = future.result()
            completed += 1
            total_bytes += sz
            elapsed = max(1e-5, time.time() - t0)
            speed_mb = (total_bytes / (1024 * 1024)) / elapsed
            
            if ok:
                pct = (completed / len(files_to_download)) * 100
                print(f"  [{completed:3d}/{len(files_to_download):3d}] ({pct:5.1f}%) {fname:20s} ({sz/(1024*1024):5.1f} MB) @ {speed_mb:.2f} MB/s", flush=True)
            else:
                print(f"  [GAGAL] Gagal mengunduh {fname} setelah beberapa percobaan!", flush=True)
                
    print(f"  [SUKSES] Unduhan {db_key.upper()} selesai dalam {time.time()-t0:.1f} detik.", flush=True)
    return True

def run_all():
    print("=======================================================================", flush=True)
    print(" Unduh Otomatis Seluruh Dataset PhysioNet via Open AWS S3 Mirror", flush=True)
    print(" Kecepatan Penuh, Tanpa Throttling, Checksum SHA256 Otomatis per Berkas", flush=True)
    print("=======================================================================", flush=True)
    
    # Urutan: LTAFDB (~3.7 GB) -> SHDB-AF (~5.2 GB) -> AFDB (~1.2 GB)
    for db_key in ['ltafdb', 'shdb-af', 'afdb']:
        sync_database(db_key, DATABASES[db_key], max_workers=6)
        
    print("\n=======================================================================", flush=True)
    print(" Memvalidasi Seluruh Berkas via verify_checksums.py...", flush=True)
    print("=======================================================================", flush=True)
    os.system(f'"{sys.executable}" "{os.path.join(BASE_DIR, "verify_checksums.py")}"')
    
    print("\n=======================================================================", flush=True)
    print(" Menjalankan Preprocessing 1_preprocess.py (Quality Gate)...", flush=True)
    print("=======================================================================", flush=True)
    os.system(f'"{sys.executable}" "{os.path.join(BASE_DIR, "1_preprocess.py")}"')

if __name__ == '__main__':
    run_all()
