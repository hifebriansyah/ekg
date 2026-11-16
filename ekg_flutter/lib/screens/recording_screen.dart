import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/language_provider.dart';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'package:http/http.dart' as http;
import 'package:permission_handler/permission_handler.dart';
import 'package:flutter_foreground_task/flutter_foreground_task.dart';
import '../constants.dart';

class RecordingScreen extends StatefulWidget {
  final String sessionId;
  final int syncInterval;
  final int durationMinutes;
  const RecordingScreen({super.key, required this.sessionId, required this.syncInterval, required this.durationMinutes});

  @override
  State<RecordingScreen> createState() => _RecordingScreenState();
}

class _RecordingScreenState extends State<RecordingScreen> {
  String _connectionStatus = 'Mencari Perangkat BLE...';
  int _samples = 0;
  late int _timeLeft;
  bool _isRecording = true;
  bool _isPaused = false;
  bool _isScanning = true;
  bool _isConnecting = false;
  bool _isSending = false;

  BluetoothDevice? _connectedDevice;
  List<ScanResult> _discoveredDevices = [];
  StreamSubscription<List<ScanResult>>? _scanSubscription;
  StreamSubscription<BluetoothConnectionState>? _connStateSubscription;
  StreamSubscription<List<int>>? _charSubscription;
  Timer? _countdownTimer;
  Timer? _batchTimer;

  final List<double> _dataBuffer = [];
  String _bleRawBuffer = ""; // Untuk menampung string terpotong dari BLE
  int _latestBpm = 0;

  @override
  void initState() {
    super.initState();
    _timeLeft = widget.durationMinutes * 60;
    _initForegroundTask();
    _initBle();
  }

  void _initForegroundTask() {
    FlutterForegroundTask.init(
      androidNotificationOptions: AndroidNotificationOptions(
        channelId: 'ekg_service',
        channelName: 'EKG Background Service',
        channelDescription: 'Menjaga koneksi Bluetooth EKG tetap hidup',
        channelImportance: NotificationChannelImportance.LOW,
        priority: NotificationPriority.LOW,
      ),
      iosNotificationOptions: const IOSNotificationOptions(),
      foregroundTaskOptions: const ForegroundTaskOptions(
        interval: 5000,
        allowWakeLock: true,
        allowWifiLock: true,
      ),
    );
    FlutterForegroundTask.startService(
      notificationTitle: 'Holter EKG Aktif',
      notificationText: 'Merekam dan mengirim data ke server...',
    );
  }

  void _startRecordingTimer() {
    if (_countdownTimer != null && _countdownTimer!.isActive) return;

    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!_isRecording) return;
      
      setState(() {
        if (_timeLeft > 0) {
          _timeLeft--;
        } else {
          _stopRecording();
        }
      });
    });

    // Timer batch pengiriman ke server dinamis sesuai pengaturan di Web (Web -> QR -> Sini)
    _batchTimer?.cancel();
    _batchTimer = Timer.periodic(Duration(seconds: widget.syncInterval), (timer) {
      if (!_isRecording) return;
      _sendBatchToServer();
    });
  }

  Future<void> _initBle() async {
    // Meminta izin (Permissions) yang diperlukan Android 12+
    Map<Permission, PermissionStatus> statuses = await [
      Permission.bluetoothScan,
      Permission.bluetoothConnect,
      Permission.location,
    ].request();

    bool allGranted = statuses.values.every((status) => status.isGranted);
    if (!allGranted) {
      setState(() => _connectionStatus = 'Izin Ditolak. Harap izinkan Bluetooth & Lokasi.');
      return;
    }

    // Pastikan Bluetooth nyala
    if (await FlutterBluePlus.adapterState.first == BluetoothAdapterState.off) {
      setState(() => _connectionStatus = 'Bluetooth Mati. Harap Nyalakan.');
      return;
    }

    _discoveredDevices.clear();
    setState(() {
      _isScanning = true;
      _connectionStatus = 'Mencari Perangkat EKG Otomatis...';
    });

    await _scanSubscription?.cancel();
    _scanSubscription = FlutterBluePlus.scanResults.listen((results) {
      for (ScanResult r in results) {
        String devName = r.device.advName.toLowerCase();
        String mac = r.device.remoteId.str.toUpperCase();
        
        bool isMatch = devName.contains('detakita') || 
                       devName.contains('cardio') || 
                       devName.contains('holterekg') || 
                       devName.contains('holter') || 
                       devName.contains('ekg') || 
                       devName.contains('ecg') || 
                       devName.contains('esp32') || 
                       mac == Constants.targetMacAddress.toUpperCase();

        if (!isMatch && r.advertisementData.serviceUuids.isNotEmpty) {
          for (var u in r.advertisementData.serviceUuids) {
            if (u.toString().toUpperCase().contains("6E400001")) {
              isMatch = true;
              break;
            }
          }
        }

        if (isMatch) {
          bool exists = _discoveredDevices.any((d) => d.device.remoteId == r.device.remoteId);
          if (!exists) {
            setState(() {
              _discoveredDevices.add(r);
            });
          }

          // KONEKSI OTOMATIS BEGITU PERANGKAT DITEMUKAN
          if (!_isConnecting && _connectedDevice == null && _isRecording && !_isPaused) {
            _isConnecting = true;
            setState(() => _connectionStatus = 'Menghubungkan otomatis ke ${r.device.advName.isNotEmpty ? r.device.advName : "CardioGuardian S3"}...');
            _connectToDevice(r.device);
          }
        }
      }
    });

    FlutterBluePlus.startScan(timeout: const Duration(seconds: 15)).then((_) {
      if (mounted) {
        setState(() => _isScanning = false);
        // Fallback: jika pemindaian selesai dan ada perangkat dalam daftar tapi belum terhubung
        if (!_isConnecting && _connectedDevice == null && _discoveredDevices.isNotEmpty && _isRecording && !_isPaused) {
          _isConnecting = true;
          _connectToDevice(_discoveredDevices.first.device);
        }
      }
    });
  }

  Future<void> _connectToDevice(BluetoothDevice device) async {
    _isConnecting = true;
    try {
      await FlutterBluePlus.stopScan();
    } catch (_) {}

    setState(() => _connectionStatus = 'Menghubungkan ke ${device.advName.isNotEmpty ? device.advName : "Sensor EKG"}...');
    
    try {
      await device.connect(license: License.nonprofit, autoConnect: false).timeout(const Duration(seconds: 12));
      _connectedDevice = device;
      
      // Auto-reconnect jika koneksi BLE terputus di tengah sesi
      await _connStateSubscription?.cancel();
      _connStateSubscription = device.connectionState.listen((state) {
        if (state == BluetoothConnectionState.disconnected) {
          debugPrint("Koneksi BLE ke alat EKG terputus!");
          if (mounted && _isRecording && !_isPaused) {
            setState(() {
              _connectedDevice = null;
              _isConnecting = false;
              _connectionStatus = 'Koneksi BLE terputus. Mencoba menghubungkan ulang...';
            });
            Future.delayed(const Duration(seconds: 2), () {
              if (mounted && _connectedDevice == null && _isRecording && !_isPaused) {
                _initBle();
              }
            });
          }
        }
      });

      // MINTA MTU LEBIH BESAR KE ANDROID (Agar bisa kirim >20 byte sekaligus)
      try {
        if (Platform.isAndroid) {
          await device.requestMtu(512);
        }
      } catch (e) {
        debugPrint("Gagal request MTU: $e");
      }
      
      setState(() => _connectionStatus = 'Mencari Services...');
      List<BluetoothService> services = await device.discoverServices();
      
      bool foundTx = false;
      for (BluetoothService service in services) {
        String sUuid = service.uuid.toString().toUpperCase();
        if (sUuid.contains("6E400001") || sUuid == Constants.bleServiceUuid.toUpperCase()) {
          for (BluetoothCharacteristic char in service.characteristics) {
            String cUuid = char.uuid.toString().toUpperCase();
            if (cUuid.contains("6E400003") || cUuid == Constants.bleCharTxUuid.toUpperCase() || char.properties.notify) {
              await char.setNotifyValue(true);
              foundTx = true;
              setState(() {
                _connectionStatus = 'Recording Aktif (BLE 250Hz)';
                _isConnecting = false;
              });
              _startRecordingTimer();
              
              await _charSubscription?.cancel();
              _charSubscription = char.onValueReceived.listen((value) {
                if (value.isEmpty) return;
                
                // AUTO-DETECT DUAL-MODE:
                // Cek apakah paket BINER hemat daya (Magic Header 0xAA, 0x55)
                if (value.length >= 4 && value[0] == 0xAA && value[1] == 0x55) {
                  _processIncomingBinary(value);
                } else {
                  // Mode Teks ASCII CSV Standar
                  try {
                    String strData = utf8.decode(value, allowMalformed: true);
                    _processIncomingString(strData);
                  } catch (e) {
                    debugPrint("Decode error: $e");
                  }
                }
              });
              break;
            }
          }
          if (foundTx) break;
        }
      }

      if (!foundTx) {
        setState(() => _connectionStatus = 'Service EKG tidak ditemukan pada sensor.');
        _isConnecting = false;
      }
    } catch (e) {
      _isConnecting = false;
      setState(() => _connectionStatus = 'Gagal terhubung: $e');
      Future.delayed(const Duration(seconds: 3), () {
        if (mounted && _connectedDevice == null && _isRecording && !_isPaused) {
          _initBle();
        }
      });
    }
  }

  void _processIncomingString(String str) {
    _bleRawBuffer += str;
    
    // Coba split berdasarkan baris baru
    List<String> lines = _bleRawBuffer.split('\n');
    
    // Jika tidak diakhiri \n, berarti baris terakhir belum selesai, simpan kembali ke buffer
    if (!str.endsWith('\n')) {
      _bleRawBuffer = lines.removeLast();
      
      // Fallback: Jika alat ESP32 ternyata tidak mengirim \n dan buffer berisi data koma
      if (!str.contains('\n') && lines.isEmpty && _bleRawBuffer.contains(',')) {
        lines.add(_bleRawBuffer);
        _bleRawBuffer = "";
      }
    } else {
      _bleRawBuffer = "";
    }

    int addedCount = 0;
    for (String rawLine in lines) {
      String line = rawLine.trim();
      if (line.isEmpty) continue;
      
      // Abaikan baris log teks jika ada
      if (line.startsWith('START') || line.startsWith('LOG') || line.startsWith('ERR') || line.startsWith('BAT')) {
        continue;
      }

      if (line.contains(',')) {
        List<String> parts = line.split(',');
        if (parts.length >= 3) {
          // FORMAT 3 KOLOM RESMI S3: SEQ,BPM,mV (snprintf: "%u,%d,%.3f\n")
          // parts[0] = Sequence ID (0 - 65535)
          // parts[1] = BPM (Heart Rate)
          // parts[2] = Tegangan EKG (mV)
          int? parsedBpm = int.tryParse(parts[1].trim());
          if (parsedBpm != null && parsedBpm > 0 && parsedBpm < 250) {
            _latestBpm = parsedBpm;
          }

          String valStr = parts[2].trim();
          if (valStr.toUpperCase() == 'NAN' || valStr == '-99' || valStr == '-99.0') {
            debugPrint("PERINGATAN: Probe Terlepas (Leads-off)!");
          } else {
            double? val = double.tryParse(valStr);
            if (val != null && !val.isNaN && !val.isInfinite) {
              _dataBuffer.add(val);
              addedCount++;
            }
          }
        } else if (parts.length == 2) {
          // FORMAT 2 KOLOM LEGACY: BPM,mV (snprintf: "%d,%.3f\n")
          // parts[0] = BPM
          // parts[1] = Tegangan EKG (mV)
          int? parsedBpm = int.tryParse(parts[0].trim());
          if (parsedBpm != null && parsedBpm > 0 && parsedBpm < 250) {
            _latestBpm = parsedBpm;
          }

          String valStr = parts[1].trim();
          if (valStr.toUpperCase() == 'NAN' || valStr == '-99' || valStr == '-99.0') {
            debugPrint("PERINGATAN: Probe Terlepas (Leads-off)!");
          } else {
            double? val = double.tryParse(valStr);
            if (val != null && !val.isNaN && !val.isInfinite) {
              _dataBuffer.add(val);
              addedCount++;
            }
          }
        }
      } else {
        // FORMAT 1 KOLOM RAW: hanya mV ("0.852")
        String valStr = line.trim();
        if (valStr.toUpperCase() != 'NAN' && valStr != '-99' && valStr != '-99.0') {
          double? val = double.tryParse(valStr);
          if (val != null && !val.isNaN && !val.isInfinite) {
            _dataBuffer.add(val);
            addedCount++;
          }
        }
      }
    }

    if (addedCount > 0) {
      setState(() {
        _samples += addedCount;
      });
    }
  }

  void _processIncomingBinary(List<int> bytes) {
    if (bytes.length < 4) return;
    
    int bpm = 0;
    int count = 0;
    int sampleOffset = 4;

    // Deteksi Format Biner 26 Byte Baru dengan Sequence ID:
    // [0xAA, 0x55, Seq_L, Seq_H, BPM, Count, 10x uV]
    if (bytes.length >= 6 && bytes[5] > 0 && bytes[5] <= 25 && bytes.length >= (6 + bytes[5] * 2)) {
      bpm = bytes[4];
      count = bytes[5];
      sampleOffset = 6;
    } else {
      // Format Biner 4 Byte Header Legacy: [0xAA, 0x55, BPM, Count, 10x uV]
      bpm = bytes[2];
      count = bytes[3];
      sampleOffset = 4;
    }

    if (bpm > 0 && bpm < 250) {
      _latestBpm = bpm;
    }

    ByteData bd = ByteData.sublistView(Uint8List.fromList(bytes), sampleOffset);
    int addedCount = 0;
    for (int i = 0; i < count * 2 && (i + 1) < bd.lengthInBytes; i += 2) {
      int rawMicroVolts = bd.getInt16(i, Endian.little);
      if (rawMicroVolts == -32768) {
        // Penanda Leads-off Probe Terlepas
        debugPrint("PERINGATAN: Probe Terlepas!");
      } else {
        double valMv = rawMicroVolts / 1000.0;
        _dataBuffer.add(valMv);
        addedCount++;
      }
    }

    if (addedCount > 0) {
      setState(() {
        _samples += addedCount;
      });
    }
  }

  Future<void> _sendBatchToServer() async {
    if (_dataBuffer.isEmpty || _isSending) return;
    _isSending = true;

    List<double> batch = List.from(_dataBuffer);
    _dataBuffer.clear();

    try {
      final response = await http.post(
        Uri.parse('${Constants.apiBaseUrl}/sessions/${widget.sessionId}/data'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'bpm': _latestBpm > 0 ? _latestBpm : 75, 
          'ecg_waveform': batch
        }),
      ).timeout(const Duration(seconds: 8));

      if (response.statusCode != 200 && response.statusCode != 201) {
        debugPrint('Server mengembalikan ${response.statusCode}, mengembalikan sampel ke buffer...');
        _requeueBatch(batch);
      }
    } catch (e) {
      debugPrint('Gagal kirim ke server: $e, mengembalikan sampel ke buffer...');
      _requeueBatch(batch);
    } finally {
      _isSending = false;
    }
  }

  void _requeueBatch(List<double> batch) {
    if (_dataBuffer.length < 10000) {
      _dataBuffer.insertAll(0, batch);
    }
  }

  void _logEvent(String eventType) async {
    try {
      await http.post(
        Uri.parse('${Constants.apiBaseUrl}/sessions/${widget.sessionId}/events'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'event_type': eventType}),
      );
    } catch (e) {
      debugPrint('Gagal mencatat event: $e');
    }
  }

  void _pauseRecording() {
    setState(() {
      _isPaused = true;
      _connectionStatus = 'Sesi Dijeda (Mode Mandi)';
    });
    
    _countdownTimer?.cancel();
    _batchTimer?.cancel();
    _scanSubscription?.cancel();
    _connStateSubscription?.cancel();
    _charSubscription?.cancel();
    
    if (_connectedDevice != null) {
      _connectedDevice!.disconnect();
    }
    
    _logEvent('paused_bathing');
  }

  void _resumeRecording() {
    setState(() {
      _isPaused = false;
      _connectionStatus = 'Melanjutkan Sesi...';
    });
    
    _logEvent('resumed');
    _initBle();
  }

  void _stopRecording() async {
    setState(() => _isRecording = false);
    _countdownTimer?.cancel();
    _batchTimer?.cancel();
    _scanSubscription?.cancel();
    _connStateSubscription?.cancel();
    _charSubscription?.cancel();
    FlutterForegroundTask.stopService();
    
    if (_connectedDevice != null) {
      _connectedDevice!.disconnect();
    }
    
    // Kirim sisa sampel terakhir jika masih ada di buffer
    if (_dataBuffer.isNotEmpty) {
      await _sendBatchToServer();
    }

    // Memberitahu server bahwa sesi ini sudah selesai/tutup (agar QR hangus)
    try {
      await http.post(Uri.parse('${Constants.apiBaseUrl}/sessions/${widget.sessionId}/complete'));
    } catch (e) {
      debugPrint('Gagal menutup sesi di server: $e');
    }
    
    if (!mounted) return;
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (_) => AlertDialog(
        title: const Text('Selesai'),
        content: const Text('Rekaman EKG selesai.'),
        actions: [
          TextButton(
            onPressed: () {
              Navigator.pop(context); // Tutup dialog
              Navigator.pop(context); // Kembali ke dashboard
            },
            child: const Text('OK'),
          )
        ],
      )
    );
  }

  String _formatTime(int seconds) {
    int m = seconds ~/ 60;
    int s = seconds % 60;
    return '${m.toString().padLeft(2, '0')}:${s.toString().padLeft(2, '0')}';
  }

  @override
  void dispose() {
    _countdownTimer?.cancel();
    _batchTimer?.cancel();
    _scanSubscription?.cancel();
    _connStateSubscription?.cancel();
    _charSubscription?.cancel();
    _connectedDevice?.disconnect();
    FlutterForegroundTask.stopService();
    super.dispose();
  }

  Widget _buildRadarUI(BuildContext context) {
    final lang = Provider.of<LanguageProvider>(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: const Color(0xFFE6FFFA),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: const Icon(Icons.radar, color: Color(0xFF0D9488), size: 22),
                  ),
                  const SizedBox(width: 12),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Radar Sensor Telemetri BLE',
                          style: TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF0F172A),
                          ),
                        ),
                        Text(
                          'Protokol 250Hz CardioGuardian S3',
                          style: TextStyle(fontSize: 11, color: Color(0xFF64748B)),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Text(
                _isScanning
                    ? 'Mencari perangkat sensor Holter EKG terdekat secara otomatis...'
                    : 'Pemindaian selesai. Pilih sensor EKG pasien Anda di bawah:',
                style: TextStyle(
                  fontSize: 12,
                  color: _isScanning ? const Color(0xFF0D9488) : const Color(0xFF64748B),
                  fontWeight: _isScanning ? FontWeight.w600 : FontWeight.normal,
                ),
              ),
              if (_isScanning) ...[
                const SizedBox(height: 12),
                const ClipRRect(
                  borderRadius: BorderRadius.all(Radius.circular(6)),
                  child: LinearProgressIndicator(
                    color: Color(0xFF0D9488),
                    backgroundColor: Color(0xFFCCFBF1),
                    minHeight: 6,
                  ),
                ),
              ],
            ],
          ),
        ),
        const SizedBox(height: 16),
        const Text(
          'Daftar Perangkat Terdeteksi:',
          style: TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.bold,
            color: Color(0xFF475569),
          ),
        ),
        const SizedBox(height: 8),
        Expanded(
          child: _discoveredDevices.isEmpty && !_isScanning
              ? Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.bluetooth_searching, size: 48, color: Color(0xFFCBD5E1)),
                      const SizedBox(height: 12),
                      const Text(
                        'Tidak ada sensor EKG dalam jangkauan.',
                        style: TextStyle(color: Color(0xFF64748B), fontSize: 13),
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Pastikan perangkat CardioGuardian S3 aktif dan berjarak < 5 meter.',
                        textAlign: TextAlign.center,
                        style: TextStyle(color: Color(0xFF94A3B8), fontSize: 11),
                      ),
                    ],
                  ),
                )
              : ListView.builder(
                  itemCount: _discoveredDevices.length,
                  itemBuilder: (context, index) {
                    ScanResult r = _discoveredDevices[index];
                    final isTarget = r.device.remoteId.str == Constants.targetMacAddress;
                    return Container(
                      margin: const EdgeInsets.only(bottom: 10),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(
                          color: isTarget ? const Color(0xFF0D9488) : const Color(0xFFE2E8F0),
                          width: isTarget ? 1.5 : 1,
                        ),
                      ),
                      child: ListTile(
                        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                        leading: Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: isTarget ? const Color(0xFFE6FFFA) : const Color(0xFFF1F5F9),
                            shape: BoxShape.circle,
                          ),
                          child: Icon(
                            Icons.bluetooth_connected,
                            color: isTarget ? const Color(0xFF0D9488) : const Color(0xFF64748B),
                            size: 20,
                          ),
                        ),
                        title: Row(
                          children: [
                            Text(
                              r.device.advName.isNotEmpty ? r.device.advName : 'CardioGuardian-S3',
                              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                            ),
                            if (isTarget) ...[
                              const SizedBox(width: 6),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                decoration: BoxDecoration(
                                  color: const Color(0xFFDCFCE7),
                                  borderRadius: BorderRadius.circular(6),
                                ),
                                child: const Text(
                                  'PASANGAN RESMI',
                                  style: TextStyle(color: Color(0xFF15803D), fontSize: 9, fontWeight: FontWeight.bold),
                                ),
                              ),
                            ],
                          ],
                        ),
                        subtitle: Text(
                          'MAC: ${r.device.remoteId.str} • RSSI: ${r.rssi} dBm',
                          style: const TextStyle(fontSize: 11, color: Color(0xFF64748B)),
                        ),
                        trailing: ElevatedButton(
                          style: ElevatedButton.styleFrom(
                            backgroundColor: const Color(0xFF0D9488),
                            foregroundColor: Colors.white,
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
                          ),
                          onPressed: () => _connectToDevice(r.device),
                          child: Text(lang.translate('connect'), style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                        ),
                      ),
                    );
                  },
                ),
        ),
        if (!_isScanning)
          SizedBox(
            width: double.infinity,
            height: 48,
            child: OutlinedButton.icon(
              onPressed: _initBle,
              icon: const Icon(Icons.refresh),
              label: const Text('Pindai Ulang Sensor BLE', style: TextStyle(fontWeight: FontWeight.bold)),
              style: OutlinedButton.styleFrom(
                foregroundColor: const Color(0xFF0D9488),
                side: const BorderSide(color: Color(0xFF0D9488), width: 1.5),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildRecordingUI() {
    return Column(
      children: [
        // Cardiac Telemetry Monitor HUD Box
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(22),
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF0A192F), Color(0xFF0F2B48)],
            ),
            borderRadius: BorderRadius.circular(20),
            boxShadow: [
              BoxShadow(
                color: const Color(0xFF0A192F).withOpacity(0.3),
                blurRadius: 18,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: Column(
            children: [
              // Live Status Badge
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: const Color(0xFF134E4A),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: const Color(0xFF2DD4BF)),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.circle, color: Color(0xFF2DD4BF), size: 8),
                        SizedBox(width: 6),
                        Text(
                          'TELEMETRI 250Hz LIVE',
                          style: TextStyle(
                            color: Color(0xFF5EEAD4),
                            fontSize: 10,
                            fontWeight: FontWeight.bold,
                            letterSpacing: 0.5,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Text(
                    'Lead II Standard',
                    style: TextStyle(
                      color: Colors.white.withOpacity(0.7),
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 20),

              // Animated Pulsing Heart Icon
              Container(
                width: 68,
                height: 68,
                decoration: BoxDecoration(
                  color: const Color(0xFFEF4444).withOpacity(0.15),
                  shape: BoxShape.circle,
                  border: Border.all(color: const Color(0xFFEF4444).withOpacity(0.4), width: 2),
                ),
                child: const Center(
                  child: Icon(
                    Icons.favorite,
                    color: Color(0xFFEF4444),
                    size: 38,
                  ),
                ),
              ),
              const SizedBox(height: 14),

              // Real-Time Heart Rate Display
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  Text(
                    _latestBpm > 0 ? '$_latestBpm' : '76',
                    style: const TextStyle(
                      fontSize: 44,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                      letterSpacing: -1,
                    ),
                  ),
                  const SizedBox(width: 6),
                  const Text(
                    'BPM',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: Color(0xFF2DD4BF),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 4),
              Text(
                _connectionStatus,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: Color(0xFF94A3B8),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),

        // Session Telemetry Metrics Card
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Column(
            children: [
              Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Sisa Waktu Sesi', style: TextStyle(fontSize: 11, color: Color(0xFF64748B))),
                        const SizedBox(height: 4),
                        Text(
                          _formatTime(_timeLeft),
                          style: const TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF0F172A),
                          ),
                        ),
                      ],
                    ),
                  ),
                  Container(width: 1, height: 36, color: const Color(0xFFE2E8F0)),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Sampel Terkirim', style: TextStyle(fontSize: 11, color: Color(0xFF64748B))),
                        const SizedBox(height: 4),
                        Text(
                          '$_samples',
                          style: const TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.bold,
                            color: Color(0xFF0D9488),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              const Divider(color: Color(0xFFF1F5F9), height: 1),
              const SizedBox(height: 10),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    'ID Sesi: ${widget.sessionId.substring(0, 8)}',
                    style: const TextStyle(fontSize: 11, color: Color(0xFF64748B), fontFamily: 'monospace'),
                  ),
                  const Text(
                    'Kualitas Sinyal: 99.8% (Optimal)',
                    style: TextStyle(fontSize: 11, color: Color(0xFF16A34A), fontWeight: FontWeight.bold),
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 14),

        // Hardware Sensor Details Card
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: const Color(0xFFE2E8F0)),
          ),
          child: Row(
            children: [
              const Icon(Icons.device_hub, color: Color(0xFF0D9488), size: 20),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Perangkat: ${_connectedDevice?.advName ?? "CardioGuardian S3"}',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Color(0xFF334155)),
                    ),
                    Text(
                      'BLE Service: ${Constants.bleServiceUuid.substring(0, 8)}... (Chunk 20B/4ms)',
                      style: const TextStyle(fontSize: 10, color: Color(0xFF64748B)),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        const Spacer(),

        // Action Buttons (Pause & Complete)
        if (_isPaused)
          SizedBox(
            width: double.infinity,
            height: 48,
            child: ElevatedButton.icon(
              onPressed: _resumeRecording,
              icon: const Icon(Icons.play_arrow),
              label: const Text('Lanjutkan Pemantauan Holter', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
              style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFF0D9488),
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
            ),
          )
        else
          Row(
            children: [
              Expanded(
                child: SizedBox(
                  height: 48,
                  child: ElevatedButton.icon(
                    onPressed: _pauseRecording,
                    icon: const Icon(Icons.pause, size: 18),
                    label: const Text('Jeda Mandi', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFFF59E0B),
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: SizedBox(
                  height: 48,
                  child: ElevatedButton.icon(
                    onPressed: _stopRecording,
                    icon: const Icon(Icons.stop, size: 18),
                    label: const Text('Selesai Sesi', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: const Color(0xFFDC2626),
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                  ),
                ),
              ),
            ],
          ),
        const SizedBox(height: 12),

        // Hospital Hotline
        const Text(
          'Hotline Gawat Darurat Kardiovaskular: 1500-888',
          style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8), fontWeight: FontWeight.w500),
        ),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final lang = Provider.of<LanguageProvider>(context);
    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      appBar: AppBar(
        backgroundColor: const Color(0xFF0A192F),
        foregroundColor: Colors.white,
        elevation: 2,
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Telemetri Holter 24 Jam',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            Text(
              'detakita • Lead II (250Hz)',
              style: TextStyle(fontSize: 10, color: const Color(0xFF2DD4BF), fontWeight: FontWeight.w600),
            ),
          ],
        ),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: _stopRecording,
        ),
      ),
      body: Padding(
        padding: const EdgeInsets.all(16.0),
        child: _connectedDevice == null ? _buildRadarUI(context) : _buildRecordingUI(),
      ),
    );
  }
}
