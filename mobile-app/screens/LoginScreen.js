import React, { useState } from 'react';
import { View, Text, TextInput, TouchableOpacity, StyleSheet, ActivityIndicator } from 'react-native';
import axios from 'axios';
import * as SecureStore from 'expo-secure-store';
import { API_BASE_URL } from '../config';

export default function LoginScreen({ setToken }) {
  const [email, setEmail] = useState('pasien1@email.com');
  const [password, setPassword] = useState('patient123');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleLogin = async () => {
    setLoading(true);
    setError('');
    try {
      const response = await axios.post(`${API_BASE_URL}/login`, {
        email,
        password
      });
      
      // Simulate token saving
      await SecureStore.setItemAsync('userToken', 'dummy_token');
      await SecureStore.setItemAsync('userName', response.data.name || 'Ahmad Sudrajat');
      setToken('dummy_token');
    } catch (err) {
      setError('Login gagal. Periksa email atau password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.iconContainer}>
        <Text style={styles.iconText}>❤️</Text>
      </View>
      <Text style={styles.brandBadge}>🇮🇩 PATEN TERDAFTAR DJKI</Text>
      <Text style={styles.title}>detakita</Text>
      <Text style={styles.subtitle}>"Detak jantung, terekam utuh."</Text>

      <View style={styles.formContainer}>
        <TextInput
          style={styles.input}
          placeholder="Email Pasien"
          placeholderTextColor="#94a3b8"
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
        />
        <TextInput
          style={styles.input}
          placeholder="Password"
          placeholderTextColor="#94a3b8"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
        />
        
        {error ? <Text style={styles.errorText}>{error}</Text> : null}

        <TouchableOpacity style={styles.loginBtn} onPress={handleLogin} disabled={loading}>
          {loading ? <ActivityIndicator color="#0B7480" /> : <Text style={styles.loginText}>Masuk ke Akun Pasien</Text>}
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#12202B', // detakita Dark Navy
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  iconContainer: {
    backgroundColor: 'rgba(11, 116, 128, 0.25)',
    borderWidth: 2,
    borderColor: '#3BD6C6',
    padding: 16,
    borderRadius: 50,
    marginBottom: 12,
  },
  iconText: {
    fontSize: 36,
  },
  brandBadge: {
    fontSize: 10,
    fontWeight: '800',
    color: '#3BD6C6',
    letterSpacing: 1,
    marginBottom: 4,
  },
  title: {
    fontSize: 34,
    fontWeight: '800',
    color: 'white',
    letterSpacing: -0.5,
  },
  subtitle: {
    fontSize: 13,
    color: '#E07A2F',
    fontWeight: '600',
    marginBottom: 35,
  },
  formContainer: {
    width: '100%',
    backgroundColor: '#1A2E3B',
    padding: 22,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: 'rgba(59, 214, 198, 0.25)',
  },
  input: {
    backgroundColor: '#12202B',
    color: 'white',
    padding: 14,
    borderRadius: 10,
    marginBottom: 14,
    fontSize: 15,
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.1)',
  },
  loginBtn: {
    backgroundColor: '#0B7480',
    padding: 15,
    borderRadius: 10,
    alignItems: 'center',
    marginTop: 8,
    borderWidth: 1,
    borderColor: '#3BD6C6',
  },
  loginText: {
    color: 'white',
    fontSize: 16,
    fontWeight: '700',
  },
  errorText: {
    color: '#FCA5A5',
    marginBottom: 10,
    textAlign: 'center',
    fontSize: 13,
  }
});
