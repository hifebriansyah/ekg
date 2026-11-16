import React, { useEffect, useState, useRef } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Alert } from 'react-native';
import axios from 'axios';
import { API_BASE_URL } from '../config';
import { BleManager } from 'react-native-ble-plx';
import { decode as atob } from 'base-64';

// Instansiasi BleManager di luar komponen agar tidak berulang
const bleManager = new BleManager();

const SERVICE_UUID = "6E400001-B5A3-F393-E0A9-E50E24DCCA9E";
const CHAR_UUID_TX = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"; // Data EKG dari ESP32
const TARGET_MAC = "B8:F8:62:D9:68:71"; // MAC address target dari screenshot, atau bisa disesuaikan

export default function RecordingScreen({ route, navigation }) {
  const { session_id } = route.params;
  const [samples, setSamples] = useState(0);
  const [timeLeft, setTimeLeft] = useState(180); 
  const [connectionStatus, setConnectionStatus] = useState('Mencari Perangkat BLE...');
  
  const connectedDevice = useRef(null);
  const dataBuffer = useRef([]);
  const timerRef = useRef(null);
  const [isRecording, setIsRecording] = useState(true);

  useEffect(() => {
    // Memulai pemindaian (Scan) perangkat BLE
    scanAndConnect();

    // Timer untuk sisa waktu & pengiriman data periodik
    timerRef.current = setInterval(() => {
      if (!isRecording) return;
      
      setTimeLeft(prev => {
        if (prev <= 1) {
          stopRecording();
          return 0;
        }
        return prev - 1;
      });

      // Jika ada data di buffer, kirim ke server (batch sending)
      if (dataBuffer.current.length > 0) {
        const waveToSend = [...dataBuffer.current];
        dataBuffer.current = []; // Kosongkan buffer setelah dicopy
        
        // Asumsi BPM statis untuk demo atau ambil peak (disini mock 75)
        const mockBpm = 75; 

        axios.post(`${API_BASE_URL}/sessions/${session_id}/data`, {
          bpm: mockBpm,
          ecg_waveform: waveToSend
        }).catch(err => console.log('Gagal mengirim data ke server', err.message));
      }

    }, 1000);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (connectedDevice.current) {
        bleManager.cancelDeviceConnection(connectedDevice.current.id);
      }
    };
  }, [session_id]);

  const scanAndConnect = () => {
    bleManager.startDeviceScan(null, null, (error, device) => {
      if (error) {
        setConnectionStatus(`Error Scan: ${error.message}`);
        return;
      }

      // Filter berdasarkan nama atau Service UUID (detakita-S3 atau CardioGuardian-S3)
      if (device.name === 'detakita-S3' || device.name === 'detakita' || device.name === 'CardioGuardian-S3' || device.id === TARGET_MAC) {
        bleManager.stopDeviceScan();
        setConnectionStatus('Menghubungkan...');
        
        bleManager.connectToDevice(device.id)
          .then(device => {
            connectedDevice.current = device;
            setConnectionStatus('Menemukan Service...');
            return device.discoverAllServicesAndCharacteristics();
          })
          .then(device => {
            setConnectionStatus('Recording Aktif (BLE)');
            // Memulai pemantauan data (monitor)
            device.monitorCharacteristicForService(
              SERVICE_UUID,
              CHAR_UUID_TX,
              (error, characteristic) => {
                if (error) {
                  console.log("Monitor Error:", error.message);
                  return;
                }
                if (characteristic?.value) {
                  const rawString = atob(characteristic.value); // Decode Base64
                  if (rawString.charCodeAt(0) === 0xAA && rawString.charCodeAt(1) === 0x55) {
                    processIncomingBinary(rawString);
                  } else {
                    processIncomingData(rawString);
                  }
                }
              }
            );
          })
          .catch(error => {
            setConnectionStatus(`Gagal terhubung: ${error.message}`);
          });
      }
    });
  };

  const processIncomingData = (str) => {
    // Format dari ESP32: CSV "mV\n" misalnya: "1.234\n0.567\n"
    const lines = str.split('\n');
    let addedCount = 0;
    
    lines.forEach(line => {
      const val = parseFloat(line.trim());
      if (!isNaN(val)) {
        // -99.0f adalah sinyal "Leads Off" dari source code prototipe
        if (val === -99.0) {
          console.log("PERINGATAN: Probe Terlepas!");
        } else {
          dataBuffer.current.push(val);
          addedCount++;
        }
      }
    });

    if (addedCount > 0) {
      setSamples(prev => prev + addedCount);
    }
  };

  const processIncomingBinary = (str) => {
    if (str.length < 4) return;
    const count = str.charCodeAt(3);
    let addedCount = 0;
    for (let i = 0; i < count; i++) {
      const idx = 4 + (i * 2);
      if (idx + 1 < str.length) {
        const low = str.charCodeAt(idx);
        const high = str.charCodeAt(idx + 1);
        let rawInt = (high << 8) | low;
        if (rawInt >= 0x8000) rawInt -= 0x10000;
        if (rawInt === -32768) {
          console.log("PERINGATAN: Probe Terlepas!");
        } else {
          dataBuffer.current.push(rawInt / 1000.0);
          addedCount++;
        }
      }
    }
    if (addedCount > 0) {
      setSamples(prev => prev + addedCount);
    }
  };

  const stopRecording = () => {
    setIsRecording(false);
    if (timerRef.current) clearInterval(timerRef.current);
    if (connectedDevice.current) {
      bleManager.cancelDeviceConnection(connectedDevice.current.id);
    }
    Alert.alert('Selesai', 'Rekaman selesai.', [
      { text: 'OK', onPress: () => navigation.navigate('Dashboard') }
    ]);
  };

  const formatTime = (secs) => {
    const m = Math.floor(secs / 60).toString().padStart(2, '0');
    const s = (secs % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <TouchableOpacity onPress={stopRecording}>
          <Text style={styles.backBtn}>←</Text>
        </TouchableOpacity>
        <Text style={styles.headerTitle}>Recording Data</Text>
        <View style={{ width: 20 }} />
      </View>

      <View style={styles.card}>
        <Text style={styles.micIcon}>🎙️</Text>
        <Text style={styles.statusText}>{connectionStatus}</Text>
        <Text style={styles.infoText}>Total Samples: {samples}</Text>
        <Text style={styles.timeText}>Sisa Waktu: {formatTime(timeLeft)}</Text>
        <Text style={styles.smallText}>Recording ID: {session_id.substring(0,6)}</Text>
      </View>

      <View style={styles.deviceCard}>
        <Text style={styles.deviceTitle}>🔗 Info Device</Text>
        <Text style={styles.deviceInfo}>Target ID: {TARGET_MAC}</Text>
        <Text style={styles.deviceInfo}>QR Code: {"{"}session_id: "{session_id.substring(0,8)}..."{"}"}</Text>
      </View>

      <TouchableOpacity style={styles.stopBtn} onPress={stopRecording}>
        <Text style={styles.stopBtnText}>■ Stop Recording</Text>
      </TouchableOpacity>
      
      <TouchableOpacity onPress={() => navigation.navigate('Dashboard')}>
        <Text style={styles.footerLink}>Kembali ke Dashboard</Text>
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#F8FAFC' },
  header: { backgroundColor: '#12202B', padding: 20, paddingTop: 50, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', borderBottomWidth: 3, borderBottomColor: '#0B7480' },
  backBtn: { color: 'white', fontSize: 24, fontWeight: 'bold' },
  headerTitle: { color: 'white', fontSize: 18, fontWeight: 'bold' },
  card: { backgroundColor: 'white', margin: 20, padding: 28, borderRadius: 16, alignItems: 'center', shadowColor: '#12202B', shadowOpacity: 0.1, shadowRadius: 10, elevation: 4, borderWidth: 1, borderColor: '#E2E8F0' },
  micIcon: { fontSize: 44, marginBottom: 10 },
  statusText: { fontSize: 18, color: '#0B7480', fontWeight: 'bold', marginBottom: 14, textAlign: 'center' },
  infoText: { fontSize: 15, color: '#12202B', marginBottom: 5, fontWeight: '600' },
  timeText: { fontSize: 15, color: '#E07A2F', fontWeight: 'bold', marginBottom: 10 },
  smallText: { fontSize: 12, color: '#94A3B8' },
  deviceCard: { backgroundColor: 'white', marginHorizontal: 20, padding: 18, borderRadius: 12, marginBottom: 20, borderWidth: 1, borderColor: '#E2E8F0' },
  deviceTitle: { fontSize: 15, fontWeight: 'bold', color: '#12202B', marginBottom: 8 },
  deviceInfo: { fontSize: 13, color: '#64748B', marginBottom: 4 },
  stopBtn: { backgroundColor: '#DC2626', marginHorizontal: 20, padding: 15, borderRadius: 10, alignItems: 'center', marginBottom: 18, shadowColor: '#DC2626', shadowOpacity: 0.25, shadowRadius: 8, elevation: 3 },
  stopBtnText: { color: 'white', fontSize: 16, fontWeight: 'bold' },
  footerLink: { textAlign: 'center', color: '#0B7480', fontWeight: 'bold', fontSize: 14 }
});
