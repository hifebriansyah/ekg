const sqlite3 = require('sqlite3').verbose();
const bcrypt = require('bcryptjs');
const path = require('path');
const { v4: uuidv4 } = require('uuid');

const dbPath = path.resolve(__dirname, 'ekg_data.db');
const db = new sqlite3.Database(dbPath, (err) => {
  if (err) {
    console.error('Error opening database', err);
  } else {
    console.log('Connected to SQLite database (Telemedicine Concept).');
    
    // Users Table (Nurse & Patients)
    db.run(`CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      email TEXT UNIQUE,
      password TEXT,
      name TEXT,
      role TEXT -- 'nurse' or 'patient'
    )`, (err) => {
      if (!err) {
        // Add new columns (ignore error if they already exist)
        db.run(`ALTER TABLE users ADD COLUMN nik TEXT`, () => {});
        db.run(`ALTER TABLE users ADD COLUMN dob DATE`, () => {});
        db.run(`ALTER TABLE users ADD COLUMN gender TEXT`, () => {});
        db.run(`ALTER TABLE users ADD COLUMN medical_history TEXT`, () => {});
        db.run(`ALTER TABLE users ADD COLUMN status TEXT DEFAULT 'approved'`, () => {});

        // Create default users from the screenshots
        db.get('SELECT * FROM users WHERE email = ?', ['ns.budi@hospital.com'], (err, row) => {
          if (!row) {
            const salt = bcrypt.genSaltSync(10);
            const hashNurse = bcrypt.hashSync('nurse123', salt);
            db.run('INSERT INTO users (email, password, name, role) VALUES (?, ?, ?, ?)', 
              ['ns.budi@hospital.com', hashNurse, 'Ns. Budi', 'nurse']);
          }
        });
        
        db.get('SELECT * FROM users WHERE email = ?', ['pasien1@email.com'], (err, row) => {
          if (!row) {
            const salt = bcrypt.genSaltSync(10);
            const hashPatient = bcrypt.hashSync('patient123', salt);
            db.run('INSERT INTO users (email, password, name, role) VALUES (?, ?, ?, ?)', 
              ['pasien1@email.com', hashPatient, 'Ahmad Sudrajat', 'patient']);
          }
        });
        
        db.get('SELECT * FROM users WHERE email = ?', ['dr.andi@hospital.com'], (err, row) => {
          if (!row) {
            const salt = bcrypt.genSaltSync(10);
            const hashDoc = bcrypt.hashSync('doctor123', salt);
            db.run('INSERT INTO users (email, password, name, role) VALUES (?, ?, ?, ?)', 
              ['dr.andi@hospital.com', hashDoc, 'dr. Andi Sp.JP', 'doctor']);
          }
        });
        
        db.run(`ALTER TABLE sessions ADD COLUMN doctor_id INTEGER`, () => {});
        db.run(`ALTER TABLE sessions ADD COLUMN doctor_notes TEXT`, () => {});
        db.run(`ALTER TABLE sessions ADD COLUMN ai_status TEXT DEFAULT 'none'`, () => {});
        db.run(`ALTER TABLE sessions ADD COLUMN ai_report TEXT`, () => {});
        db.run(`ALTER TABLE ekg_data ADD COLUMN bpm INTEGER`, () => {});
      }
    });

    // Sessions Table
    db.run(`CREATE TABLE IF NOT EXISTS sessions (
      session_id TEXT PRIMARY KEY,
      patient_id INTEGER,
      nurse_id INTEGER,
      duration_minutes INTEGER,
      valid_hours INTEGER,
      sync_interval INTEGER DEFAULT 1,
      status TEXT DEFAULT 'active', -- 'active' or 'completed'
      doctor_notes TEXT,
      ai_status TEXT DEFAULT 'none',
      ai_report TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (patient_id) REFERENCES users(id),
      FOREIGN KEY (nurse_id) REFERENCES users(id)
    )`);

    // EKG Data Table
    db.run(`CREATE TABLE IF NOT EXISTS ekg_data (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      session_id TEXT,
      bpm INTEGER,
      ecg_waveform TEXT,
      timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (session_id) REFERENCES sessions(session_id)
    )`, () => {
      // Indeks performa tinggi untuk akses cepat data jutaan baris (Holter 24-72 Jam)
      db.run(`CREATE INDEX IF NOT EXISTS idx_ekg_session_id ON ekg_data(session_id, id)`);
      db.run(`CREATE INDEX IF NOT EXISTS idx_ekg_session_time ON ekg_data(session_id, timestamp)`);
    });

    // EKG Events Table
    db.run(`CREATE TABLE IF NOT EXISTS ekg_events (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      session_id TEXT,
      event_type TEXT,
      timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (session_id) REFERENCES sessions(session_id)
    )`);
  }
});

module.exports = {
  db,
  getUserByEmail: (email, callback) => {
    db.get('SELECT * FROM users WHERE email = ?', [email], callback);
  },
  getPatients: (callback) => {
    db.all('SELECT id, name, email, nik, dob, gender, medical_history FROM users WHERE role = "patient" AND status = "approved"', callback);
  },
  getPendingPatients: (callback) => {
    db.all('SELECT id, name, email, nik, dob, gender, medical_history FROM users WHERE role = "patient" AND status = "pending"', callback);
  },
  approvePatient: (id, callback) => {
    db.run('UPDATE users SET status = "approved" WHERE id = ?', [id], callback);
  },
  getDoctors: (callback) => {
    db.all('SELECT id, name, email FROM users WHERE role = "doctor" AND status = "approved"', callback);
  },
  createPatient: (nik, name, email, password, dob, gender, medical_history, callback) => {
    const salt = bcrypt.genSaltSync(10);
    const hash = bcrypt.hashSync(password, salt);
    db.run(
      'INSERT INTO users (nik, name, email, password, dob, gender, medical_history, role, status) VALUES (?, ?, ?, ?, ?, ?, ?, "patient", "approved")',
      [nik, name, email, hash, dob, gender, medical_history],
      function (err) {
        callback(err, this ? this.lastID : null);
      }
    );
  },
  registerPatient: (nik, name, email, password, dob, gender, medical_history, callback) => {
    const salt = bcrypt.genSaltSync(10);
    const hash = bcrypt.hashSync(password, salt);
    db.run(
      'INSERT INTO users (nik, name, email, password, dob, gender, medical_history, role, status) VALUES (?, ?, ?, ?, ?, ?, ?, "patient", "pending")',
      [nik, name, email, hash, dob, gender, medical_history],
      function (err) {
        callback(err, this ? this.lastID : null);
      }
    );
  },
  registerDoctor: (name, email, password, callback) => {
    const salt = bcrypt.genSaltSync(10);
    const hash = bcrypt.hashSync(password, salt);
    db.run(
      'INSERT INTO users (name, email, password, role, status) VALUES (?, ?, ?, "doctor", "pending")',
      [name, email, hash],
      function (err) {
        callback(err, this ? this.lastID : null);
      }
    );
  },
  getPendingDoctors: (callback) => {
    db.all('SELECT id, name, email FROM users WHERE role = "doctor" AND status = "pending"', callback);
  },
  approveDoctor: (id, callback) => {
    db.run('UPDATE users SET status = "approved" WHERE id = ?', [id], callback);
  },
  createSession: (patient_id, nurse_id, doctor_id, duration_minutes, valid_hours, sync_interval, callback) => {
    const session_id = uuidv4().replace(/-/g, '').substring(0, 32);
    db.run(
      'INSERT INTO sessions (session_id, patient_id, nurse_id, doctor_id, duration_minutes, valid_hours, sync_interval) VALUES (?, ?, ?, ?, ?, ?, ?)',
      [session_id, patient_id, nurse_id, doctor_id, duration_minutes, valid_hours, sync_interval],
      function (err) {
        callback(err, session_id);
      }
    );
  },
  getActiveSessions: (role, user_id, callback) => {
    let query = `
      SELECT s.*, p.name as patient_name, n.name as nurse_name, d.name as doctor_name 
      FROM sessions s
      JOIN users p ON s.patient_id = p.id
      JOIN users n ON s.nurse_id = n.id
      LEFT JOIN users d ON s.doctor_id = d.id
      WHERE s.status = 'active'
    `;
    const params = [];
    if (role === 'doctor') {
      query += ` AND (s.doctor_id = ? OR s.doctor_id IS NULL)`;
      params.push(user_id);
    }
    query += ` ORDER BY s.created_at DESC`;
    db.all(query, params, callback);
  },
  getCompletedSessions: (role, user_id, callback) => {
    let query = `
      SELECT s.*, p.name as patient_name, n.name as nurse_name, d.name as doctor_name 
      FROM sessions s
      JOIN users p ON s.patient_id = p.id
      JOIN users n ON s.nurse_id = n.id
      LEFT JOIN users d ON s.doctor_id = d.id
      WHERE s.status = 'completed'
    `;
    const params = [];
    if (role === 'doctor') {
      query += ` AND (s.doctor_id = ? OR s.doctor_id IS NULL)`;
      params.push(user_id);
    }
    query += ` ORDER BY s.created_at DESC`;
    db.all(query, params, callback);
  },
  getPatientSessions: (patient_id, callback) => {
    db.all(`
      SELECT s.*, n.name as nurse_name 
      FROM sessions s
      JOIN users n ON s.nurse_id = n.id
      WHERE s.patient_id = ?
      ORDER BY s.created_at DESC
    `, [patient_id], callback);
  },
  getSessionById: (session_id, callback) => {
    db.get(`
      SELECT s.*, p.name as patient_name, d.name as doctor_name
      FROM sessions s
      JOIN users p ON s.patient_id = p.id
      LEFT JOIN users d ON s.doctor_id = d.id
      WHERE s.session_id = ?
    `, [session_id], callback);
  },
  insertData: (session_id, bpm, ecg_waveform, callback) => {
    const waveformStr = Array.isArray(ecg_waveform) ? JSON.stringify(ecg_waveform) : ecg_waveform;
    db.run(
      'INSERT INTO ekg_data (session_id, bpm, ecg_waveform) VALUES (?, ?, ?)',
      [session_id, bpm, waveformStr],
      function (err) {
        callback(err, this ? this.lastID : null);
      }
    );
  },
  getHistoryData: (session_id, after_id = 0, limit = 100, callback) => {
    db.all(
      'SELECT * FROM ekg_data WHERE session_id = ? AND id > ? ORDER BY id ASC LIMIT ?',
      [session_id, after_id, limit],
      (err, rows) => {
        if (rows) {
          rows.forEach(row => {
            try { row.ecg_waveform = JSON.parse(row.ecg_waveform); } catch(e) {}
          });
          callback(err, rows);
        } else {
          callback(err, []);
        }
      }
    );
  },
  getSessionStats: (session_id, callback) => {
    db.get(`
      SELECT COUNT(*) as total_rows, MIN(timestamp) as start_time, MAX(timestamp) as end_time,
             MIN(bpm) as min_bpm, MAX(bpm) as max_bpm, ROUND(AVG(bpm), 1) as avg_bpm
      FROM ekg_data
      WHERE session_id = ?
    `, [session_id], callback);
  },
  getSessionTrend: (session_id, callback) => {
    db.all(`
      SELECT id, bpm, timestamp
      FROM ekg_data
      WHERE session_id = ?
      ORDER BY id ASC
    `, [session_id], callback);
  },
  getSessionChunk: (session_id, offset = 0, limit = 6, callback) => {
    db.all(`
      SELECT id, bpm, ecg_waveform, timestamp
      FROM ekg_data
      WHERE session_id = ?
      ORDER BY id ASC
      LIMIT ? OFFSET ?
    `, [session_id, limit, offset], (err, rows) => {
      if (rows) {
        rows.forEach(row => {
          try { row.ecg_waveform = JSON.parse(row.ecg_waveform); } catch(e) {}
        });
        callback(err, rows);
      } else {
        callback(err, []);
      }
    });
  },
  getLatestSessionData: (session_id, limit = 6, callback) => {
    db.all(`
      SELECT id, bpm, ecg_waveform, timestamp
      FROM ekg_data
      WHERE session_id = ?
      ORDER BY id DESC
      LIMIT ?
    `, [session_id, limit], (err, rows) => {
      if (rows) {
        rows.forEach(row => {
          try { row.ecg_waveform = JSON.parse(row.ecg_waveform); } catch(e) {}
        });
        callback(err, rows.reverse());
      } else {
        callback(err, []);
      }
    });
  },
  getAllSessionData: (session_id, callback) => {
    db.all('SELECT timestamp, bpm, ecg_waveform FROM ekg_data WHERE session_id = ? ORDER BY id ASC', [session_id], callback);
  },
  completeSession: (session_id, callback) => {
    db.run(
      'UPDATE sessions SET status = "completed" WHERE session_id = ?',
      [session_id],
      callback
    );
  },
  updateSessionNotes: (session_id, notes, callback) => {
    db.run(
      'UPDATE sessions SET doctor_notes = ? WHERE session_id = ?',
      [notes, session_id],
      callback
    );
  },
  logEvent: (session_id, event_type, callback) => {
    db.run(
      'INSERT INTO ekg_events (session_id, event_type) VALUES (?, ?)',
      [session_id, event_type],
      callback
    );
  },
  getSessionEvents: (session_id, callback) => {
    db.all('SELECT * FROM ekg_events WHERE session_id = ? ORDER BY timestamp DESC', [session_id], callback);
  },
  updateAiStatus: (session_id, status, callback) => {
    db.run(
      'UPDATE sessions SET ai_status = ? WHERE session_id = ?',
      [status, session_id],
      callback
    );
  },
  saveAiReport: (session_id, report_json, callback) => {
    db.run(
      'UPDATE sessions SET ai_report = ? WHERE session_id = ?',
      [report_json, session_id],
      callback
    );
  },
  completeAiSession: (session_id, callback) => {
    db.run(
      'UPDATE sessions SET ai_status = "completed" WHERE session_id = ?',
      [session_id],
      callback
    );
  },
  
  resetStuckSessions: (callback) => {
    db.run(`UPDATE sessions SET ai_status = 'none' WHERE ai_status = 'processing'`, callback);
  }
};
