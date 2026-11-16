import os
import sys
import zipfile
import urllib.request
import time
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, 'raw_data')
os.makedirs(RAW_DIR, exist_ok=True)

DATABASES = {
    'ltafdb': {
        'name': 'PhysioNet Long-Term Atrial Fibrillation Database (84 subjek, 128 Hz)',
        'zip_url': 'https://physionet.org/static/published-projects/ltafdb/long-term-af-database-1.0.0.zip',
        'target_dir': os.path.join(RAW_DIR, 'ltafdb'),
        'zip_name': 'ltafdb_full.zip'
    },
    'shdb-af': {
        'name': 'SHDB-AF: A Japanese Holter ECG Database of Atrial Fibrillation',
        'zip_url': 'https://physionet.org/static/published-projects/shdb-af/shdb-af-a-japanese-holter-ecg-database-of-atrial-fibrillation-1.0.1.zip',
        'target_dir': os.path.join(RAW_DIR, 'shdb-af'),
        'zip_name': 'shdb_af_full.zip'
    },
    'afdb': {
        'name': 'PhysioNet MIT-BIH Atrial Fibrillation Database (External Validation, 23 subjek, 250 Hz)',
        'zip_url': 'https://physionet.org/static/published-projects/afdb/mit-bih-atrial-fibrillation-database-1.0.0.zip',
        'target_dir': os.path.join(RAW_DIR, 'afdb'),
        'zip_name': 'afdb_full.zip'
    }
}

def is_valid_zip(file_path):
    if not os.path.exists(file_path):
        return False
    try:
        with zipfile.ZipFile(file_path, 'r') as zf:
            test = zf.testzip()
            return test is None
    except Exception:
        return False

def count_records_in_dir(directory):
    p = Path(directory)
    hea_files = list(p.rglob("*.hea"))
    valid_recs = []
    for h in hea_files:
        dat = h.with_suffix('.dat')
        if dat.exists() and h.stem.lower() != 'records':
            valid_recs.append(h.stem)
    return sorted(list(set(valid_recs)))

def download_file_chunked(url, dest_path):
    tmp_path = dest_path + '.download.tmp'
    print(f"\n[DOWNLOAD] Mengunduh: {url}")
    print(f"[DESTINATION] {dest_path}")
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    req = urllib.request.Request(url, headers=headers)
    
    t0 = time.time()
    last_print_time = t0
    chunk_size = 1024 * 1024 # 1 MB chunk
    
    with urllib.request.urlopen(req, timeout=30) as response, open(tmp_path, 'wb') as out_file:
        total_size = int(response.headers.get('Content-Length', 0))
        downloaded = 0
        
        while True:
            chunk = response.read(chunk_size)
            if not chunk:
                break
            out_file.write(chunk)
            downloaded += len(chunk)
            
            now = time.time()
            if now - last_print_time >= 5.0 or downloaded == total_size:
                elapsed = max(1e-5, now - t0)
                speed_mb = (downloaded / (1024 * 1024)) / elapsed
                downloaded_mb = downloaded / (1024 * 1024)
                
                if total_size > 0:
                    pct = (downloaded / total_size) * 100
                    total_mb = total_size / (1024 * 1024)
                    print(f"  Progress: {pct:5.1f}% | {downloaded_mb:7.1f} MB / {total_mb:7.1f} MB | {speed_mb:5.2f} MB/s", flush=True)
                else:
                    print(f"  Progress: {downloaded_mb:7.1f} MB terunduh | {speed_mb:5.2f} MB/s", flush=True)
                last_print_time = now

    if os.path.exists(dest_path):
        os.remove(dest_path)
    os.rename(tmp_path, dest_path)
    print(f"[DOWNLOAD SELESAI] Total: {downloaded / (1024*1024):.1f} MB dalam {time.time() - t0:.1f} detik.", flush=True)

def extract_zip(zip_path, extract_to):
    print(f"\n[EXTRACT] Mengekstrak {os.path.basename(zip_path)} ke {extract_to}...", flush=True)
    t0 = time.time()
    with zipfile.ZipFile(zip_path, 'r') as zf:
        zf.extractall(extract_to)
    print(f"[EXTRACT SELESAI] Selesai dalam {time.time() - t0:.1f} detik.", flush=True)

def run_download():
    print("=======================================================================", flush=True)
    print(" Unduh Otomatis Seluruh Dataset PhysioNet (LTAFDB, SHDB-AF, & AFDB)", flush=True)
    print("=======================================================================", flush=True)
    
    for db_key, db_info in DATABASES.items():
        print(f"\n>>> Memproses Basis Data: {db_info['name']}", flush=True)
        zip_dest = os.path.join(RAW_DIR, db_info['zip_name'])
        target_folder = db_info['target_dir']
        
        # Cek apakah folder tujuan sudah memiliki rekaman lengkap
        existing_recs = count_records_in_dir(target_folder)
        if db_key == 'ltafdb' and len(existing_recs) >= 80:
            print(f"  [SUDAH LENGKAP] LTAFDB telah memiliki {len(existing_recs)} rekaman lengkap di {target_folder}. Melewatkan.", flush=True)
            continue
        if db_key == 'shdb-af' and len(existing_recs) >= 80:
            print(f"  [SUDAH LENGKAP] SHDB-AF telah memiliki {len(existing_recs)} rekaman lengkap di {target_folder}. Melewatkan.", flush=True)
            continue
        if db_key == 'afdb' and len(existing_recs) >= 20:
            print(f"  [SUDAH LENGKAP] AFDB telah memiliki {len(existing_recs)} rekaman lengkap di {target_folder}. Melewatkan.", flush=True)
            continue
            
        # Periksa validitas zip
        need_download = True
        if is_valid_zip(zip_dest):
            print(f"  [ZIP DITEMUKAN] Berkas ZIP valid ditemukan di disk: {zip_dest}", flush=True)
            need_download = False
            
        if need_download:
            try:
                download_file_chunked(db_info['zip_url'], zip_dest)
            except Exception as e:
                print(f"  [ERROR] Gagal mengunduh {db_key}: {e}", flush=True)
                print(f"  [ALTERNATIF] Anda dapat mengunduh manual dari browser: {db_info['zip_url']}", flush=True)
                continue
                
        # Ekstraksi
        if is_valid_zip(zip_dest):
            os.makedirs(target_folder, exist_ok=True)
            try:
                extract_zip(zip_dest, target_folder)
                recs = count_records_in_dir(target_folder)
                print(f"  [VERIFIKASI] {db_key.upper()} terdeteksi: {len(recs)} rekaman lengkap (.hea + .dat).", flush=True)
            except Exception as e:
                print(f"  [ERROR] Gagal mengekstrak {db_key}: {e}", flush=True)

    print("\n=======================================================================", flush=True)
    print(" Ringkasan Akhir Status Dataset:", flush=True)
    for db_key, db_info in DATABASES.items():
        recs = count_records_in_dir(db_info['target_dir'])
        print(f"  - {db_key.upper():8s}: {len(recs)} rekaman lengkap (.hea + .dat)", flush=True)
    print("=======================================================================", flush=True)

if __name__ == '__main__':
    run_download()
