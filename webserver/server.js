const express = require('express');
const cors = require('cors');
const bodyParser = require('body-parser');
const jwt = require('jsonwebtoken');
const cookieParser = require('cookie-parser');
const path = require('path');
const bcrypt = require('bcryptjs');
const db = require('./database');

process.on('uncaughtException', (err) => {
  console.error('[UNCAUGHT_EXCEPTION]', err);
});
process.on('unhandledRejection', (reason, promise) => {
  console.error('[UNHANDLED_REJECTION]', reason);
});

const app = express();
const PORT = process.env.PORT || 5001;
const JWT_SECRET = 'HOLTER_EKG_SECRET_KEY';

// In-memory states for Real-Time Analysis
const realtimeBuffers = {};
const realtimeAlerts = {};

app.use(cors());
app.use(bodyParser.json({ limit: '50mb' }));
app.use(bodyParser.urlencoded({ limit: '50mb', extended: true }));

// Gracefully handle malformed JSON payload without crashing server
app.use((err, req, res, next) => {
  if (err instanceof SyntaxError && (err.status === 400 || err.statusCode === 400) && 'body' in err) {
    return res.status(400).json({ error: 'Invalid JSON payload' });
  }
  next(err);
});

// Support /ekg subpath prefix (biocope.id/ekg/)
app.use((req, res, next) => {
  if (req.url.startsWith('/ekg/')) {
    req.url = req.url.slice(4);
  } else if (req.url === '/ekg') {
    req.url = '/';
  }
  next();
});

app.use(cookieParser());
const staticOptions = {
  setHeaders: (res, filePath) => {
    if (filePath.endsWith('.js') || filePath.endsWith('.html') || filePath.endsWith('.css')) {
      res.setHeader('Cache-Control', 'no-cache, no-store, must-revalidate');
      res.setHeader('Pragma', 'no-cache');
      res.setHeader('Expires', '0');
    }
  }
};
app.use(express.static(path.join(__dirname, 'public'), staticOptions));
app.use('/ekg', express.static(path.join(__dirname, 'public'), staticOptions));

// Auth Middleware
function authenticateToken(req, res, next) {
  const token = req.cookies.token || (req.headers.authorization && req.headers.authorization.split(' ')[1]);
  if (!token) return res.status(401).json({ error: 'Unauthorized' });

  jwt.verify(token, JWT_SECRET, (err, user) => {
    if (err) return res.status(403).json({ error: 'Forbidden' });
    req.user = user;
    next();
  });
}

// Authentication Routes
app.post('/api/login', (req, res) => {
  const { email, password } = req.body;
  db.getUserByEmail(email, (err, user) => {
    if (err || !user) return res.status(401).json({ error: 'Invalid email or password' });

    const validPassword = bcrypt.compareSync(password, user.password);
    if (!validPassword) return res.status(401).json({ error: 'Invalid email or password' });

    if ((user.role === 'patient' || user.role === 'doctor') && user.status === 'pending') {
      return res.status(403).json({ error: 'Akun Anda masih menunggu persetujuan perawat.' });
    }

    const token = jwt.sign({ id: user.id, email: user.email, name: user.name, role: user.role }, JWT_SECRET, { expiresIn: '24h' });
    res.cookie('token', token, { httpOnly: true, maxAge: 24 * 60 * 60 * 1000, path: '/', sameSite: 'lax' });
    res.json({ message: 'Login successful', role: user.role, name: user.name, token: token });
  });
});

app.post('/api/logout', (req, res) => {
  res.clearCookie('token', { path: '/' });
  res.json({ message: 'Logged out' });
});

app.get('/api/me', authenticateToken, (req, res) => {
  res.json({ id: req.user.id, email: req.user.email, name: req.user.name, role: req.user.role });
});

// Nurse Dashboard Routes
app.get('/api/patients', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  db.getPatients((err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

app.get('/api/doctors', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  db.getDoctors((err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

app.post('/api/register/patient', (req, res) => {
  const { nik, name, email, password, dob, gender, medical_history } = req.body;
  if (!nik || !name || !email || !password || !dob || !gender) {
    return res.status(400).json({ error: 'All fields are required' });
  }
  db.registerPatient(nik, name, email, password, dob, gender, medical_history, (err, id) => {
    if (err) return res.status(500).json({ error: 'Failed to register patient.' });
    res.status(201).json({ message: 'Registrasi berhasil, menunggu persetujuan', id });
  });
});

app.post('/api/register/doctor', (req, res) => {
  const { name, email, password } = req.body;
  if (!name || !email || !password) {
    return res.status(400).json({ error: 'All fields are required' });
  }
  db.registerDoctor(name, email, password, (err, id) => {
    if (err) return res.status(500).json({ error: 'Failed to register doctor.' });
    res.status(201).json({ message: 'Registrasi berhasil', id });
  });
});

app.get('/api/patients/pending', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  db.getPendingPatients((err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

app.post('/api/patients/:id/approve', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  const { id } = req.params;
  db.approvePatient(id, (err) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json({ message: 'Patient approved successfully' });
  });
});

app.get('/api/doctors/pending', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  db.getPendingDoctors((err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

app.post('/api/doctors/:id/approve', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  const { id } = req.params;
  db.approveDoctor(id, (err) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json({ message: 'Doctor approved successfully' });
  });
});

app.post('/api/sessions', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse') return res.status(403).json({ error: 'Forbidden' });
  const { patient_id, doctor_id, duration_minutes, valid_hours, sync_interval } = req.body;
  const interval = sync_interval ? parseInt(sync_interval) : 1;
  
  db.createSession(patient_id, req.user.id, doctor_id, duration_minutes, valid_hours, interval, (err, session_id) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.status(201).json({ message: 'Session created', session_id });
  });
});

app.get('/api/sessions', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse' && req.user.role !== 'doctor') return res.status(403).json({ error: 'Forbidden' });
  db.getActiveSessions(req.user.role, req.user.id, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

app.get('/api/sessions/completed', authenticateToken, (req, res) => {
  if (req.user.role !== 'nurse' && req.user.role !== 'doctor') return res.status(403).json({ error: 'Forbidden' });
  db.getCompletedSessions(req.user.role, req.user.id, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

// Mobile App / Patient Routes
app.get('/api/patients/sessions', authenticateToken, (req, res) => {
  if (req.user.role !== 'patient') return res.status(403).json({ error: 'Forbidden' });
  db.getPatientSessions(req.user.id, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});
app.get('/api/sessions/:session_id', (req, res) => {
  const { session_id } = req.params;
  db.getSessionById(session_id, (err, session) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    if (!session) return res.status(404).json({ error: 'Session not found' });
    const isStaffOrWeb = req.headers.authorization || (req.cookies && req.cookies.token) || req.query.include_completed === 'true';
    if (!isStaffOrWeb && session.status === 'completed') {
      return res.status(400).json({ error: 'Session already completed', status: 'completed' });
    }
    res.json(session);
  });
});

app.post('/api/sessions/:session_id/ai-analyze', (req, res) => {
  const { session_id } = req.params;
  
  db.updateAiStatus(session_id, 'processing', async (err) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    
    // Trigger Python di Background
    try {
      fetch('http://127.0.0.1:5003/process_background', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id })
      }).then(res => {
          if (!res.ok) {
              console.error("Python menolak request:", res.status);
              db.updateAiStatus(session_id, 'error', () => {
                  db.saveAiReport(session_id, JSON.stringify({ error_message: "API Python (AI) tidak merespons. Status: " + res.status + ". Model mungkin gagal dimuat atau server AI mati." }), () => {});
              });
          }
      }).catch(e => {
          console.error("Gagal trigger Python:", e);
          db.updateAiStatus(session_id, 'error', () => {
              db.saveAiReport(session_id, JSON.stringify({ error_message: "Gagal terhubung ke Mesin AI Python. Pastikan PM2 ai-engine sedang berjalan." }), () => {});
          });
      });
    } catch (e) {}
    
    res.json({ message: 'Proses analisis AI sedang berjalan di latar belakang.' });
  });
});

app.post('/api/sessions/:session_id/ai-webhook', (req, res) => {
  const { session_id } = req.params;
  const reportData = req.body;
  
  if (reportData.reset) {
      db.updateAiStatus(session_id, 'none', () => res.json({ message: 'reset' }));
      return;
  }
  
  if (reportData.error) {
      db.updateAiStatus(session_id, 'error', () => {
          db.saveAiReport(session_id, JSON.stringify({ error_message: reportData.error }), () => res.json({ message: 'error saved' }));
      });
      return;
  }
  
  db.saveAiReport(session_id, JSON.stringify(reportData), (err) => {
    if (err) return res.status(500).json({ error: 'Database error' });
    
    db.completeAiSession(session_id, (err) => {
        if (err) return res.status(500).json({ error: 'Database error' });
        res.json({ message: 'Laporan AI berhasil disimpan' });
    });
  });
});

app.get('/api/sessions/:session_id/ai-status', (req, res) => {
  const { session_id } = req.params;
  db.getSessionById(session_id, (err, session) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    if (!session) return res.status(404).json({ error: 'Session not found' });
    
    let report = null;
    if (session.ai_report) {
        try { report = JSON.parse(session.ai_report); } catch(e) {}
        if (report) {
            // Gabungkan data pasien ke dalam report
            report.patient_name = session.patient_name;
            report.session_id = session.session_id;
            report.record_date = new Date(session.created_at + 'Z').toLocaleString('en-GB', { day: '2-digit', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' });
            report.predicted_at = new Date().toLocaleString('en-GB', { day: '2-digit', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' });
        }
    }
    
    res.json({
        ai_status: session.ai_status,
        ai_report: report,
        raw_report: session.ai_report
    });
  });
});

app.post('/api/sessions/:session_id/complete', (req, res) => {
  const { session_id } = req.params;
  db.completeSession(session_id, (err) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    
    // Otomatis picu analisis AI di background begitu rekaman ditutup
    try {
      fetch('http://127.0.0.1:5003/process_background', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id })
      }).catch(e => console.error("Auto-trigger AI error:", e));
    } catch(e) {}

    res.json({ message: 'Session completed successfully' });
  });
});

app.post('/api/sessions/:session_id/notes', authenticateToken, (req, res) => {
  if (req.user.role !== 'doctor') return res.status(403).json({ error: 'Forbidden. Only doctors can add notes.' });
  const { session_id } = req.params;
  const { notes } = req.body;
  
  if (!notes) return res.status(400).json({ error: 'Notes are required' });
  
  db.updateSessionNotes(session_id, notes, (err) => {
    if (err) return res.status(500).json({ error: 'Server error while saving notes' });
    res.json({ message: 'Notes saved successfully' });
  });
});

app.post('/api/sessions/:session_id/events', (req, res) => {
  const { session_id } = req.params;
  const { event_type } = req.body;
  db.logEvent(session_id, event_type, (err) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json({ message: 'Event logged successfully' });
  });
});

app.get('/api/sessions/:session_id/events', (req, res) => {
  const { session_id } = req.params;
  db.getSessionEvents(session_id, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});


app.post('/api/sessions/:session_id/data', (req, res) => {
  const { session_id } = req.params;
  const { bpm, ecg_waveform } = req.body;
  
  db.insertData(session_id, bpm, ecg_waveform, (err, id) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    
    // -- Real-Time Sliding Buffer Logic --
    if (!realtimeBuffers[session_id]) realtimeBuffers[session_id] = [];
    
    let waveformArray = [];
    if (typeof ecg_waveform === 'string') {
        try { waveformArray = JSON.parse(ecg_waveform); } catch(e) { waveformArray = ecg_waveform.split(',').map(Number); }
    } else if (Array.isArray(ecg_waveform)) {
        waveformArray = ecg_waveform;
    }
    
    realtimeBuffers[session_id] = realtimeBuffers[session_id].concat(waveformArray);
    
    // Jika buffer sudah terkumpul 2500 poin (10 detik pada 250Hz)
    if (realtimeBuffers[session_id].length >= 2500) {
        // Ambil 10 detik terakhir (2500 poin)
        const signal_10s = realtimeBuffers[session_id].slice(-2500);
        
        // Sisakan 1250 poin terakhir untuk overlap (5 detik)
        realtimeBuffers[session_id] = realtimeBuffers[session_id].slice(-1250);
        
        // Kirim ke Python ML Engine secara asinkron (tidak memblokir request Flutter)
        const http = require('http');
        const postData = JSON.stringify({ signal: signal_10s });
        const options = {
            hostname: '127.0.0.1',
            port: 5003,
            path: '/predict_realtime',
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Content-Length': Buffer.byteLength(postData)
            }
        };

        const pyReq = http.request(options, (pyRes) => {
            let data = '';
            pyRes.on('data', (chunk) => data += chunk);
            pyRes.on('end', () => {
                try {
                    const parsed = JSON.parse(data);
                    if (parsed.is_af) {
                        const msg = `⚠️ AFib Terdeteksi secara Real-Time! (Keyakinan: ${(parsed.confidence * 100).toFixed(1)}%)`;
                        
                        if (!realtimeAlerts[session_id]) realtimeAlerts[session_id] = [];
                        realtimeAlerts[session_id].push({
                            timestamp: Date.now(),
                            confidence: parsed.confidence,
                            message: msg
                        });
                        
                        // Simpan log event secara persisten
                        db.logEvent(session_id, msg, () => {});
                    }
                } catch(e) {}
            });
        });
        
        pyReq.on('error', (e) => {
            // Abaikan error jika Python mati, biarkan alat tetap jalan
        });
        
        pyReq.write(postData);
        pyReq.end();
    }
    
    res.status(201).json({ message: 'Data saved successfully', id });
  });
});

app.get('/api/sessions/:session_id/realtime-status', (req, res) => {
    const { session_id } = req.params;
    const alerts = realtimeAlerts[session_id] || [];
    // Hapus alert setelah dibaca (agar tidak muncul terus menerus jika tidak ada kejadian baru)
    realtimeAlerts[session_id] = [];
    res.json({ alerts });
});

app.get('/api/sessions/:session_id/data', (req, res) => {
  const { session_id } = req.params;
  const limit = req.query.limit ? Math.min(parseInt(req.query.limit), 500) : 100;
  const after_id = req.query.after_id ? parseInt(req.query.after_id) : 0;
  
  db.getHistoryData(session_id, after_id, limit, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    res.json(rows);
  });
});

// --- NEW HIGH-PERFORMANCE HOLTER ENDPOINTS (24-72 Jam Tanpa Lag) ---
app.get('/api/sessions/:session_id/stats', (req, res) => {
  const { session_id } = req.params;
  db.getSessionById(session_id, (err, session) => {
    if (err || !session) return res.status(404).json({ error: 'Session not found' });
    db.getSessionStats(session_id, (err2, stats) => {
      if (err2 || !stats) return res.status(500).json({ error: 'Failed to get stats' });
      
      const total_rows = stats.total_rows || 0;
      // 1 baris payload dari aplikasi mobile berisi 1.250 sampel (5 detik pada 250Hz)
      const estimated_total_sec = Math.round(total_rows * 5);
      const total_minutes = Math.max(1, Math.round(estimated_total_sec / 60));
      
      let ai_report = null;
      try { if (session.ai_report) ai_report = JSON.parse(session.ai_report); } catch(e) {}

      res.json({
        session_id,
        status: session.status,
        duration_minutes_setting: session.duration_minutes,
        total_rows,
        total_minutes,
        estimated_total_sec,
        start_time: stats.start_time,
        end_time: stats.end_time,
        min_bpm: stats.min_bpm || 60,
        max_bpm: stats.max_bpm || 80,
        avg_bpm: stats.avg_bpm || 70,
        ai_status: session.ai_status,
        ai_report
      });
    });
  });
});

app.get('/api/sessions/:session_id/trend', (req, res) => {
  const { session_id } = req.params;
  db.getSessionTrend(session_id, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    if (!rows || rows.length === 0) return res.json([]);
    
    // Downsampling cerdas untuk tampilan makro garis tren (maksimal 1000 titik)
    const step = Math.max(1, Math.ceil(rows.length / 800));
    const trendData = [];
    for (let i = 0; i < rows.length; i += step) {
      trendData.push({
        index: i,
        row_id: rows[i].id,
        bpm: rows[i].bpm || 70,
        timestamp: rows[i].timestamp,
        minute: Math.floor((i * 5) / 60)
      });
    }
    res.json(trendData);
  });
});

app.get('/api/sessions/:session_id/chunk', (req, res) => {
  const { session_id } = req.params;
  // 1 baris = 5 detik (1.250 sampel), 1 menit = 12 baris (60 detik = 15.000 sampel)
  const ROWS_PER_MIN = 12;
  const limit = req.query.limit ? Math.min(parseInt(req.query.limit), 60) : ROWS_PER_MIN;
  let offset = req.query.offset ? parseInt(req.query.offset) : 0;
  
  if (req.query.minute !== undefined) {
    const min = parseInt(req.query.minute) || 0;
    offset = min * ROWS_PER_MIN;
  }
  
  db.getSessionChunk(session_id, offset, limit, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    
    let combinedWaveform = [];
    let avgBpm = 75;
    let bpmList = [];
    let startTime = '';
    let endTime = '';
    
    if (rows && rows.length > 0) {
      startTime = rows[0].timestamp;
      endTime = rows[rows.length - 1].timestamp;
      rows.forEach(r => {
        if (Array.isArray(r.ecg_waveform)) {
          combinedWaveform = combinedWaveform.concat(r.ecg_waveform);
        }
        if (r.bpm) bpmList.push(r.bpm);
      });
      if (bpmList.length > 0) {
        avgBpm = Math.round(bpmList.reduce((a, b) => a + b, 0) / bpmList.length);
      }
    }
    
    res.json({
      offset,
      limit,
      rows_count: rows ? rows.length : 0,
      total_samples: combinedWaveform.length,
      bpm: avgBpm,
      start_time: startTime,
      end_time: endTime,
      waveform: combinedWaveform
    });
  });
});

app.get('/api/sessions/:session_id/latest', (req, res) => {
  const { session_id } = req.params;
  // Ambil 3-6 baris terakhir (30-60 detik) untuk rolling buffer live monitor
  const limit = req.query.limit ? Math.min(parseInt(req.query.limit), 12) : 6;
  
  db.getLatestSessionData(session_id, limit, (err, rows) => {
    if (err) return res.status(500).json({ error: 'Server error' });
    
    let combinedWaveform = [];
    let latestBpm = 75;
    if (rows && rows.length > 0) {
      latestBpm = rows[rows.length - 1].bpm || 75;
      rows.forEach(r => {
        if (Array.isArray(r.ecg_waveform)) {
          combinedWaveform = combinedWaveform.concat(r.ecg_waveform);
        }
      });
    }
    
    res.json({
      rows_count: rows ? rows.length : 0,
      latest_bpm: latestBpm,
      total_samples: combinedWaveform.length,
      waveform: combinedWaveform
    });
  });
});

app.get('/api/sessions/:session_id/export-csv', (req, res) => {
  const { session_id } = req.params;
  db.getAllSessionData(session_id, (err, rows) => {
    if (err) return res.status(500).send('Database error');
    if (!rows || rows.length === 0) return res.status(404).send('No data found for session');
    
    res.setHeader('Content-Type', 'text/csv');
    res.setHeader('Content-Disposition', `attachment; filename="ekg_telemetry_${session_id.substring(0,8)}.csv"`);
    
    res.write('timestamp,seq,bpm,ecg_mV\n');
    let seq = 1;
    rows.forEach(r => {
      let wave = [];
      try {
        wave = typeof r.ecg_waveform === 'string' ? JSON.parse(r.ecg_waveform) : r.ecg_waveform;
      } catch(e) {}
      if (Array.isArray(wave)) {
        wave.forEach(mv => {
          res.write(`${r.timestamp},${seq++},${r.bpm || 60},${mv}\n`);
        });
      }
    });
    res.end();
  });
});

app.listen(PORT, '0.0.0.0', () => {
    console.log(`Webserver berjalan di http://0.0.0.0:${PORT}`);
    
    // Auto-healing: Reset semua sesi yang nyangkut di status 'processing' saat server restart
    db.resetStuckSessions((err) => {
        if (!err) console.log("Auto-healing: Sesi yang nyangkut telah di-reset.");
    });
});
