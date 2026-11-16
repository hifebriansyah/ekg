import os
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = 'D:/ekgbaru/ml_engine'
RAW_DIR = os.path.join(BASE_DIR, 'raw_data')
LTAF_DIR = os.path.join(RAW_DIR, 'ltafdb')
SHDB_DIR = os.path.join(RAW_DIR, 'shdb-af')

os.makedirs(LTAF_DIR, exist_ok=True)
os.makedirs(SHDB_DIR, exist_ok=True)

USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'

# 20 Subjek Klinis Terpilih (Kombinasi AFib dan Normal dari ltafdb dan shdb-af)
RECORDS_TO_DOWNLOAD = [
    # ltafdb (24-Hour Continuous ECG)
    ('ltafdb', '00', 'https://physionet.org/files/ltafdb/1.0.0/00.dat', os.path.join(LTAF_DIR, '00.dat')),
    ('ltafdb', '01', 'https://physionet.org/files/ltafdb/1.0.0/01.dat', os.path.join(LTAF_DIR, '01.dat')),
    ('ltafdb', '03', 'https://physionet.org/files/ltafdb/1.0.0/03.dat', os.path.join(LTAF_DIR, '03.dat')),
    ('ltafdb', '05', 'https://physionet.org/files/ltafdb/1.0.0/05.dat', os.path.join(LTAF_DIR, '05.dat')),
    ('ltafdb', '06', 'https://physionet.org/files/ltafdb/1.0.0/06.dat', os.path.join(LTAF_DIR, '06.dat')),
    ('ltafdb', '07', 'https://physionet.org/files/ltafdb/1.0.0/07.dat', os.path.join(LTAF_DIR, '07.dat')),
    ('ltafdb', '08', 'https://physionet.org/files/ltafdb/1.0.0/08.dat', os.path.join(LTAF_DIR, '08.dat')),
    ('ltafdb', '10', 'https://physionet.org/files/ltafdb/1.0.0/10.dat', os.path.join(LTAF_DIR, '10.dat')),
    ('ltafdb', '11', 'https://physionet.org/files/ltafdb/1.0.0/11.dat', os.path.join(LTAF_DIR, '11.dat')),
    ('ltafdb', '12', 'https://physionet.org/files/ltafdb/1.0.0/12.dat', os.path.join(LTAF_DIR, '12.dat')),

    # shdb-af (12-Lead Arrhythmia & AF Database)
    ('shdb-af', '036', 'https://physionet.org/files/shdb-af/1.0.1/036.dat', os.path.join(SHDB_DIR, '036.dat')),
    ('shdb-af', '143', 'https://physionet.org/files/shdb-af/1.0.1/143.dat', os.path.join(SHDB_DIR, '143.dat')),
    ('shdb-af', '001', 'https://physionet.org/files/shdb-af/1.0.1/001.dat', os.path.join(SHDB_DIR, '001.dat')),
    ('shdb-af', '002', 'https://physionet.org/files/shdb-af/1.0.1/002.dat', os.path.join(SHDB_DIR, '002.dat')),
    ('shdb-af', '003', 'https://physionet.org/files/shdb-af/1.0.1/003.dat', os.path.join(SHDB_DIR, '003.dat')),
    ('shdb-af', '004', 'https://physionet.org/files/shdb-af/1.0.1/004.dat', os.path.join(SHDB_DIR, '004.dat')),
    ('shdb-af', '005', 'https://physionet.org/files/shdb-af/1.0.1/005.dat', os.path.join(SHDB_DIR, '005.dat')),
    ('shdb-af', '006', 'https://physionet.org/files/shdb-af/1.0.1/006.dat', os.path.join(SHDB_DIR, '006.dat')),
    ('shdb-af', '007', 'https://physionet.org/files/shdb-af/1.0.1/007.dat', os.path.join(SHDB_DIR, '007.dat')),
    ('shdb-af', '008', 'https://physionet.org/files/shdb-af/1.0.1/008.dat', os.path.join(SHDB_DIR, '008.dat')),
]

def download_range_part(url, start_b, end_b, part_file, max_retries=10):
    expected_size = end_b - start_b + 1
    if os.path.exists(part_file) and os.path.getsize(part_file) == expected_size:
        return True
        
    headers = {'User-Agent': USER_AGENT, 'Range': f'bytes={start_b}-{end_b}'}
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=180) as resp, open(part_file + '.tmp', 'wb') as f:
                downloaded = 0
                while True:
                    chunk = resp.read(128 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
            if os.path.exists(part_file):
                os.remove(part_file)
            os.rename(part_file + '.tmp', part_file)
            if os.path.getsize(part_file) == expected_size:
                return True
        except Exception:
            if os.path.exists(part_file + '.tmp'):
                try: os.remove(part_file + '.tmp')
                except: pass
            time.sleep(2 * attempt)
    return False

def download_segmented_record(item, num_parts=8):
    db, rec, url, dest = item
    if os.path.exists(dest) and os.path.getsize(dest) > 100000:
        sz_mb = os.path.getsize(dest) / (1024 * 1024)
        return True, db, rec, f"Sudah lengkap ({sz_mb:.2f} MB)"
        
    t0 = time.time()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            total_size = int(resp.headers.get('Content-Length', 0))
    except Exception as e:
        return False, db, rec, f"Gagal header: {e}"
        
    if total_size == 0:
        return False, db, rec, "Ukuran 0 byte"
        
    chunk_size = total_size // num_parts
    parts = []
    
    with ThreadPoolExecutor(max_workers=num_parts) as executor:
        futures = []
        for i in range(num_parts):
            start_b = i * chunk_size
            end_b = total_size - 1 if i == num_parts - 1 else (i + 1) * chunk_size - 1
            part_path = f"{dest}.p{i}"
            parts.append(part_path)
            futures.append(executor.submit(download_range_part, url, start_b, end_b, part_path, 10))
            
        for f in futures:
            if not f.result():
                return False, db, rec, "Gagal mengunduh partisi setelah 10 percobaan"
                
    # Gabung partisi
    tmp_out = dest + ".tmp"
    with open(tmp_out, 'wb') as outfile:
        for p in parts:
            with open(p, 'rb') as infile:
                outfile.write(infile.read())
            if os.path.exists(p):
                os.remove(p)
                
    if os.path.exists(dest):
        os.remove(dest)
    os.rename(tmp_out, dest)
    
    dur = time.time() - t0
    sz_mb = total_size / (1024 * 1024)
    speed = sz_mb / dur if dur > 0 else 0
    return True, db, rec, f"Sukses ({sz_mb:.2f} MB dalam {dur:.1f}s, {speed:.2f} MB/s)"

def main():
    print("=================================================================", flush=True)
    print(" MEMULAI PENGUNDUHAN MULTI-PART SEGMENTED DATASET PHYSIONET", flush=True)
    print(f" Total Target Subjek: {len(RECORDS_TO_DOWNLOAD)} Pasien Klinis", flush=True)
    print("=================================================================", flush=True)
    
    total = len(RECORDS_TO_DOWNLOAD)
    completed = 0
    success = 0
    failed = 0
    
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {executor.submit(download_segmented_record, item, 8): item for item in RECORDS_TO_DOWNLOAD}
        for f in as_completed(futures):
            completed += 1
            ok, db, rec, msg = f.result()
            if ok:
                success += 1
            else:
                failed += 1
            pct = (completed / total) * 100
            print(f"[{completed}/{total}] ({pct:.1f}%) [{db}] Rekaman {rec} -> {msg}", flush=True)
            
    print("\n=================================================================", flush=True)
    print(f" PENGUNDUHAN SELESAI: {success} Sukses, {failed} Gagal", flush=True)
    print("=================================================================", flush=True)

if __name__ == '__main__':
    main()
