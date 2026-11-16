const sqlite3 = require('sqlite3');
const db = new sqlite3.Database('ekg_data.db');
db.get("SELECT ai_report FROM sessions WHERE session_id = '2f8c82348f014b2781b421a3d46c7bbc'", (err, row) => {
    console.log(row ? row.ai_report : 'Not found');
});
