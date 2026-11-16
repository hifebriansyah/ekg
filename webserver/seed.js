const sqlite3 = require('sqlite3').verbose();
const path = require('path');
const dbPath = path.resolve(__dirname, 'ekg_data.db');

const db = new sqlite3.Database(dbPath, (err) => {
    if (err) return console.error(err);
    
    // Insert mock device info
    db.run('INSERT OR IGNORE INTO device_info (device_id, patient_name, notes) VALUES (?, ?, ?)', ['EKG-001', 'John Doe', 'Regular checkup']);
    
    // Generate mock EKG Waveform (simulate a normal sinus rhythm)
    // A simplified P-QRS-T wave simulation
    const generateSinus = () => {
        let wave = [];
        for (let i = 0; i < 100; i++) {
            // baseline noise
            let val = (Math.random() * 0.1) - 0.05;
            
            // P wave
            if (i > 10 && i < 20) val += Math.sin((i - 10) * Math.PI / 10) * 0.3;
            
            // QRS complex
            if (i > 30 && i < 40) {
                if (i < 33) val -= 0.3;      // Q
                else if (i < 36) val += 1.8; // R
                else val -= 0.5;             // S
            }
            
            // T wave
            if (i > 55 && i < 75) val += Math.sin((i - 55) * Math.PI / 20) * 0.4;
            
            wave.push(val);
        }
        return JSON.stringify(wave);
    };

    // Insert mock data
    db.run('INSERT INTO ekg_data (device_id, bpm, ecg_waveform) VALUES (?, ?, ?)', ['EKG-001', 72, generateSinus()], () => {
        console.log('Seed data inserted successfully.');
        db.close();
    });
});
