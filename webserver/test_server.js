const express = require('express');
const app = express();
app.use(express.json());
app.post('/test', (req, res) => {
    console.log("RECEIVED BODY:", req.body);
    console.log("RAW HEADERS:", req.headers);
    res.send("OK");
});
app.listen(5009, () => console.log("Test server running on 5009"));
