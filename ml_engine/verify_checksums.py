import os
import hashlib
import pathlib

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE_DIR, 'raw_data')

def verify_database(db_key):
    print(f"\n=======================================================")
    print(f" Verifikasi Checksum SHA256: [{db_key.upper()}]")
    print(f"=======================================================")
    db_root = pathlib.Path(RAW_DIR) / db_key
    if not db_root.exists():
        print(f" Direktori {db_root} belum ditemukan.")
        return False
        
    sha_files = list(db_root.rglob("SHA256SUMS.txt"))
    if not sha_files:
        print(f" Berkas SHA256SUMS.txt belum ditemukan di dalam {db_root}.")
        return False
        
    sha_path = sha_files[0]
    folder = sha_path.parent
    print(f" Memeriksa berkas di: {folder}")
    
    lines = sha_path.read_text(encoding='utf-8', errors='ignore').splitlines()
    bad = 0
    checked = 0
    missing = 0
    skipped_optional = 0
    
    REQUIRED_EXTS = ['.hea', '.dat', '.atr', '.csv']
    
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        expected_hash, name = parts
        
        # Saring file lama/opsional (misal folder old/ di AFDB atau file dokumentasi/qrs)
        ext = os.path.splitext(name)[1].lower()
        if ext not in REQUIRED_EXTS or name.startswith('old/'):
            skipped_optional += 1
            continue
            
        file_path = folder / name
        if not file_path.exists():
            print(f"  [HILANG] {name}", flush=True)
            missing += 1
        else:
            try:
                actual_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
                if actual_hash.lower() != expected_hash.lower():
                    print(f"  [BERMASALAH/CORRUPT] {name}", flush=True)
                    bad += 1
                else:
                    checked += 1
            except Exception as e:
                print(f"  [ERROR BACA] {name}: {e}", flush=True)
                bad += 1
                
    print(f" Hasil Verifikasi [{db_key.upper()}]:", flush=True)
    print(f"   - File Klinis Cocok (SHA256 Valid) : {checked}", flush=True)
    print(f"   - File Bermasalah/Corrupt          : {bad}", flush=True)
    print(f"   - File Klinis Hilang               : {missing}", flush=True)
    print(f"   - File Opsional/Doc/Old Diabaikan  : {skipped_optional}", flush=True)
    return bad == 0 and missing == 0 and checked > 0

def main():
    print("=======================================================================")
    print(" Verifikasi Integritas Dataset PhysioNet via SHA256SUMS.txt")
    print("=======================================================================")
    results = {}
    for db in ['ltafdb', 'shdb-af', 'afdb']:
        results[db] = verify_database(db)
        
    print("\n=======================================================================")
    print(" Rangkuman Verifikasi:")
    for db, ok in results.items():
        status = "LOLOS (100% Valid)" if ok else "BELUM LENGKAP / ADA MASALAH"
        print(f"   - {db.upper():8s}: {status}")
    print("=======================================================================")

if __name__ == '__main__':
    main()
