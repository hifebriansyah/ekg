import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/language_provider.dart';
import 'package:http/http.dart' as http;
import '../constants.dart';

class RegisterPatientScreen extends StatefulWidget {
  const RegisterPatientScreen({super.key});

  @override
  State<RegisterPatientScreen> createState() => _RegisterPatientScreenState();
}

class _RegisterPatientScreenState extends State<RegisterPatientScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nikController = TextEditingController();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _dobController = TextEditingController();
  final _historyController = TextEditingController();
  String _gender = 'L';
  bool _isLoading = false;

  Future<void> _handleRegister() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() => _isLoading = true);

    try {
      final response = await http.post(
        Uri.parse('${Constants.apiBaseUrl}/register/patient'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'nik': _nikController.text,
          'name': _nameController.text,
          'email': _emailController.text,
          'password': _passwordController.text,
          'dob': _dobController.text,
          'gender': _gender,
          'medical_history': _historyController.text,
        }),
      );

      if (!mounted) return;

      if (response.statusCode == 201) {
        showDialog(
          context: context,
          barrierDismissible: false,
          builder: (context) => AlertDialog(
            title: const Text('Registrasi Berhasil'),
            content: const Text('Akun Anda telah berhasil dibuat. Silakan tunggu persetujuan dari Perawat sebelum Anda dapat login.'),
            actions: [
              TextButton(
                onPressed: () {
                  Navigator.of(context).pop(); // Close dialog
                  Navigator.of(context).pop(); // Close register screen
                  Navigator.of(context).pop(); // Close role screen (back to login)
                },
                child: const Text('OK'),
              ),
            ],
          ),
        );
      } else {
        final error = jsonDecode(response.body)['error'] ?? 'Registrasi gagal';
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error)));
      }
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error jaringan: $e')));
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final lang = Provider.of<LanguageProvider>(context);
    return Scaffold(
      backgroundColor: const Color(0xFFF1F5F9),
      appBar: AppBar(
        title: const Text('Pendaftaran Pasien Holter', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
        backgroundColor: const Color(0xFF0A192F),
        foregroundColor: Colors.white,
        elevation: 2,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20.0),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: const Color(0xFFE6FFFA),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: const Color(0xFF99F6E4)),
                ),
                child: const Row(
                  children: [
                    Icon(Icons.info_outline, color: Color(0xFF0D9488), size: 20),
                    SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Data identitas ini akan dicantumkan secara resmi pada Rekam Medis & Laporan Hasil Analisis Jantung EKG.',
                        style: TextStyle(fontSize: 11, color: Color(0xFF0F766E), height: 1.3),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: const Color(0xFFE2E8F0)),
                  boxShadow: [
                    BoxShadow(color: Colors.black.withOpacity(0.04), blurRadius: 10, offset: const Offset(0, 4)),
                  ],
                ),
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _buildTextField(_nikController, 'Nomor Induk Kependudukan (NIK 16 Digit)', TextInputType.number, icon: Icons.badge_outlined),
                      const SizedBox(height: 14),
                      _buildTextField(_nameController, 'Nama Lengkap (Sesuai KTP)', TextInputType.name, icon: Icons.person_outline),
                      const SizedBox(height: 14),
                      _buildTextField(_emailController, lang.translate('email_label'), TextInputType.emailAddress, icon: Icons.email_outlined),
                      const SizedBox(height: 14),
                      _buildTextField(_passwordController, lang.translate('password_label'), TextInputType.visiblePassword, obscureText: true, icon: Icons.lock_outline),
                      const SizedBox(height: 14),
                      _buildTextField(_dobController, 'Tanggal Lahir (Contoh: 1985-06-20)', TextInputType.datetime, icon: Icons.calendar_today_outlined),
                      const SizedBox(height: 14),
                      const Text('Jenis Kelamin', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Color(0xFF334155))),
                      const SizedBox(height: 6),
                      DropdownButtonFormField<String>(
                        value: _gender,
                        dropdownColor: Colors.white,
                        style: const TextStyle(color: Color(0xFF0F172A), fontSize: 14),
                        decoration: InputDecoration(
                          filled: true,
                          fillColor: const Color(0xFFF8FAFC),
                          prefixIcon: const Icon(Icons.wc, color: Color(0xFF0D9488), size: 20),
                          contentPadding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFFCBD5E1))),
                          enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFFE2E8F0))),
                        ),
                        items: const [
                          DropdownMenuItem(value: 'L', child: Text('Laki-laki (Male)')),
                          DropdownMenuItem(value: 'P', child: Text('Perempuan (Female)')),
                        ],
                        onChanged: (val) => setState(() => _gender = val!),
                      ),
                      const SizedBox(height: 14),
                      _buildTextField(_historyController, 'Riwayat Penyakit Kardiovaskular (Opsional)', TextInputType.multiline, maxLines: 2, isRequired: false, icon: Icons.history_edu),
                      const SizedBox(height: 22),
                      SizedBox(
                        width: double.infinity,
                        height: 48,
                        child: ElevatedButton(
                          onPressed: _isLoading ? null : _handleRegister,
                          style: ElevatedButton.styleFrom(
                            backgroundColor: const Color(0xFF0D9488),
                            foregroundColor: Colors.white,
                            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                          child: _isLoading
                              ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                              : const Text('Kirim Pendaftaran Resmi', style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold)),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTextField(
    TextEditingController controller,
    String label,
    TextInputType type, {
    bool obscureText = false,
    int maxLines = 1,
    bool isRequired = true,
    IconData? icon,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Color(0xFF334155))),
        const SizedBox(height: 6),
        TextFormField(
          controller: controller,
          obscureText: obscureText,
          keyboardType: type,
          maxLines: maxLines,
          style: const TextStyle(color: Color(0xFF0F172A), fontSize: 14),
          validator: isRequired ? (value) => value!.isEmpty ? 'Wajib diisi' : null : null,
          decoration: InputDecoration(
            filled: true,
            fillColor: const Color(0xFFF8FAFC),
            prefixIcon: icon != null ? Icon(icon, color: const Color(0xFF0D9488), size: 20) : null,
            contentPadding: const EdgeInsets.symmetric(vertical: 12, horizontal: 16),
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFFCBD5E1))),
            enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFFE2E8F0))),
            focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFF0D9488), width: 1.5)),
          ),
        ),
      ],
    );
  }
}
