import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import * as SecureStore from 'expo-secure-store';

export default function DashboardScreen({ navigation, setToken }) {
  const [userName, setUserName] = useState('');

  useEffect(() => {
    SecureStore.getItemAsync('userName').then(name => {
      setUserName(name || 'Pasien');
    });
  }, []);

  const handleLogout = async () => {
    await SecureStore.deleteItemAsync('userToken');
    await SecureStore.deleteItemAsync('userName');
    setToken(null);
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <View>
          <Text style={styles.greeting}>Selamat Datang,</Text>
          <Text style={styles.name}>{userName}</Text>
        </View>
        <TouchableOpacity style={styles.logoutBtn} onPress={handleLogout}>
          <Text style={styles.logoutText}>Keluar</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.mainCard}>
        <View style={styles.heartIcon}>
          <Text style={styles.heartText}>🤍</Text>
        </View>
        <Text style={styles.cardTitle}>Mulai Monitoring</Text>
        <Text style={styles.cardDesc}>Scan QR Code untuk memulai pengujian jantung</Text>
        <TouchableOpacity 
          style={styles.scanBtn}
          onPress={() => navigation.navigate('Scanner')}
        >
          <Text style={styles.scanBtnText}>📷 Ketuk untuk Scan</Text>
        </TouchableOpacity>
      </View>

      <Text style={styles.sectionTitle}>Aksi Cepat</Text>
      <View style={styles.quickActions}>
        <View style={styles.actionCard}>
          <View style={[styles.actionIcon, { backgroundColor: '#ef4444' }]}><Text>⏱️</Text></View>
          <Text style={styles.actionTitle}>Riwayat</Text>
          <Text style={styles.actionDesc}>Lihat data lama</Text>
        </View>
        <View style={styles.actionCard}>
          <View style={[styles.actionIcon, { backgroundColor: '#3b82f6' }]}><Text>ℹ️</Text></View>
          <Text style={styles.actionTitle}>Bantuan</Text>
          <Text style={styles.actionDesc}>Panduan app</Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#12202B', // detakita Dark Navy
    padding: 20,
    paddingTop: 50,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 25,
  },
  greeting: {
    color: '#3BD6C6',
    fontSize: 14,
    fontWeight: '600',
  },
  name: {
    color: 'white',
    fontSize: 24,
    fontWeight: 'bold',
  },
  logoutBtn: {
    backgroundColor: 'rgba(255,255,255,0.12)',
    paddingVertical: 8,
    paddingHorizontal: 14,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.2)',
  },
  logoutText: {
    color: '#FCA5A5',
    fontWeight: '600',
    fontSize: 13,
  },
  mainCard: {
    backgroundColor: 'white',
    borderRadius: 20,
    padding: 28,
    alignItems: 'center',
    marginBottom: 25,
    borderTopWidth: 4,
    borderTopColor: '#0B7480',
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 10,
    elevation: 4,
  },
  heartIcon: {
    backgroundColor: '#12202B',
    width: 76,
    height: 76,
    borderRadius: 38,
    borderWidth: 3,
    borderColor: '#E07A2F',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 16,
  },
  heartText: { fontSize: 36 },
  cardTitle: {
    fontSize: 21,
    fontWeight: '800',
    color: '#12202B',
    marginBottom: 8,
  },
  cardDesc: {
    color: '#64748B',
    textAlign: 'center',
    marginBottom: 20,
    fontSize: 13.5,
    lineHeight: 19,
  },
  scanBtn: {
    backgroundColor: '#0B7480',
    paddingVertical: 13,
    paddingHorizontal: 28,
    borderRadius: 25,
    borderWidth: 1.5,
    borderColor: '#3BD6C6',
  },
  scanBtnText: {
    color: 'white',
    fontWeight: 'bold',
    fontSize: 15,
  },
  sectionTitle: {
    color: 'white',
    fontSize: 17,
    fontWeight: 'bold',
    marginBottom: 14,
  },
  quickActions: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  actionCard: {
    backgroundColor: '#1A2E3B',
    width: '48%',
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.1)',
  },
  actionIcon: {
    width: 38,
    height: 38,
    borderRadius: 10,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 10,
  },
  actionTitle: {
    fontWeight: 'bold',
    color: 'white',
    fontSize: 14,
  },
  actionDesc: {
    fontSize: 12,
    color: '#94A3B8',
  }
});
