with open('lib/screens/dashboard_screen.dart', 'r', encoding='utf-8') as f:
    c = f.read()

# Complex string replacements
c = c.replace("Text('Sesi: ${session['session_id'].toString().substring(0,8)}')",
              "Text('${lang.translate('session')}: ${session['session_id'].toString().substring(0,8)}')")
c = c.replace("Text('Durasi: ${session['duration_minutes']} Menit\\nStatus: ${session['status'].toString().toUpperCase()}')",
              "Text('${lang.translate('duration')}: ${session['duration_minutes']} ${lang.translate('minutes')}\\n${lang.translate('status')} ${session['status'].toString().toUpperCase()}')")
c = c.replace("'Catatan Dokter:\\n${session['doctor_notes']}'",
              "'${lang.translate('doctor_notes')}:\\n${session['doctor_notes']}'")

# Remove const from translated texts
c = c.replace("const Text(\n                        'Selamat Datang,'", "Text(\n                        lang.translate('welcome')")
c = c.replace("const Text('Keluar', style: TextStyle(color: Colors.white))", "Text(lang.translate('logout'), style: const TextStyle(color: Colors.white))")
c = c.replace("const Text(\n                      'Mulai Monitoring'", "Text(\n                      lang.translate('start_monitoring')")
c = c.replace("const Text(\n                      'Scan QR Code untuk memulai pengujian jantung'", "Text(\n                      lang.translate('scan_qr_desc')")
c = c.replace("const Text(\n                        'Ketuk untuk Scan'", "Text(\n                        lang.translate('tap_to_scan')")
c = c.replace("const Text(\n                'Riwayat Pemeriksaan'", "Text(\n                lang.translate('history')")
c = c.replace("const Center(\n                            child: Text('Belum ada riwayat', style: TextStyle(color: Colors.white70)),\n                          )", "Center(\n                            child: Text(lang.translate('no_history'), style: const TextStyle(color: Colors.white70)),\n                          )")

with open('lib/screens/dashboard_screen.dart', 'w', encoding='utf-8') as f:
    f.write(c)
