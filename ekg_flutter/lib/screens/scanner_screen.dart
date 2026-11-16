import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:permission_handler/permission_handler.dart';
import '../providers/language_provider.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:http/http.dart' as http;
import '../constants.dart';
import 'recording_screen.dart';

class ScannerScreen extends StatefulWidget {
  const ScannerScreen({super.key});

  @override
  State<ScannerScreen> createState() => _ScannerScreenState();
}

class _ScannerScreenState extends State<ScannerScreen> {
  final MobileScannerController controller = MobileScannerController(
    detectionSpeed: DetectionSpeed.noDuplicates,
  );
  bool _isScanned = false;
  bool _isValidating = false;
  bool _hasCameraPermission = false;
  bool _isPermissionChecked = false;
  final TextEditingController _manualInputController = TextEditingController();

  @override
  void initState() {
    super.initState();
    _checkCameraPermission();
  }

  Future<void> _checkCameraPermission() async {
    final status = await Permission.camera.request();
    if (mounted) {
      setState(() {
        _hasCameraPermission = status.isGranted;
        _isPermissionChecked = true;
      });
    }
  }

  String? _extractSessionId(String raw) {
    String clean = raw.trim();
    if (clean.isEmpty) return null;

    // 1. Coba decode JSON
    try {
      final decoded = jsonDecode(clean);
      if (decoded is Map) {
        if (decoded['session_id'] != null) return decoded['session_id'].toString().trim();
        if (decoded['sessionId'] != null) return decoded['sessionId'].toString().trim();
        if (decoded['id'] != null) return decoded['id'].toString().trim();
      }
    } catch (_) {}

    // 2. Coba cek URL format (e.g. https://biocope.id/ekg/?session_id=XXXX)
    try {
      if (clean.contains('?') || clean.startsWith('http')) {
        final uri = Uri.parse(clean);
        if (uri.queryParameters.containsKey('session_id')) {
          return uri.queryParameters['session_id']!.trim();
        }
        if (uri.queryParameters.containsKey('sessionId')) {
          return uri.queryParameters['sessionId']!.trim();
        }
        if (uri.queryParameters.containsKey('sid')) {
          return uri.queryParameters['sid']!.trim();
        }
        if (uri.pathSegments.isNotEmpty && uri.pathSegments.last.isNotEmpty) {
          final lastSeg = uri.pathSegments.last;
          if (lastSeg.length >= 8 && RegExp(r'^[a-zA-Z0-9_-]+$').hasMatch(lastSeg)) {
            return lastSeg.trim();
          }
        }
      }
    } catch (_) {}

    // 3. Coba Regex 32-karakter UUID tanpa strip (standar server ekg_data.db)
    final match32 = RegExp(r'[a-fA-F0-9]{32}').firstMatch(clean);
    if (match32 != null) {
      return match32.group(0);
    }

    // 4. Jika teks biasa dengan panjang 8-64 karakter alfanumerik
    if (clean.length >= 8 && clean.length <= 64 && RegExp(r'^[a-zA-Z0-9_-]+$').hasMatch(clean)) {
      return clean;
    }

    return null;
  }

  void _onDetect(BarcodeCapture capture) async {
    if (_isScanned || _isValidating) return;

    final List<Barcode> barcodes = capture.barcodes;
    if (barcodes.isEmpty) return;

    final String? rawValue = barcodes.first.rawValue;
    if (rawValue == null || rawValue.trim().isEmpty) return;

    final String? sessionId = _extractSessionId(rawValue);
    if (sessionId != null && sessionId.isNotEmpty) {
      _processSessionId(sessionId);
    } else {
      _showError('Format Barcode/QR tidak dikenali. Pastikan scan QR resmi dari perawat.');
    }
  }

  Future<void> _processSessionId(String sessionId) async {
    if (_isValidating) return;

    setState(() {
      _isScanned = true;
      _isValidating = true;
    });

    try {
      final url = Uri.parse('${Constants.apiBaseUrl}/sessions/$sessionId');
      final response = await http.get(url).timeout(const Duration(seconds: 8));

      if (response.statusCode == 200) {
        controller.stop();
        int syncInterval = 1;
        int durationMinutes = 3;

        try {
          final serverData = jsonDecode(response.body);
          if (serverData is Map) {
            if (serverData['status'] == 'completed') {
              _showError('Sesi ini sudah selesai / telah ditutup.');
              return;
            }
            syncInterval = serverData['sync_interval'] ?? 1;
            durationMinutes = serverData['duration_minutes'] ?? 3;
          }
        } catch (_) {}

        if (!mounted) return;
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (_) => RecordingScreen(
              sessionId: sessionId,
              syncInterval: syncInterval,
              durationMinutes: durationMinutes,
            ),
          ),
        );
      } else if (response.statusCode == 404) {
        _showError('Sesi "$sessionId" tidak ditemukan di database server.');
      } else if (response.statusCode == 400) {
        _showError('Sesi ini sudah selesai / telah ditutup.');
      } else {
        _showError('Respon server error (${response.statusCode}).');
      }
    } catch (e) {
      // Jika terjadi kendala jaringan (misal timeout), beri opsi tetap lanjut jika ID valid
      _showNetworkFallbackDialog(sessionId);
    } finally {
      if (mounted) {
        setState(() {
          _isValidating = false;
        });
      }
    }
  }

  void _showNetworkFallbackDialog(String sessionId) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF1E293B),
        title: const Text('Koneksi Server Lambat', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
        content: Text(
          'Gagal memverifikasi ke server (${Constants.apiBaseUrl}). Namun ID Sesi "$sessionId" berhasil terbaca.\n\nApakah ingin langsung memulai rekaman EKG sekarang?',
          style: const TextStyle(color: Color(0xFFCBD5E1), fontSize: 13),
        ),
        actions: [
          TextButton(
            onPressed: () {
              Navigator.pop(ctx);
              setState(() => _isScanned = false);
            },
            child: const Text('Scan Ulang', style: TextStyle(color: Color(0xFF94A3B8))),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0D9488)),
            onPressed: () {
              Navigator.pop(ctx);
              controller.stop();
              Navigator.pushReplacement(
                context,
                MaterialPageRoute(
                  builder: (_) => RecordingScreen(
                    sessionId: sessionId,
                    syncInterval: 1,
                    durationMinutes: 5,
                  ),
                ),
              );
            },
            child: const Text('Tetap Lanjut', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }

  void _showError(String msg) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(msg),
        backgroundColor: const Color(0xFFDC2626),
        behavior: SnackBarBehavior.floating,
        duration: const Duration(seconds: 3),
      ),
    );
    Future.delayed(const Duration(seconds: 2), () {
      if (mounted) setState(() => _isScanned = false);
    });
  }

  void _showManualInputDialog() {
    _manualInputController.clear();
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF1E293B),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        title: const Row(
          children: [
            Icon(Icons.keyboard, color: Color(0xFF2DD4BF), size: 24),
            SizedBox(width: 8),
            Text('Input ID Sesi Manual', style: TextStyle(color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Masukkan ID Sesi yang tertera di layar perawat / kartu pasien:',
              style: TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _manualInputController,
              style: const TextStyle(color: Colors.white, fontFamily: 'monospace', fontWeight: FontWeight.bold),
              decoration: InputDecoration(
                hintText: 'Contoh: c78a9b...',
                hintStyle: const TextStyle(color: Color(0xFF64748B)),
                filled: true,
                fillColor: const Color(0xFF0F172A),
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(10), borderSide: BorderSide.none),
                focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(10), borderSide: const BorderSide(color: Color(0xFF0D9488), width: 1.5)),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Batal', style: TextStyle(color: Color(0xFF94A3B8))),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0D9488)),
            onPressed: () {
              final text = _manualInputController.text.trim();
              Navigator.pop(ctx);
              final sid = _extractSessionId(text);
              if (sid != null && sid.isNotEmpty) {
                _processSessionId(sid);
              } else {
                _showError('ID Sesi tidak valid.');
              }
            },
            child: const Text('Gunakan Sesi', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }

  @override
  void dispose() {
    controller.dispose();
    _manualInputController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final lang = Provider.of<LanguageProvider>(context);

    if (_isPermissionChecked && !_hasCameraPermission) {
      return Scaffold(
        backgroundColor: const Color(0xFF0A192F),
        appBar: AppBar(
          title: const Text('Izin Kamera Diperlukan', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
          backgroundColor: const Color(0xFF0A192F),
          iconTheme: const IconThemeData(color: Colors.white),
        ),
        body: Center(
          child: Padding(
            padding: const EdgeInsets.all(24.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Icon(Icons.camera_alt_outlined, size: 64, color: Color(0xFFE2E8F0)),
                const SizedBox(height: 16),
                const Text(
                  'Aplikasi membutuhkan izin kamera untuk memindai QR Code sesi perawat.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.white, fontSize: 14),
                ),
                const SizedBox(height: 24),
                ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFF0D9488),
                    padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                  ),
                  onPressed: () async {
                    await openAppSettings();
                    _checkCameraPermission();
                  },
                  child: const Text('Buka Pengaturan Izin', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
                ),
                const SizedBox(height: 12),
                TextButton.icon(
                  onPressed: _showManualInputDialog,
                  icon: const Icon(Icons.keyboard, color: Color(0xFF2DD4BF)),
                  label: const Text('Input ID Sesi Manual Saja', style: TextStyle(color: Color(0xFF2DD4BF))),
                ),
              ],
            ),
          ),
        ),
      );
    }

    return Scaffold(
      backgroundColor: const Color(0xFF0A192F),
      appBar: AppBar(
        title: const Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Pindai QR Sesi Tele-Holter',
              style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 16),
            ),
            Text(
              'detakita • Verifikasi Pasien',
              style: TextStyle(color: Color(0xFF2DD4BF), fontSize: 10, fontWeight: FontWeight.w600),
            ),
          ],
        ),
        backgroundColor: const Color(0xFF0A192F),
        iconTheme: const IconThemeData(color: Colors.white),
        elevation: 2,
        actions: [
          IconButton(
            icon: const Icon(Icons.flash_on),
            tooltip: 'Senter',
            onPressed: () => controller.toggleTorch(),
          ),
          IconButton(
            icon: const Icon(Icons.flip_camera_ios),
            tooltip: 'Ganti Kamera',
            onPressed: () => controller.switchCamera(),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            flex: 5,
            child: Stack(
              children: [
                MobileScanner(
                  controller: controller,
                  onDetect: _onDetect,
                ),
                Center(
                  child: Container(
                    width: 250,
                    height: 250,
                    decoration: BoxDecoration(
                      border: Border.all(color: const Color(0xFF0D9488), width: 3),
                      borderRadius: BorderRadius.circular(20),
                      boxShadow: [
                        BoxShadow(
                          color: const Color(0xFF0D9488).withOpacity(0.3),
                          blurRadius: 16,
                          spreadRadius: 2,
                        ),
                      ],
                    ),
                  ),
                ),
                if (_isValidating)
                  Container(
                    color: Colors.black.withOpacity(0.7),
                    child: const Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          CircularProgressIndicator(color: Color(0xFF2DD4BF)),
                          SizedBox(height: 16),
                          Text(
                            'Memverifikasi Sesi ke Server...',
                            style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                          )
                        ],
                      ),
                    ),
                  ),
                Align(
                  alignment: Alignment.bottomCenter,
                  child: Container(
                    margin: const EdgeInsets.only(bottom: 20.0),
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                    decoration: BoxDecoration(
                      color: Colors.black.withOpacity(0.65),
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: const Text(
                      'Sejajarkan QR Code di dalam frame medis',
                      style: TextStyle(color: Colors.white, fontSize: 13, fontWeight: FontWeight.w600),
                    ),
                  ),
                )
              ],
            ),
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
            color: const Color(0xFF0A192F),
            child: Column(
              children: [
                const Text(
                  'Arahkan kamera ke QR Code yang dibuat perawat di Dashboard, atau gunakan input manual jika kamera bermasalah.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Color(0xFF94A3B8), fontSize: 11.5, height: 1.3),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  height: 44,
                  child: OutlinedButton.icon(
                    onPressed: _showManualInputDialog,
                    icon: const Icon(Icons.edit_note, size: 20, color: Color(0xFF2DD4BF)),
                    label: const Text(
                      'Input ID Sesi Manual',
                      style: TextStyle(color: Color(0xFF2DD4BF), fontWeight: FontWeight.bold, fontSize: 13),
                    ),
                    style: OutlinedButton.styleFrom(
                      side: const BorderSide(color: Color(0xFF0D9488), width: 1.5),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                      backgroundColor: const Color(0xFF0F172A),
                    ),
                  ),
                ),
              ],
            ),
          )
        ],
      ),
    );
  }
}
