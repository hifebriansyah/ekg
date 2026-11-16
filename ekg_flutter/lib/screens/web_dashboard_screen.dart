import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../providers/language_provider.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../constants.dart';
import 'login_screen.dart';

class WebDashboardScreen extends StatefulWidget {
  const WebDashboardScreen({super.key});

  @override
  State<WebDashboardScreen> createState() => _WebDashboardScreenState();
}

class _WebDashboardScreenState extends State<WebDashboardScreen> {
  late final WebViewController _controller;
  bool _isLoading = true;
  String _userName = 'Pengguna';
  String _userRole = 'doctor';

  @override
  void initState() {
    super.initState();
    _loadUserData();
    
    // Konfigurasi WebViewController
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0x00000000))
      ..setNavigationDelegate(
        NavigationDelegate(
          onProgress: (int progress) {},
          onPageStarted: (String url) {
            setState(() { _isLoading = true; });
          },
          onPageFinished: (String url) {
            setState(() { _isLoading = false; });
          },
          onWebResourceError: (WebResourceError error) {},
        ),
      );
      
    _initWebViewWithCookie();
  }

  Future<void> _initWebViewWithCookie() async {
    final prefs = await SharedPreferences.getInstance();
    final token = prefs.getString('userToken');
    
    if (token != null && token.isNotEmpty) {
      final cookieManager = WebViewCookieManager();
      final uri = Uri.parse(Constants.apiBaseUrl.replaceAll('/api', ''));
      await cookieManager.setCookie(
        WebViewCookie(
          name: 'token',
          value: token,
          domain: uri.host,
          path: '/',
        ),
      );
    }
    
    // Set parameters in URL so web knows it's from app and add timestamp to BUST WebView cache permanently
    final timestamp = DateTime.now().millisecondsSinceEpoch;
    _controller.loadRequest(Uri.parse('${Constants.apiBaseUrl.replaceAll('/api', '')}/?fromApp=true&cb=$timestamp'));
  }

  Future<void> _loadUserData() async {
    final prefs = await SharedPreferences.getInstance();
    setState(() {
      _userName = prefs.getString('userName') ?? 'Pengguna';
      _userRole = prefs.getString('userRole') ?? 'doctor';
    });
  }


  Future<void> _handleLogout() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.clear();
    if (!mounted) return;
    Navigator.pushReplacement(
      context,
      MaterialPageRoute(builder: (_) => const LoginScreen()),
    );
  }

  @override
  Widget build(BuildContext context) {
    final lang = Provider.of<LanguageProvider>(context);
    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              _userRole == 'doctor' ? 'Portal Dokter DPJP' : 'Portal Perawat Jantung',
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const Text(
              'detakita • Sistem Holter EKG Cerdas',
              style: TextStyle(fontSize: 10, color: Color(0xFF2DD4BF), fontWeight: FontWeight.w600),
            ),
          ],
        ),
        backgroundColor: const Color(0xFF0A192F),
        foregroundColor: Colors.white,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () {
              _controller.reload();
            },
            tooltip: 'Muat Ulang',
          ),
          IconButton(
            icon: const Icon(Icons.logout, color: Color(0xFFFCA5A5)),
            onPressed: _handleLogout,
            tooltip: lang.translate('logout'),
          ),
        ],
      ),
      body: SafeArea(
        child: Stack(
          children: [
            WebViewWidget(controller: _controller),
            if (_isLoading)
              const Center(
                child: CircularProgressIndicator(color: Color(0xFF0D9488)),
              ),
          ],
        ),
      ),
    );
  }
}
