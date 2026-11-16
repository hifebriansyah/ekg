class Constants {
  // Production Domain (biocope.id)
  static const String apiBaseUrl = 'https://biocope.id/ekg/api';
  // Fallback Domain (Server SR650):
  // static const String apiBaseUrl = 'https://ekg.mabell09.my.id/api';

  // BLE UUID Constants (Dari Source Code Prototipe S3)
  static const String bleServiceUuid = "6E400001-B5A3-F393-E0A9-E50E24DCCA9E";
  static const String bleCharTxUuid = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"; // Data ke HP
  static const String bleCharRxUuid = "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"; // Data dari HP

  static const String targetMacAddress = "B8:F8:62:D9:68:71"; 
  static const String targetDeviceName = "CardioGuardian-S3";
}
