import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../localization/translations.dart';

class LanguageProvider extends ChangeNotifier {
  String _currentLanguage = 'id';

  LanguageProvider() {
    _loadLanguage();
  }

  String get currentLanguage => _currentLanguage;

  void _loadLanguage() async {
    SharedPreferences prefs = await SharedPreferences.getInstance();
    _currentLanguage = prefs.getString('language') ?? 'id';
    notifyListeners();
  }

  void setLanguage(String lang) async {
    if (_currentLanguage != lang) {
      _currentLanguage = lang;
      SharedPreferences prefs = await SharedPreferences.getInstance();
      await prefs.setString('language', lang);
      notifyListeners();
    }
  }

  void toggleLanguage() {
    setLanguage(_currentLanguage == 'id' ? 'en' : 'id');
  }

  String translate(String key) {
    if (translations[_currentLanguage] != null && translations[_currentLanguage]!.containsKey(key)) {
      return translations[_currentLanguage]![key]!;
    }
    // Fallback to Indonesian if key not found, or just return the key
    return translations['id']?[key] ?? key;
  }
}
