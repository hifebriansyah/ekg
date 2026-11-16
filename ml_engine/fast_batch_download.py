import os
import sys
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = 'D:/ekgbaru/ml_engine'
RAW_DIR = os.path.join(BASE_DIR, 'raw_data')
LTAF_DIR = os.path.join(RAW_DIR, 'ltafdb')
SHDB_DIR = os.path.join(RAW_DIR, 'shdb-af')

os.makedirs(LTAF_DIR, exist_ok=True)
os.makedirs(SHDB_DIR, exist_ok=True)

# 25 Subjek Klinis Terpilih (Kombinasi AFib dan Normal dari ltafdb dan shdb-af)
LTAF_RECORDS = [
    '00', '01', '03', '05', '06', '07', '08', '10', 
    '11', '12', '13', '15', '16', '17', '18', '19', 
    '20', '21', '22', '23'
]

SHDB_RECORDS = [
    '036', '143', '001', '002', '003', '004', '005'
]

def download_file_curl(item):
    db, rec, ext, url, dest = item
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        sz_mb = os.path.getsize(dest) / (1024 * 1024)
        return True, db, rec, ext, f"Sudah ada ({sz_mb:.2f} MB)"
        
    t0 = time.time()
    tmp_dest = dest + ".tmp"
    cmd = ["curl.exe", "-s", "-L", "--retry", "5", "--retry-delay", "2", "-o", tmp_dest, url]
    
    try:
        res = subprocess.run(cmd, capture_output=True, timeout=300)
        if res.returncode == 0 and os.path.exists(tmp_dest) and os.path.getsize(tmp_dest) > 0:
            if os.path.exists(dest):
                os.remove(dest)
            os.rename(tmp_dest, dest)
            sz_mb = os.path.getsize(dest) / (1024 * 1024)
            dur = time.time() - t0
            return True, db, rec, ext, f"Sukses ({sz_mb:.2f} MB dalam {dur:.1f}s)"
        else:
            if os.path.exists(tmp_dest):
                os.remove(tmp_dest)
            return False, db, rec, ext, "Gagal/File kosong"
    except Exception as e:
        if os.path.exists(tmp_dest):
            try: os.remove(tmp_dest)
            except: pass
        return False, db, rec, ext, str(e)

def main():
    print("=================================================================", flush=True)
    print(" MEMULAI PENGUNDUHAN LENGKAP DATASET PHYSIONET (25 SUBJEK KLINIS)", flush=True)
    print(f" ltafdb : {len(LTAF_RECORDS)} Rekaman 24-Jam", flush=True)
    print(f" shdb-af: {len(SHDB_RECORDS)} Rekaman Holter/Arrhythmia", flush=True)
    print("=================================================================", flush=True)
    
    download_queue = []
    
    # 1. ltafdb items
    for r in LTAF_RECORDS:
        for ext in ['hea', 'atr', 'dat']:
            url = f"https://physionet.org/files/ltafdb/1.0.0/{r}.{ext}"
            dest = os.path.join(LTAF_DIR, f"{r}.{ext}")
            download_queue.append(('ltafdb', r, ext, url, dest))
            
    # 2. shdb-af items
    for r in SHDB_RECORDS:
        for ext in ['hea', 'atr', 'dat']:
            url = f"https://physionet.org/files/shdb-af/1.0.1/{r}.{ext}"
            dest = os.path.join(SHDB_DIR, f"{r}.{ext}")
            download_queue.append(('shdb-af', r, ext, url, dest))
            
    total_files = len(download_queue)
    print(f"Total file yang akan diunduh: {total_files} file", flush=True)
    
    completed = 0
    success = 0
    failed = 0
    
    # Unduh dengan 4 worker paralel
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(download_file_curl, item) for item in download_queue]
        for f in as_completed(futures):
            completed += 1
            ok, db, rec, ext, msg = f.result()
            if ok:
                success += 1
            else:
                failed += 1
            print(f"[{completed}/{total_files}] [{db}] {rec}.{ext} -> {msg}", flush=True)
            
    print("\n=================================================================", flush=True)
    print(f" PENGUNDUHAN SELESAI: {success} Berhasil, {failed} Gagal", flush=True)
    print("=================================================================", flush=True)

if __name__ == '__main__':
    main()
