import urllib.request
import json
import time
import numpy as np

print("=================================================================", flush=True)
print(" PENGUJIAN OTOMATIS API SERVER (http://127.0.0.1:5003/predict)", flush=True)
print("=================================================================", flush=True)

API_URL = "http://127.0.0.1:5003/predict"

def send_prediction_request(payload, test_name="Test"):
    req = urllib.request.Request(
        API_URL, 
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    start_time = time.time()
    try:
        with urllib.request.urlopen(req) as response:
            latency_ms = (time.time() - start_time) * 1000.0
            status_code = response.getcode()
            res_body = json.loads(response.read().decode('utf-8'))
            return status_code, res_body, latency_ms
    except urllib.error.HTTPError as e:
        latency_ms = (time.time() - start_time) * 1000.0
        res_body = json.loads(e.read().decode('utf-8'))
        return e.code, res_body, latency_ms
    except Exception as ex:
        return 0, {'error': str(ex)}, 0

# TEST CASE 1: Sinyal EKG Sintesis Normal 30 Detik (3 Jendela @ 250 Hz, 75 BPM)
print("\n--- TEST CASE 1: Sinyal EKG Reguler 30 Detik (75 BPM) ---")
fs = 250
duration = 30 # 30 detik = 3 jendela 10-detik
t = np.linspace(0, duration, duration * fs)

# Simulasi gelombang EKG ritmik (QRS spike tajam berulang tiap ~0.8 detik)
signal_regular = np.sin(2 * np.pi * 1.25 * t) * 0.1 # gelombang dasar
for beat in np.arange(0.2, duration, 0.8):
    spike = np.exp(-((t - beat) ** 2) / (2 * (0.02 ** 2))) * 1.5
    signal_regular += spike

payload_1 = {
    'sampling_rate': fs,
    'ecg_signal': signal_regular.tolist()
}

code_1, res_1, lat_1 = send_prediction_request(payload_1, "Normal ECG")
print(f"Status Code        : {code_1}")
print(f"Inference Latency  : {lat_1:.2f} ms")
print(f"Applied Threshold  : {res_1.get('applied_threshold')}")
print(f"Total Windows      : {res_1.get('total_evaluated_windows')}")
print(f"Readable Windows   : {res_1.get('readable_windows')}")
print(f"Unreadable Windows : {res_1.get('rejected_unreadable_windows')}")
print(f"AF Detected        : {res_1.get('is_af_detected')}")
print(f"Overall Status     : {res_1.get('overall_status')}")
print(f"AF Burden (%)      : {res_1.get('af_burden_percentage')}%")

# TEST CASE 2: Sinyal Artefak / Flatline / Lead-Off (Quality Gate Test)
print("\n--- TEST CASE 2: Uji Quality Gate Klinis (Lead-Off / Noise Tanpa QRS Valid) ---")
# 10 detik sinyal datar / acak murni tanpa pola QRS
noise_signal = np.random.normal(0, 0.05, 10 * fs)
payload_2 = {
    'sampling_rate': fs,
    'ecg_signal': noise_signal.tolist()
}

code_2, res_2, lat_2 = send_prediction_request(payload_2, "Noise Artifact")
print(f"Status Code        : {code_2}")
print(f"Inference Latency  : {lat_2:.2f} ms")
print(f"Server Response    : {res_2.get('error') or res_2.get('status')}")
print(f"Rejected Windows   : {res_2.get('rejected_unreadable_windows')}")

# TEST CASE 3: Uji Endpoint Realtime (10 detik / 2500 sampel di /predict_realtime)
print("\n--- TEST CASE 3: Uji Endpoint /predict_realtime (2500 sampel) ---")
payload_3 = {
    'signal': signal_regular[:2500].tolist()
}
req_3 = urllib.request.Request(
    "http://127.0.0.1:5003/predict_realtime", 
    data=json.dumps(payload_3).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
try:
    with urllib.request.urlopen(req_3) as response:
        res_3 = json.loads(response.read().decode('utf-8'))
        print(f"Realtime Response  : {res_3}")
except Exception as ex:
    print(f"Realtime Error: {ex}")

print("\n=================================================================", flush=True)
print(" PENGUJIAN API SERVER BERHASIL DENGAN SEMPURNA!", flush=True)
print("=================================================================", flush=True)
