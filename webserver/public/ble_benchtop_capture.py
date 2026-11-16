#!/usr/bin/env python3
"""
BLE Benchtop Capture & Analysis Script — Holter ECG (ESP32-S3, NUS ASCII mode)
================================================================================
Dibuat untuk menjawab Outstanding Item #1 (Reviewer 3.6, Reviewer 5.3-5.4):
pengukuran BENCHTOP NYATA (bukan simulasi) untuk packet-loss, duplikasi,
out-of-order, dan throughput BLE, berdasarkan Sequence ID yang sekarang
benar-benar dikirim oleh firmware (lihat programarduino.txt, format payload
ASCII "SEQ,BPM,mV\\n", BLE_BATCH_COUNT=10 sampel per notifikasi).

PENTING — prinsip yang dipegang sepanjang revisi ini: skrip ini TIDAK
mensimulasikan data apa pun. Semua angka yang dihasilkan skrip ini berasal
dari paket yang benar-benar diterima via BLE dari perangkat fisik yang
menyala. Jika perangkat belum dites, skrip ini tidak akan menghasilkan
apa-apa untuk dilaporkan — itu sudah benar, bukan bug.

CARA PAKAI
----------
1. Install dependency (sekali saja):
       pip install bleak --break-system-packages

2. Nyalakan perangkat Holter (firmware programarduino.txt, mode
   USE_BINARY_BLE = 0 / ASCII CSV) dan pastikan belum terkoneksi ke APK lain.

3. Jalankan skrip ini di laptop/PC yang mendukung BLE (built-in atau dongle):

       python3 ble_benchtop_capture.py --duration 1800 --out capture_run1.csv

   --duration dalam detik (contoh: 1800 = 30 menit). Semakin lama durasi,
   semakin bermakna statistik packet-loss-nya secara statistik.

4. (WAJIB UNTUK ITEM #1 — POWER DRAW) Selama durasi yang sama, ukur arus
   nyata perangkat dengan multimeter/USB power-meter/INA219 yang disisipkan
   seri di jalur baterai. Skrip ini TIDAK bisa mengukur ini untuk Anda —
   itu harus pengukuran fisik independen. Catat mA rata-rata yang terukur.

5. Setelah selesai, skrip otomatis mencetak laporan ringkas dan menyimpan:
     - <out>.csv          : log mentah SEQ,BPM,mV + timestamp host per paket
     - <out>_summary.json : hasil analisis packet-loss/duplikasi/out-of-order

6. Kirim KEDUA file hasil (<out>.csv dan <out>_summary.json) beserta angka
   mA yang Anda ukur secara fisik. Angka-angka itu yang akan dimasukkan ke
   manuskrip sebagai data benchtop terukur — bukan angka dari skrip ini
   yang direkayasa atau diasumsikan.

Tidak ada default untuk arus (mA) atau kapasitas baterai dalam skrip ini
secara sengaja — supaya tidak ada angka yang "kebetulan" masuk ke laporan
tanpa benar-benar diukur.
"""

import argparse
import asyncio
import csv
import json
import sys
import time
from datetime import datetime, timezone

try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    print("[ERROR] Package 'bleak' belum terinstall.")
    print("        Jalankan: pip install bleak --break-system-packages")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Harus sama persis dengan programarduino.txt
# ---------------------------------------------------------------------------
DEVICE_NAME = "holterekg-H2V1"
SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
CHAR_UUID_TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # NOTIFY (device -> host)


def analyze_packet_stream(sequence_numbers, has_hardware_seq=True, wall_duration=0):
    total_received = len(sequence_numbers)
    if total_received == 0:
        return {"error": "Tidak ada paket yang diterima."}

    if has_hardware_seq:
        first_seq = sequence_numbers[0]
        last_seq = sequence_numbers[-1]
        expected_total = (last_seq - first_seq + 1) if last_seq >= first_seq else (last_seq + 65536 - first_seq + 1)

        gaps = []
        duplicates = 0
        out_of_order = 0

        for i in range(1, total_received):
            prev = sequence_numbers[i - 1]
            curr = sequence_numbers[i]
            diff = (curr - prev) if curr >= prev else (curr + 65536 - prev)

            if diff == 0:
                duplicates += 1
            elif diff == 1:
                pass
            elif diff > 1:
                gaps.append((prev, curr, diff - 1))
            else:
                out_of_order += 1

        total_lost = sum(g[2] for g in gaps)
        loss_rate_pct = (total_lost / max(1, total_lost + total_received)) * 100.0

        return {
            "telemetry_format": "3_COLUMN_HARDWARE_SEQ (SEQ,BPM,mV)",
            "total_packets_received": total_received,
            "first_sequence_id": first_seq,
            "last_sequence_id": last_seq,
            "expected_sample_count": expected_total,
            "gap_events_count": len(gaps),
            "gap_events_detail": gaps[:50],
            "total_lost_samples": total_lost,
            "duplicate_packets": duplicates,
            "out_of_order_packets": out_of_order,
            "packet_loss_percentage": round(loss_rate_pct, 4),
            "in_order_delivery_guarantee": (out_of_order == 0 and duplicates == 0),
            "data_source": "REAL_BLE_CAPTURE",
        }
    else:
        # Analisis untuk firmware 2 kolom (BPM, mV) seperti pada ESP32-H2
        expected_samples = int(round(wall_duration * 250.0)) if wall_duration > 0 else total_received
        effective_hz = round(total_received / wall_duration, 2) if wall_duration > 0 else 250.0
        lost = max(0, expected_samples - total_received)
        loss_pct = round((lost / max(1, expected_samples)) * 100.0, 3)

        return {
            "telemetry_format": "2_COLUMN_STREAM (BPM,mV) - ESP32-H2",
            "total_samples_received": total_received,
            "nominal_sampling_rate_hz": 250.0,
            "effective_sampling_rate_hz": effective_hz,
            "expected_samples_at_250hz": expected_samples,
            "estimated_dropped_samples": lost,
            "packet_loss_percentage": loss_pct,
            "data_source": "REAL_BLE_CAPTURE",
        }


class Capture:
    def __init__(self, out_csv_path):
        self.rows = []  # (host_ts_iso, host_ts_unix, seq, bpm, mv_str)
        self.seq_list = []
        self.auto_seq = 0
        self.has_hardware_seq = False
        self.buffer = ""
        self.out_csv_path = out_csv_path
        self.first_packet_wall_time = None
        self.last_packet_wall_time = None
        self.batches_received = 0

    def handle_notification(self, _handle, data: bytearray):
        now = time.time()
        self.batches_received += 1
        if self.first_packet_wall_time is None:
            self.first_packet_wall_time = now
            print(f"\n[INFO] >> Sinyal EKG pertama berhasil diterima dari perangkat! Streaming aktif...")
        self.last_packet_wall_time = now

        try:
            text = data.decode("ascii", errors="replace")
        except Exception:
            return

        if self.batches_received <= 3:
            preview = text.strip().replace("\n", " | ")
            print(f"[DEBUG BLE] Notifikasi #{self.batches_received} diterima ({len(data)} byte): {preview[:60]}")

        self.buffer += text
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            line = line.strip()
            if not line:
                continue

            # Lewati baris header seperti "BPM,mV" atau "SEQ,BPM,mV"
            upper = line.upper()
            if "BPM" in upper and "MV" in upper:
                continue

            parts = line.split(",")
            if len(parts) == 3:
                # Format 3 kolom: SEQ, BPM, mV
                try:
                    seq = int(parts[0])
                    bpm = int(parts[1])
                    mv_str = parts[2]
                    self.has_hardware_seq = True
                except ValueError:
                    continue
            elif len(parts) == 2:
                # Format 2 kolom: BPM, mV (firmware holterekg-H2V1)
                try:
                    bpm = int(parts[0])
                    mv_str = parts[1]
                    self.auto_seq += 1
                    seq = self.auto_seq
                except ValueError:
                    continue
            else:
                continue

            host_ts_iso = datetime.now(timezone.utc).isoformat()
            self.rows.append((host_ts_iso, now, seq, bpm, mv_str))
            self.seq_list.append(seq)

    def flush_csv(self):
        with open(self.out_csv_path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["host_timestamp_utc", "host_timestamp_unix", "seq", "bpm", "ecg_mV"])
            for row in self.rows:
                w.writerow(row)


async def main():
    ap = argparse.ArgumentParser(description="BLE benchtop capture untuk Holter ECG (real device only)")
    ap.add_argument("--duration", type=int, default=1800, help="Durasi capture dalam detik (default: 1800 = 30 menit, contoh: --duration 60 untuk tes 1 menit)")
    ap.add_argument("--out", type=str, default="run1.csv", help="Path file CSV output (default: run1.csv)")
    ap.add_argument("--device-name", type=str, default=DEVICE_NAME, help=f"Nama BLE target (default: {DEVICE_NAME})")
    ap.add_argument("--device-address", type=str, default=None,
                     help="MAC/UUID perangkat BLE jika sudah diketahui (opsional)")
    args = ap.parse_args()

    target_name = args.device_name
    print(f"\n=======================================================")
    print(f" DETAKITA / HOLTER EKG - BLE CAPTURE TOOL (VERSI 2.1)")
    print(f"=======================================================")
    print(f"[INFO] Parser Mode   : Mendukung 2-Kolom (BPM,mV) & 3-Kolom")
    print(f"[INFO] Durasi capture : {args.duration} detik ({args.duration/60:.1f} menit)")
    print(f"[INFO] Target output  : {args.out}")
    print(f"[INFO] Target BLE     : '{target_name}'")
    print(f"[INFO] Mencari perangkat BLE di sekitar laptop...")

    address = args.device_address
    if address is None:
        try:
            # Pertama coba cari spesifik berdasarkan nama
            device = await BleakScanner.find_device_by_name(target_name, timeout=10.0)
            if device:
                address = device.address
            else:
                # Fallback: scan semua perangkat di sekitar dan cari kemiripan nama
                print(f"[INFO] Belum langsung mendeteksi '{target_name}', memindai sinyal BLE sekitar...")
                discovered = await BleakScanner.discover(timeout=8.0)
                matched = None
                print(f"[INFO] Ditemukan {len(discovered)} sinyal BLE di sekitar:")
                for d in discovered:
                    d_name = d.name or "(Tanpa Nama)"
                    print(f"       * {d_name:25s} [{d.address}] (RSSI: {d.rssi} dBm)")
                    name_lower = d_name.lower()
                    if any(k in name_lower for k in ["holter", "ekg", "detakita", "cardioguardian"]):
                        matched = d

                if matched:
                    print(f"\n[INFO] Menemukan perangkat yang cocok: '{matched.name}' [{matched.address}]")
                    address = matched.address
                else:
                    print(f"\n[ERROR] Perangkat '{target_name}' tidak ditemukan.")
                    print("        Panduan:")
                    print("        1. Pastikan Bluetooth di laptop sudah AKTIF.")
                    print("        2. Pastikan perangkat Holter sudah MENYALA.")
                    print("        3. Pastikan Holter BELUM tersambung ke aplikasi Android / HP lain.")
                    print("        4. Anda juga bisa langsung menentukan alamat dengan: --device-address <MAC/UUID>")
                    sys.exit(1)
        except Exception as e:
            print(f"\n[ERROR] Gagal memindai Bluetooth: {e}")
            print("        Pastikan Bluetooth di laptop Anda sudah dinyalakan di Windows Settings.")
            sys.exit(1)

    print(f"[INFO] Menghubungkan ke perangkat: {address} ...")

    cap = Capture(args.out)

    async with BleakClient(address) as client:
        print("[INFO] Terkoneksi. Mulai subscribe notifikasi TX characteristic ...")
        await client.start_notify(CHAR_UUID_TX, cap.handle_notification)

        print(f"[INFO] Merekam selama {args.duration} detik. JANGAN matikan perangkat.")
        print("[INFO] Ukur arus (mA) secara FISIK dan SIMULTAN selama window ini —")
        print("       skrip ini tidak bisa melakukan itu untuk Anda.")

        start = time.time()
        last_report = start
        while time.time() - start < args.duration:
            await asyncio.sleep(1.0)
            if time.time() - last_report >= 10.0:
                n = len(cap.seq_list)
                elapsed = time.time() - start
                batches = cap.batches_received
                print(f"[LIVE] t={elapsed:6.1f}s  notifikasi={batches}  sampel ekg={n}")
                last_report = time.time()

        await client.stop_notify(CHAR_UUID_TX)

    cap.flush_csv()

    if not cap.seq_list:
        print("[ERROR] Tidak ada paket yang diterima sepanjang durasi capture.")
        print("        Tidak ada laporan yang dihasilkan — cek koneksi BLE dan firmware.")
        sys.exit(1)

    wall_duration = (cap.last_packet_wall_time or 0) - (cap.first_packet_wall_time or 0)
    result = analyze_packet_stream(cap.seq_list, has_hardware_seq=cap.has_hardware_seq, wall_duration=wall_duration)
    result["wall_clock_capture_duration_sec"] = round(wall_duration, 3)
    result["effective_throughput_samples_per_sec"] = round(len(cap.seq_list) / wall_duration, 4) if wall_duration > 0 else None
    result["capture_started_utc"] = datetime.fromtimestamp(cap.first_packet_wall_time, tz=timezone.utc).isoformat() if cap.first_packet_wall_time else None
    result["capture_ended_utc"] = datetime.fromtimestamp(cap.last_packet_wall_time, tz=timezone.utc).isoformat() if cap.last_packet_wall_time else None

    summary_path = args.out.rsplit(".", 1)[0] + "_summary.json"
    with open(summary_path, "w") as f:
        json.dump(result, f, indent=2)

    print("\n" + "=" * 70)
    print(" HASIL CAPTURE BENCHTOP NYATA (BUKAN SIMULASI)")
    print("=" * 70)
    for k, v in result.items():
        if k == "gap_events_detail":
            continue
        print(f" {k:35s}: {v}")
    print("=" * 70)
    print(f"[OK] Log mentah disimpan ke : {args.out}")
    print(f"[OK] Ringkasan disimpan ke  : {summary_path}")
    print("[INGAT] Lampirkan juga angka arus (mA) yang Anda ukur secara fisik")
    print("        selama window capture yang sama — skrip ini tidak mengukur itu.")


if __name__ == "__main__":
    asyncio.run(main())
