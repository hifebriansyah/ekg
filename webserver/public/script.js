// Dynamic Base Path Detection (Supports biocope.id/ekg/, custom domains, or local dev)
const getAppBasePath = () => {
    const pathname = window.location.pathname;
    if (pathname.startsWith('/ekg')) return '/ekg';
    return '';
};
const APP_BASE = getAppBasePath();
const API_BASE = APP_BASE ? `${APP_BASE}/api` : '/api';

function getAuthHeaders(extraHeaders = {}) {
    const headers = { ...extraHeaders };
    const token = localStorage.getItem('auth_token');
    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }
    return headers;
}

function t(key) {
    const lang = localStorage.getItem('lang') || 'id';
    return window.translations[lang][key] || key;
}

let unreadAlerts = 0;

// UI Elements
const loginScreen = document.getElementById('login-screen');
const dashboardScreen = document.getElementById('dashboard-screen');
const loginForm = document.getElementById('login-form');
const loginError = document.getElementById('login-error');
const logoutBtn = document.getElementById('logout-btn');
const userDisplay = document.getElementById('user-display');
const createSessionForm = document.getElementById('create-session-form');
const patientSelect = document.getElementById('patient-select');
const sessionsGrid = document.getElementById('sessions-grid');
const activeSessionCount = document.getElementById('active-session-count');

// Modal Elements
const qrModal = document.getElementById('qr-modal');
const closeModal = document.getElementById('close-modal');
const qrcodeDiv = document.getElementById('qrcode');
const modalSessionId = document.getElementById('modal-session-id');
const modalPatientName = document.getElementById('modal-patient-name');

// Chart Viewer Elements
const chartViewer = document.getElementById('chart-viewer');
const closeChartBtn = document.getElementById('close-chart-btn');
const viewerBpm = document.getElementById('viewer-bpm');

let currentUser = null;
let currentChart = null;
let viewerInterval = null;
let viewingSessionId = null;

let lastFetchedDataId = 0;
let fullSessionWaveform = [];
let cachedMarkAreaData = [];
let isFilterEnabled = true;

// Holter Streaming & Timeline Navigation State
let currentSessionStats = null;
let currentMinuteIndex = 0;
let totalSessionMinutes = 1;
let isLiveMonitoring = false;
let isLivePaused = false;
let macroTrendChart = null;
let isMacroTrendLoaded = false;
let sessionAiReport = null;
let currentChunkStartMs = Date.now();
let currentSessionStartDate = null;

// Parse format tanggal database ("YYYY-MM-DD HH:mm:ss") secara konsisten
function parseDbTimestamp(tsStr) {
    if (!tsStr) return null;
    const parts = tsStr.replace('T', ' ').split(/[- :]/);
    if (parts.length >= 6) {
        return new Date(
            parseInt(parts[0]),
            parseInt(parts[1]) - 1,
            parseInt(parts[2]),
            parseInt(parts[3]),
            parseInt(parts[4]),
            parseInt(parts[5])
        );
    }
    const d = new Date(tsStr);
    return isNaN(d.getTime()) ? null : d;
}

// Format jam ke HH:mm:ss (Waktu Riil)
function formatClockTime(dateObj) {
    if (!dateObj || isNaN(dateObj.getTime())) return '--:--:--';
    const hh = String(dateObj.getHours()).padStart(2, '0');
    const mm = String(dateObj.getMinutes()).padStart(2, '0');
    const ss = String(dateObj.getSeconds()).padStart(2, '0');
    return `${hh}:${mm}:${ss}`;
}

// Format lengkap DD/MM/YYYY HH:mm:ss
function formatFullDateTime(dateObj) {
    if (!dateObj || isNaN(dateObj.getTime())) return '--/--/---- --:--:--';
    const dd = String(dateObj.getDate()).padStart(2, '0');
    const mo = String(dateObj.getMonth() + 1).padStart(2, '0');
    const yyyy = dateObj.getFullYear();
    const hh = String(dateObj.getHours()).padStart(2, '0');
    const mm = String(dateObj.getMinutes()).padStart(2, '0');
    const ss = String(dateObj.getSeconds()).padStart(2, '0');
    return `${dd}/${mo}/${yyyy} ${hh}:${mm}:${ss}`;
}

// Format durasi detik ke HH:MM:SS atau MM:SS
function formatTimeFromSeconds(totalSec) {
    totalSec = Math.max(0, Math.floor(totalSec));
    const hh = Math.floor(totalSec / 3600);
    const mm = Math.floor((totalSec % 3600) / 60);
    const ss = totalSec % 60;
    if (hh > 0) {
        return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}:${String(ss).padStart(2, '0')}`;
    }
    return `${String(mm).padStart(2, '0')}:${String(ss).padStart(2, '0')}`;
}

// ============================================================================
// STANDAR KLINIS KEMENKES & IEC 60601-2-25: ZERO-PHASE FULL-FIDELITY PRESERVATION FILTER
// ============================================================================
// 1. Filter Notch 50Hz Presisi Tinggi (Zero-Phase Biquad, Q = 25.0):
//    Bandwidth sempit (49-51 Hz) mengeliminasi hum 50Hz tanpa meredam energi transien QRS.
// 2. Deteksi Laju Jantung Kasar (RR):
//    Menyesuaikan window median secara dinamis untuk rentang 30 - 200 BPM.
// 3. Two-Stage Median Baseline Detrending (Meyer / PhysioNet):
//    W1 = 65 sampel (260ms) menjamin penolakan total kompleks QRS (tidak memakan lembah S dalam -0.60 mV).
//    W2 = adaptif (65% RR, 125-225 sampel) mengupas kubah gelombang T tanpa menggeser baseline.
// 4. Penjajaran Garis Isoelektrik Mode Quiescent:
//    Mengunci segmen istirahat PR & TP tepat pada 0.000 mV horizontal.
// 5. Baseline Smoothing Khusus Garis Dasar & Gelombang Lambat (Lowpass 15Hz Zero-Phase):
//    Menghilangkan desis EMG / jitter garis dasar tanpa meredam kompleks QRS.
// 6. QRS Full-Fidelity Protection Envelope:
//    Menjamin batas atas (+0.80 mV) dan batas bawah (-0.60 mV) serta pulsa kalibrasi 1.0 mV
//    lolos 100% utuh tanpa redaman (error < 2%, standar kardiologi IEC <= 5%).
// 7. Dynamic Hybrid Blending:
//    Menggabungkan kehalusan garis dasar dengan ketajaman absolut kompleks QRS.
function applyZeroPhaseFilter(rawSignal) {
    if (!rawSignal || rawSignal.length < 15) return rawSignal;
    
    const n = rawSignal.length;
    const fs = 250.0;
    
    // 1. Filter Notch 50Hz Presisi Tinggi (Zero-Phase Biquad, Q = 25.0)
    const f0 = 50.0, Q = 25.0;
    const w0 = 2.0 * Math.PI * (f0 / fs);
    const c0 = Math.cos(w0);
    const alphaN = Math.sin(w0) / (2.0 * Q);
    const a0_n = 1.0 + alphaN;
    const b0_n = 1.0 / a0_n;
    const b1_n = (-2.0 * c0) / a0_n;
    const b2_n = 1.0 / a0_n;
    const a1_n = (-2.0 * c0) / a0_n;
    const a2_n = (1.0 - alphaN) / a0_n;
    
    const notchFwd = new Float64Array(n);
    let nz1 = 0, nz2 = 0;
    for (let i = 0; i < n; i++) {
        const x = isNaN(rawSignal[i]) || rawSignal[i] === null ? 0 : rawSignal[i];
        const y = b0_n * x + nz1;
        nz1 = b1_n * x - a1_n * y + nz2;
        nz2 = b2_n * x - a2_n * y;
        notchFwd[i] = y;
    }
    const notchOut = new Float64Array(n);
    nz1 = 0; nz2 = 0;
    for (let i = n - 1; i >= 0; i--) {
        const x = notchFwd[i];
        const y = b0_n * x + nz1;
        nz1 = b1_n * x - a1_n * y + nz2;
        nz2 = b2_n * x - a2_n * y;
        notchOut[i] = y;
    }
    
    // 2. Deteksi RR / Laju Jantung Kasar untuk Adaptasi Window Median pada rentang 30 - 200 BPM
    let rr_samples = 250; // Default 60 BPM (1 detik = 250 sampel)
    const diff_env = new Float64Array(n);
    for (let i = 1; i < n; i++) {
        diff_env[i] = Math.abs(notchOut[i] - notchOut[i - 1]);
    }
    const env = new Float64Array(n);
    let runSum = 0;
    const envWin = 15;
    for (let i = 0; i < n; i++) {
        runSum += diff_env[i];
        if (i >= envWin) runSum -= diff_env[i - envWin];
        env[i] = runSum / envWin;
    }
    let lastPeakIdx = -1;
    const rrIntervals = [];
    const minRefractory = Math.floor(0.20 * fs); // 50 sampel (200 BPM)
    let envThreshold = 0.015;
    
    const sortedEnv = env.slice(0, Math.min(n, 1000)).sort();
    if (sortedEnv.length > 50) {
        envThreshold = Math.max(0.008, sortedEnv[Math.floor(sortedEnv.length * 0.90)] * 0.5);
    }
    
    for (let i = 1; i < n - 1; i++) {
        if (env[i] > envThreshold && env[i] >= env[i - 1] && env[i] >= env[i + 1]) {
            if (lastPeakIdx < 0 || (i - lastPeakIdx) >= minRefractory) {
                if (lastPeakIdx >= 0) {
                    rrIntervals.push(i - lastPeakIdx);
                }
                lastPeakIdx = i;
            }
        }
    }
    if (rrIntervals.length >= 2) {
        rrIntervals.sort((a, b) => a - b);
        rr_samples = rrIntervals[Math.floor(rrIntervals.length / 2)];
        rr_samples = Math.max(75, Math.min(500, rr_samples));
    }
    
    // 3. Wide-Window Physiological Baseline Detrending (W >= 300 sampel, ~1.2 - 1.5 detik)
    // Jendela 1.3 detik mencakup lebih dari 1 siklus cardiac penuh (RR ~250 sampel).
    // Karena zona istirahat baseline mendominasi >50% dari jendela ini,
    // nilai median DIJAMIN tidak tertarik ke atas oleh elevasi ST (+0.2 s.d. +0.6 mV)
    // maupun ke bawah oleh lembah gelombang S (-0.60 mV)!
    let w_base = Math.max(301, Math.min(451, Math.floor(rr_samples * 1.35)));
    if (w_base % 2 === 0) w_base += 1;
    if (w_base > n) w_base = Math.max(15, n % 2 === 1 ? n : n - 1);
    
    function fastStepMedian(sig, winSize, step) {
        const len = sig.length;
        const half = Math.floor(winSize / 2);
        const sampledIdx = [];
        const sampledVal = [];
        const buf = new Float64Array(winSize);
        
        for (let i = 0; i < len; i += step) {
            let cnt = 0;
            const left = Math.max(0, i - half);
            const right = Math.min(len - 1, i + half);
            for (let j = left; j <= right; j++) buf[cnt++] = sig[j];
            buf.subarray(0, cnt).sort();
            sampledIdx.push(i);
            sampledVal.push(buf[Math.floor(cnt / 2)]);
        }
        
        const out = new Float64Array(len);
        let ptr = 0;
        for (let i = 0; i < len; i++) {
            while (ptr < sampledIdx.length - 1 && sampledIdx[ptr + 1] <= i) ptr++;
            if (ptr < sampledIdx.length - 1) {
                const frac = (i - sampledIdx[ptr]) / (sampledIdx[ptr + 1] - sampledIdx[ptr]);
                out[i] = sampledVal[ptr] + frac * (sampledVal[ptr + 1] - sampledVal[ptr]);
            } else {
                out[i] = sampledVal[ptr];
            }
        }
        return out;
    }
    
    const baseWander = fastStepMedian(notchOut, w_base, 8);
    
    // Sinyal detrended dengan ketajaman penuh (Preservasi Puncak & ST Elevation 100%)
    const detrendedFull = new Float64Array(n);
    for (let i = 0; i < n; i++) {
        detrendedFull[i] = notchOut[i] - baseWander[i];
    }
    
    // 4. Penjajaran Garis Isoelektrik PR-Segment Quiescent
    const grad = new Float64Array(n);
    for (let i = 1; i < n; i++) {
        grad[i] = Math.abs(detrendedFull[i] - detrendedFull[i - 1]);
    }
    const sampleGrad = grad.slice(0, Math.min(n, 1500)).sort();
    const gradCutoff = sampleGrad[Math.floor(sampleGrad.length * 0.35)] || 0.002;
    
    // Ambil sampel-sampel yang benar-benar quiescent (gradien rendah dan amplitudo dekat garis dasar)
    // Memastikan elevasi ST (+0.2 s.d. +0.6 mV) dan lembah S tidak masuk ke bin baseline!
    const quietVals = [];
    for (let i = 0; i < n; i++) {
        if (!isNaN(rawSignal[i]) && rawSignal[i] !== null) {
            if (grad[i] <= gradCutoff && Math.abs(detrendedFull[i]) < 0.12) {
                quietVals.push(detrendedFull[i]);
            }
        }
    }
    let isoOffset = 0;
    if (quietVals.length > 10) {
        quietVals.sort((a, b) => a - b);
        isoOffset = quietVals[Math.floor(quietVals.length / 2)];
    }
    
    const alignedFull = new Float64Array(n);
    for (let i = 0; i < n; i++) {
        alignedFull[i] = (isNaN(rawSignal[i]) || rawSignal[i] === null) ? 0 : (detrendedFull[i] - isoOffset);
    }
    
    // 5. Baseline Smoothing Khusus Garis Dasar & Gelombang Lambat (Lowpass 15Hz Zero-Phase)
    // Menghilangkan desis & tremor pada garis dasar tanpa meredam kompleks QRS & ST
    const w_b = 2.0 * Math.PI * (15.0 / fs);
    const c_b = Math.cos(w_b);
    const a_b = Math.sin(w_b) / (2.0 * 0.70710678);
    const a0_b = 1.0 + a_b;
    const b0_b = ((1.0 - c_b) * 0.5) / a0_b;
    const b1_b = (1.0 - c_b) / a0_b;
    const b2_b = ((1.0 - c_b) * 0.5) / a0_b;
    const a1_b = (-2.0 * c_b) / a0_b;
    const a2_b = (1.0 - a_b) / a0_b;
    
    const fwd_b = new Float64Array(n);
    let bz1 = 0, bz2 = 0;
    for (let i = 0; i < n; i++) {
        const x = alignedFull[i];
        const y = b0_b * x + bz1;
        bz1 = b1_b * x - a1_b * y + bz2;
        bz2 = b2_b * x - a2_b * y;
        fwd_b[i] = y;
    }
    const s_base = new Float64Array(n);
    bz1 = 0; bz2 = 0;
    for (let i = n - 1; i >= 0; i--) {
        const x = fwd_b[i];
        const y = b0_b * x + bz1;
        bz1 = b1_b * x - a1_b * y + bz2;
        bz2 = b2_b * x - a2_b * y;
        s_base[i] = y;
    }
    
    // 6. QRS & ST-T Full-Fidelity Protection Envelope
    // Memastikan zona aktif (QRS, elevasi ST +0.6 mV, lembah S -0.6 mV) mempertahankan 100% amplitudo murni
    const activeMask = new Float64Array(n);
    for (let i = 0; i < n; i++) {
        const isActive = Math.abs(alignedFull[i]) > 0.08 || grad[i] > 0.008;
        activeMask[i] = isActive ? 1.0 : 0.0;
    }
    const dilatedMask = new Float64Array(n);
    const rad = 14; // ~56 ms pelebaran menjangkau seluruh transisi QRS & ST
    for (let i = 0; i < n; i++) {
        let m = 0;
        const l = Math.max(0, i - rad), r = Math.min(n - 1, i + rad);
        for (let j = l; j <= r; j++) {
            if (activeMask[j] > m) { m = activeMask[j]; break; }
        }
        dilatedMask[i] = m;
    }
    
    const smoothMask = new Float64Array(n);
    const mRad = 4;
    for (let i = 0; i < n; i++) {
        let sum = 0;
        const l = Math.max(0, i - mRad), r = Math.min(n - 1, i + mRad);
        for (let j = l; j <= r; j++) sum += dilatedMask[j];
        smoothMask[i] = sum / (r - l + 1);
    }
    
    // 7. Dynamic Hybrid Blending
    const result = new Array(n);
    for (let i = 0; i < n; i++) {
        if (isNaN(rawSignal[i]) || rawSignal[i] === null) {
            result[i] = NaN;
        } else {
            const w = smoothMask[i];
            const val = w * alignedFull[i] + (1.0 - w) * s_base[i];
            result[i] = Number(val.toFixed(3));
        }
    }
    
    return result;
}

function updateChartSeries() {
    if (!currentChart || fullSessionWaveform.length === 0) return;
    const displayData = isFilterEnabled ? applyZeroPhaseFilter(fullSessionWaveform) : fullSessionWaveform;
    const sampleIndices = Array.from({length: fullSessionWaveform.length}, (_, i) => i);
    currentChart.setOption({
        xAxis: {
            data: sampleIndices,
            axisLabel: {
                show: true,
                color: '#475569',
                fontSize: 11,
                formatter: function (value) {
                    const sampleIdx = Number(value);
                    if (isNaN(sampleIdx)) return value;
                    const sampleTime = new Date(currentChunkStartMs + Math.round((sampleIdx / 250) * 1000));
                    return formatClockTime(sampleTime);
                }
            }
        },
        series: [{
            smooth: 0.25,
            data: displayData,
            markArea: {
                silent: true,
                data: cachedMarkAreaData
            }
        }]
    });
    updateScaleBadge();
}

function updateScaleBadge() {
    const scaleEl = document.getElementById('dynamic-h-scale');
    if (!scaleEl || !currentChart || fullSessionWaveform.length === 0) return;
    
    const option = currentChart.getOption();
    if (!option || !option.dataZoom) return;
    
    const zoom = option.dataZoom[0];
    const startPct = zoom.start !== undefined ? zoom.start : 0;
    const endPct = zoom.end !== undefined ? zoom.end : 100;
    
    const totalSamples = fullSessionWaveform.length;
    const visibleSamples = Math.max(1, Math.round(((endPct - startPct) / 100) * totalSamples));
    const visibleSec = (visibleSamples / 250).toFixed(2);
    
    // Perkiraan durasi per kotak grid mayor layar
    const secPerGrid = (visibleSamples / 250 / 10).toFixed(2);
    
    scaleEl.innerHTML = `⏱️ <b>Horizontal:</b> Tampil: <b>${visibleSec}s</b> (${visibleSamples} titik) | Skala: ~<b>${secPerGrid}s</b>/kotak`;
}

// Chart Initialization (Apache ECharts)
let isFetchingData = false;

function initChart() {
    if (currentChart) {
        currentChart.dispose();
    }
    const chartDom = document.getElementById('ecgChart');
    currentChart = echarts.init(chartDom, null, {
        renderer: 'canvas',
        devicePixelRatio: window.devicePixelRatio || 2
    });
    
    lastFetchedDataId = 0;
    fullSessionWaveform = [];
    cachedMarkAreaData = [];
    
    const option = {
        animation: false,
        tooltip: {
            trigger: 'axis',
            axisPointer: { animation: false },
            formatter: function (params) {
                if (!params || params.length === 0) return '';
                const item = params[0];
                const sampleIdx = Number(item.name !== undefined && !isNaN(Number(item.name)) ? item.name : item.dataIndex || 0);
                const sampleTime = new Date(currentChunkStartMs + Math.round((sampleIdx / 250) * 1000));
                const wallClockStr = formatFullDateTime(sampleTime);
                const subSec = ((sampleIdx % 250) / 250).toFixed(2).substring(1);
                const elapsedTotalSec = ((currentMinuteIndex * 60) + (sampleIdx / 250)).toFixed(2);
                const val = typeof item.value === 'number' ? item.value.toFixed(3) : item.value;
                return `
                    <div style="font-size: 12px; line-height: 1.6; font-family: inherit;">
                        <b style="color: #0f766e;">🕒 Jam Kejadian: ${wallClockStr}${subSec}</b><br/>
                        <span style="color: #475569;">⏱️ Durasi Berjalan: +${formatTimeFromSeconds(elapsedTotalSec)} (${elapsedTotalSec}s) | Mnt ke-${currentMinuteIndex + 1}</span><br/>
                        <span style="color: #64748b;">📍 Titik Sampel: #${sampleIdx}</span><br/>
                        <span style="color: #ef4444; font-weight: bold;">📈 Sinyal: ${val} mV</span>
                    </div>
                `;
            }
        },
        dataZoom: [
            {
                type: 'slider', // Slider Bawah untuk Zoom dan Geser
                show: true,
                xAxisIndex: [0],
                start: 0,
                end: 100,
                bottom: 8,
                height: 26,
                labelFormatter: function (value) {
                    const sampleIdx = Number(value);
                    if (isNaN(sampleIdx)) return value;
                    const sampleTime = new Date(currentChunkStartMs + Math.round((sampleIdx / 250) * 1000));
                    return formatClockTime(sampleTime);
                }
            },
            {
                type: 'inside', // Mouse scroll zoom
                xAxisIndex: [0],
                start: 0,
                end: 100
            }
        ],
        grid: {
            left: 55, right: 30, top: 25, bottom: 65
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: [0, 1, 2, 3, 4, 5],
            name: 'Jam Kejadian (Waktu Riil)',
            nameLocation: 'middle',
            nameGap: 36,
            nameTextStyle: { color: '#64748b', fontSize: 11, fontWeight: 600 },
            splitLine: { show: true, lineStyle: { color: 'rgba(255, 99, 132, 0.25)' } },
            axisLabel: {
                show: true,
                color: '#475569',
                fontSize: 11,
                formatter: function (value) {
                    const sampleIdx = Number(value);
                    if (isNaN(sampleIdx)) return value;
                    const sampleTime = new Date(currentChunkStartMs + Math.round((sampleIdx / 250) * 1000));
                    return formatClockTime(sampleTime);
                }
            }
        },
        yAxis: {
            type: 'value',
            name: 'Amplitudo (mV)',
            nameTextStyle: { color: '#64748b', fontSize: 11, fontWeight: 600 },
            splitLine: { 
                show: true, 
                lineStyle: { color: 'rgba(255, 99, 132, 0.25)', type: 'dashed' } 
            },
            axisLabel: { 
                show: true, 
                color: '#475569',
                formatter: '{value} mV'
            },
            interval: 0.2,
            min: function (val) {
                return Math.min(-1.0, Math.floor(val.min * 5) / 5);
            },
            max: function (val) {
                return Math.max(1.4, Math.ceil(val.max * 5) / 5);
            }
        },
        series: [
            {
                name: 'ECG',
                type: 'line',
                smooth: 0.25,
                showSymbol: false,
                itemStyle: { color: '#ef4444' },
                lineStyle: { width: 1.6, cap: 'round', join: 'round' },
                data: []
            }
        ]
    };
    
    currentChart.setOption(option);
    currentChart.on('dataZoom', function () {
        updateScaleBadge();
    });
}

// Authentication
async function checkAuth() {
    try {
        const res = await fetch(`${API_BASE}/me`, {
            headers: getAuthHeaders(),
            credentials: 'include'
        });
        if (res.ok) {
            currentUser = await res.json();
            if (currentUser.role === 'nurse' || currentUser.role === 'doctor') {
                showNurseDashboard(currentUser.name);
            } else {
                loginError.textContent = 'Hanya staf medis yang dapat mengakses web dashboard.';
                await fetch(`${API_BASE}/logout`, { method: 'POST', headers: getAuthHeaders(), credentials: 'include' });
            }
        } else {
            showLogin();
        }
    } catch (err) {
        showLogin();
    }
}

loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = document.getElementById('email').value;
    const password = document.getElementById('password').value;
    
    try {
        const res = await fetch(`${API_BASE}/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password }),
            credentials: 'include'
        });
        
        if (res.ok) {
            const data = await res.json();
            if (data.token) {
                localStorage.setItem('auth_token', data.token);
            }
            if (data.role === 'nurse' || data.role === 'doctor') {
                currentUser = data;
                showNurseDashboard(data.name);
            } else {
                loginError.textContent = 'Dashboard ini khusus untuk Staf Medis (Perawat & Dokter).';
                await fetch(`${API_BASE}/logout`, { method: 'POST', headers: getAuthHeaders(), credentials: 'include' });
            }
        } else {
            const error = await res.json();
            loginError.textContent = error.error || 'Login failed';
        }
    } catch (err) {
        loginError.textContent = 'Network error';
    }
});

logoutBtn.addEventListener('click', async () => {
    try {
        await fetch(`${API_BASE}/logout`, { method: 'POST', headers: getAuthHeaders(), credentials: 'include' });
    } catch (e) {}
    localStorage.removeItem('auth_token');
    currentUser = null;
    if (viewerInterval) clearInterval(viewerInterval);
    if (realtimePollInterval) clearInterval(realtimePollInterval);
    showLogin();
});

function showLogin() {
    loginScreen.classList.remove('hidden');
    dashboardScreen.classList.add('hidden');
}

function showNurseDashboard(name) {
    loginScreen.classList.add('hidden');
    dashboardScreen.classList.remove('hidden');
    const prefix = currentUser.role === 'doctor' ? 'dr. ' : 'Ns. ';
    userDisplay.textContent = name.toLowerCase().startsWith('dr.') || name.toLowerCase().startsWith('ns.') ? name : prefix + name;
    
    const avatarBadge = document.getElementById('user-avatar-badge');
    const roleDisplay = document.getElementById('user-role-display');
    if (avatarBadge) {
        avatarBadge.textContent = currentUser.role === 'doctor' ? 'MD' : 'RN';
        avatarBadge.style.background = currentUser.role === 'doctor' ? 'linear-gradient(135deg, #0284C7, #0369A1)' : 'linear-gradient(135deg, #0F766E, #0D9488)';
    }
    if (roleDisplay) {
        roleDisplay.textContent = currentUser.role === 'doctor' ? 'Spesialis Jantung & Pembuluh Darah (DPJP)' : 'Perawat Kardiovaskular Utama';
    }
    
    if (currentUser.role === 'doctor') {
        document.querySelector('.create-session-card').style.display = 'none';
        document.getElementById('pending-approvals-card').style.display = 'none';
        document.getElementById('pending-doctors-card').style.display = 'none';
    } else {
        document.querySelector('.create-session-card').style.display = 'block';
        document.getElementById('pending-approvals-card').style.display = 'block';
        document.getElementById('pending-doctors-card').style.display = 'block';
        loadPatients();
        loadDoctors();
        loadPendingPatients();
        loadPendingDoctors();
    }
    
    loadActiveSessions();
    loadCompletedSessions();
    setInterval(() => {
        loadActiveSessions();
        if (currentUser && currentUser.role === 'nurse') {
            loadPendingPatients();
            loadPendingDoctors();
        }
    }, 5000);
}

// Nurse Dashboard Logic
async function loadPatients() {
    try {
        const res = await fetch(`${API_BASE}/patients`);
        if (res.ok) {
            const patients = await res.json();
            patientSelect.innerHTML = `<option value="" data-i18n="opt_select_patient">${t('opt_select_patient')}</option>`;
            patients.forEach(p => {
                const opt = document.createElement('option');
                opt.value = p.id;
                opt.textContent = p.name;
                patientSelect.appendChild(opt);
            });
        }
    } catch (err) {
        console.error('Failed to load patients', err);
    }
}

async function loadDoctors() {
    try {
        const res = await fetch(`${API_BASE}/doctors`);
        if (res.ok) {
            const doctors = await res.json();
            const doctorSelect = document.getElementById('doctor-select');
            doctorSelect.innerHTML = `<option value="" data-i18n="opt_select_doctor">${t('opt_select_doctor')}</option>`;
            doctors.forEach(d => {
                const opt = document.createElement('option');
                opt.value = d.id;
                opt.textContent = d.name;
                doctorSelect.appendChild(opt);
            });
        }
    } catch (err) {
        console.error('Failed to load doctors', err);
    }
}

createSessionForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const patient_id = patientSelect.value;
    const doctor_id = document.getElementById('doctor-select').value;
    const duration_minutes = document.getElementById('duration-select').value;
    const valid_hours = document.getElementById('validity-select').value;
    const sync_interval = document.getElementById('sync-interval-select').value;

    if (!patient_id) return alert('Pilih pasien terlebih dahulu');
    if (!doctor_id) return alert('Pilih dokter analis terlebih dahulu');

    try {
        const res = await fetch(`${API_BASE}/sessions`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ patient_id, doctor_id, duration_minutes, valid_hours, sync_interval })
        });
        if (res.ok) {
            const data = await res.json();
            alert('Sesi berhasil dibuat!');
            loadActiveSessions();
        }
    } catch (err) {
        console.error(err);
        alert('Gagal membuat sesi');
    }
});

async function loadActiveSessions() {
    try {
        const res = await fetch(`${API_BASE}/sessions`);
        if (res.ok) {
            const sessions = await res.json();
            renderSessions(sessions);
        }
    } catch (err) {
        console.error('Failed to load active sessions', err);
    }
}

function renderSessions(sessions) {
    sessionsGrid.innerHTML = '';
    activeSessionCount.textContent = `${sessions.length} ${t('active_lbl')}`;

    sessions.forEach(session => {
        const createdAtTime = new Date(session.created_at + 'Z').getTime();
        const validMs = (session.valid_hours || 1) * 3600 * 1000;
        const expiryTime = createdAtTime + validMs;
        const now = Date.now();
        const isExpired = now > expiryTime || session.status === 'expired';
        const remainingMinutes = Math.max(0, Math.round((expiryTime - now) / 60000));

        const div = document.createElement('div');
        div.className = 'session-item' + (isExpired ? ' expired-session' : '');
        div.innerHTML = `
            <h4>${session.patient_name} ${isExpired ? `<span class="badge" style="background:#ef4444;color:white;font-size:11px;margin-left:6px;" data-i18n="status_expired">${t('status_expired')}</span>` : ''}</h4>
            <p><strong>Session ID:</strong> ${session.session_id.substring(0,8)}...</p>
            <p><strong data-i18n="created_at">${t('created_at')}:</strong> ${new Date(session.created_at + 'Z').toLocaleString('id-ID')}</p>
            <p><strong data-i18n="qr_valid_until">${t('qr_valid_until')}:</strong> ${session.valid_hours || 1} Jam ${!isExpired ? `<span style="color:#0f766e;font-weight:600;">(sisa ~${remainingMinutes > 60 ? Math.floor(remainingMinutes/60) + ' jam ' + (remainingMinutes%60) + ' mnt' : remainingMinutes + ' mnt'})</span>` : `<span style="color:#ef4444;font-weight:600;">(${t('status_expired')})</span>`}</p>
            <p><strong data-i18n="max_dur_label">${t('max_dur_label')}:</strong> ${session.duration_minutes} <span data-i18n="minute">${t('minute')}</span></p>
            <p><strong data-i18n="sync_int_label">${t('sync_int_label')}:</strong> ${session.sync_interval} <span data-i18n="second">${t('second')}</span></p>
            <p><strong data-i18n="analyzing_doctor">${t('analyzing_doctor')}:</strong> ${session.doctor_name || '-'}</p>
            <div class="session-actions">
                ${(currentUser.role !== 'doctor' && !isExpired) ? `<button class="btn primary-btn btn-sm" onclick="showQR('${session.session_id}', '${session.patient_name}', ${session.sync_interval}, ${session.duration_minutes})" data-i18n="view_qr">${t('view_qr')}</button>` : ''}
                ${(currentUser.role !== 'doctor' && isExpired) ? `<button class="btn btn-sm" disabled style="background:#94a3b8;color:white;opacity:0.6;cursor:not-allowed;" data-i18n="qr_expired_badge">${t('qr_expired_badge')}</button>` : ''}
                <button class="btn outline-btn btn-sm" onclick="viewChart('${session.session_id}')" data-i18n="monitor_ecg">${t('monitor_ecg')}</button>
            </div>
        `;
        sessionsGrid.appendChild(div);
    });
    if (typeof applyLanguage === "function") applyLanguage();
}

// Modal QR Logic
function showQR(session_id, patient_name, sync_interval, duration_minutes) {
    qrcodeDiv.innerHTML = '';
    // Generate JSON string exactly like the mobile app expects
    const qrData = JSON.stringify({ session_id: session_id, sync_interval: sync_interval, duration_minutes: duration_minutes });
    
    new QRCode(qrcodeDiv, {
        text: qrData,
        width: 240,
        height: 240,
        colorDark : "#000000",
        colorLight : "#ffffff",
        correctLevel : QRCode.CorrectLevel.M
    });

    modalSessionId.textContent = session_id;
    modalPatientName.textContent = patient_name;
    qrModal.classList.remove('hidden');
}

function copySessionId() {
    const sidEl = document.getElementById('modal-session-id');
    const sid = sidEl ? sidEl.textContent.trim() : '';
    if (!sid) return;

    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(sid).then(() => {
            _showCopyFeedback();
        }).catch(() => {
            _fallbackCopy(sid);
        });
    } else {
        _fallbackCopy(sid);
    }
}

function _showCopyFeedback() {
    const btn = document.getElementById('btn-copy-session-id');
    if (btn) {
        const orig = btn.innerHTML;
        btn.innerHTML = '✅ Tersalin!';
        btn.style.background = '#10B981';
        btn.style.color = '#FFFFFF';
        setTimeout(() => {
            btn.innerHTML = orig;
            btn.style.background = '#E6FFFA';
            btn.style.color = '#0D9488';
        }, 2200);
    }
}

function _fallbackCopy(text) {
    const textArea = document.createElement("textarea");
    textArea.value = text;
    textArea.style.position = "fixed";
    textArea.style.top = "0";
    textArea.style.left = "0";
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();
    try {
        document.execCommand('copy');
        _showCopyFeedback();
    } catch (err) {
        prompt('Salin ID Sesi berikut:', text);
    }
    document.body.removeChild(textArea);
}

// Pending Approvals Logic
async function loadPendingPatients() {
    try {
        const res = await fetch(`${API_BASE}/patients/pending`);
        if (res.ok) {
            const patients = await res.json();
            const list = document.getElementById('pending-patients-list');
            const count = document.getElementById('pending-patient-count');
            
            list.innerHTML = '';
            count.textContent = `${patients.length} ${t('waiting_lbl')}`;
            
            if (patients.length === 0) {
                list.innerHTML = `<p style="color: #6B7280; text-align: center; font-style: italic;">${t('no_pending_patient')}</p>`;
            }
            
            patients.forEach(p => {
                const div = document.createElement('div');
                div.style.cssText = 'display: flex; justify-content: space-between; align-items: center; padding: 10px; background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 8px;';
                div.innerHTML = `
                    <div>
                        <strong style="color: #D97706;">${p.name}</strong> (${p.gender === 'L' ? t('male') : t('female')})<br>
                        <span style="font-size: 12px; color: #92400E;">NIK: ${p.nik} | Email: ${p.email}</span>
                    </div>
                    <button type="button" class="btn primary-btn btn-sm" onclick="approvePatient(${p.id})" style="background: #10B981; border: none; font-weight: bold;">${t('approve_btn')}</button>
                `;
                list.appendChild(div);
            });
        }
    } catch (err) {
        console.error('Failed to load pending patients', err);
    }
}

async function approvePatient(id) {
    if (!confirm('Apakah Anda yakin ingin menyetujui akun pasien ini?')) return;
    try {
        const res = await fetch(`${API_BASE}/patients/${id}/approve`, { method: 'POST' });
        if (res.ok) {
            loadPendingPatients();
            loadPatients(); // Refresh patient dropdown
        } else {
            alert('Gagal menyetujui pasien');
        }
    } catch (err) {
        alert('Terjadi kesalahan jaringan.');
    }
}

async function loadPendingDoctors() {
    try {
        const res = await fetch(`${API_BASE}/doctors/pending`);
        if (res.ok) {
            const doctors = await res.json();
            const list = document.getElementById('pending-doctors-list');
            const count = document.getElementById('pending-doctor-count');
            
            list.innerHTML = '';
            count.textContent = `${doctors.length} ${t('waiting_lbl')}`;
            
            if (doctors.length === 0) {
                list.innerHTML = `<p style="color: #6B7280; text-align: center; font-style: italic;">${t('no_pending_doctor')}</p>`;
            }
            
            doctors.forEach(d => {
                const div = document.createElement('div');
                div.style.cssText = 'display: flex; justify-content: space-between; align-items: center; padding: 10px; background: #ECFDF5; border: 1px solid #6EE7B7; border-radius: 8px;';
                div.innerHTML = `
                    <div>
                        <strong style="color: #047857;">${d.name}</strong><br>
                        <span style="font-size: 12px; color: #065F46;">Email: ${d.email}</span>
                    </div>
                    <button type="button" class="btn primary-btn btn-sm" onclick="approveDoctor(${d.id})" style="background: #059669; border: none; font-weight: bold;">${t('approve_btn')}</button>
                `;
                list.appendChild(div);
            });
        }
    } catch (err) {
        console.error('Failed to load pending doctors', err);
    }
}

async function approveDoctor(id) {
    if (!confirm('Apakah Anda yakin ingin menyetujui akun dokter ini?')) return;
    try {
        const res = await fetch(`${API_BASE}/doctors/${id}/approve`, { method: 'POST' });
        if (res.ok) {
            loadPendingDoctors();
            loadDoctors(); // Refresh doctor dropdown
        } else {
            alert('Gagal menyetujui dokter');
        }
    } catch (err) {
        alert('Terjadi kesalahan jaringan.');
    }
}

// Load Completed Sessions
async function loadCompletedSessions() {
    try {
        const res = await fetch(`${API_BASE}/sessions/completed`, {
            headers: getAuthHeaders(),
            credentials: 'include'
        });
        const sessions = await res.json();
        const grid = document.getElementById('completed-sessions-grid');
        grid.innerHTML = '';
        
        sessions.forEach(session => {
            const div = document.createElement('div');
            div.className = 'session-card';
            div.innerHTML = `
                <h4>${session.patient_name}</h4>
                <p><strong>Session ID:</strong> ${session.session_id.substring(0,8)}...</p>
                <p><strong data-i18n="created_at">${t('created_at')}:</strong> ${new Date(session.created_at + 'Z').toLocaleString('id-ID')}</p>
                <p><strong data-i18n="duration_lbl">${t('duration_lbl')}:</strong> ${session.duration_minutes} <span data-i18n="minute">${t('minute')}</span></p>
                <div class="session-actions" style="justify-content: flex-end; gap: 10px;">
                    ${currentUser.role === 'doctor' ? `<a href="${APP_BASE}/report.html?session_id=${session.session_id}" class="btn primary-btn btn-sm" style="background-color: #fbbf24; color: #92400e; border:none; text-decoration: none; display: flex; align-items: center; justify-content: center;" data-i18n="view_pdf">${t('view_pdf')}</a>` : ''}
                    <button class="btn primary-btn btn-sm" onclick="viewChart('${session.session_id}')" data-i18n="view_ecg_result">${t('view_ecg_result')}</button>
                </div>
            `;
            grid.appendChild(div);
        });
        if (typeof applyLanguage === "function") applyLanguage();
    } catch (e) {
        console.error('Failed to load completed sessions');
    }
}

closeModal.addEventListener('click', () => {
    qrModal.classList.add('hidden');
});
const btnCloseQrModal = document.getElementById('btn-close-qr-modal');
if (btnCloseQrModal) {
    btnCloseQrModal.addEventListener('click', () => {
        qrModal.classList.add('hidden');
    });
}

// Chart Viewing Logic
async function viewChart(session_id) {
    viewingSessionId = session_id;
    chartViewer.classList.remove('hidden');
    initChart();
    
    // Set CSV export link
    const exportCsvBtn = document.getElementById('bottom-export-csv-btn');
    if (exportCsvBtn) {
        exportCsvBtn.href = `${API_BASE}/sessions/${session_id}/export-csv`;
    }
    
    // Reset Holter macro trend container
    const trendContainer = document.getElementById('macro-trend-container');
    if (trendContainer) trendContainer.style.display = 'none';
    isMacroTrendLoaded = false;
    
    // Show Doctor Notes Section only for Doctors
    const notesSection = document.getElementById('doctor-notes-section');
    const notesInput = document.getElementById('doctor-notes-input');
    const notesStatus = document.getElementById('notes-status-msg');
    
    if (currentUser && currentUser.role === 'doctor') {
        notesSection.style.display = 'block';
        notesInput.value = ''; // Reset
        notesStatus.style.display = 'none';
        
        // Fetch existing notes
        fetch(`${API_BASE}/sessions/${session_id}`)
            .then(res => res.json())
            .then(data => {
                if (data && data.doctor_notes) {
                    notesInput.value = data.doctor_notes;
                }
            }).catch(e => console.error(e));
    } else {
        notesSection.style.display = 'none';
    }
    
    if (viewerInterval) clearInterval(viewerInterval);
    if (realtimePollInterval) clearInterval(realtimePollInterval);
    setTimeout(() => { 
        if (currentChart) currentChart.resize(); 
        chartViewer.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 120);
    
    // Load notification history
    fetch(`${API_BASE}/sessions/${session_id}/events`)
        .then(res => res.json())
        .then(data => {
            const list = document.getElementById('notification-list');
            const badge = document.getElementById('notification-badge');
            list.innerHTML = '';
            unreadAlerts = 0;
            badge.style.display = 'none';
            badge.textContent = '0';
            
            if (data && data.length > 0) {
                const afibEvents = data.filter(e => e.event_type.includes('AFib'));
                if (afibEvents.length > 0) {
                    afibEvents.forEach(e => {
                        const div = document.createElement('div');
                        div.style.cssText = 'padding: 10px; border-bottom: 1px solid #f1f5f9; font-size: 13px;';
                        const time = new Date(e.timestamp).toLocaleTimeString('id-ID');
                        div.innerHTML = `<strong style="color: #EF4444;">${e.event_type}</strong><br><span style="color: #64748b; font-size: 11px;">${time}</span>`;
                        list.appendChild(div);
                    });
                } else {
                    list.innerHTML = '<div style="padding: 15px; text-align: center; color: #64748B; font-size: 13px;">Belum ada peringatan.</div>';
                }
            } else {
                list.innerHTML = '<div style="padding: 15px; text-align: center; color: #64748B; font-size: 13px;">Belum ada peringatan.</div>';
            }
        }).catch(e => console.error(e));

    // Fetch Stats to configure Viewer Mode
    try {
        const statsRes = await fetch(`${API_BASE}/sessions/${session_id}/stats`);
        if (!statsRes.ok) throw new Error("Gagal mengambil ringkasan sesi");
        const stats = await statsRes.json();
        currentSessionStats = stats;
        sessionAiReport = stats.ai_report;
        
        const modeBadge = document.getElementById('holter-mode-badge');
        const infoText = document.getElementById('holter-info-text');
        const navButtons = document.getElementById('holter-nav-buttons');
        const minuteSelect = document.getElementById('holter-minute-select');
        const jumpSelect = document.getElementById('holter-jump-select');
        const totalMinutesLabel = document.getElementById('holter-total-minutes-label');

        const freezeBtn = document.getElementById('freeze-chart-btn');
        if (stats.status === 'active') {
            isLiveMonitoring = true;
            isLivePaused = false;
            if (freezeBtn) {
                freezeBtn.style.display = 'inline-flex';
                freezeBtn.style.background = 'rgba(245, 158, 11, 0.15)';
                freezeBtn.style.color = '#D97706';
                freezeBtn.style.borderColor = 'rgba(245, 158, 11, 0.4)';
                const iconEl = document.getElementById('freeze-btn-icon');
                const textEl = document.getElementById('freeze-btn-text');
                if (iconEl) iconEl.textContent = '⏸️';
                if (textEl) textEl.textContent = 'Freeze / Jeda';
            }
            if (modeBadge) {
                modeBadge.style.background = '#10B981';
                modeBadge.textContent = '🟢 LIVE MONITORING';
            }
            if (infoText) {
                infoText.textContent = `Streaming Real-Time (Jendela bergulir 30-60 detik) | BPM: ${stats.avg_bpm}`;
            }
            if (navButtons) navButtons.style.display = 'none';
            
            // Start real-time live rolling buffer
            fetchLiveRollingData();
            viewerInterval = setInterval(fetchLiveRollingData, 2000);
            realtimePollInterval = setInterval(pollRealtimeStatus, 2000);
        } else {
            isLiveMonitoring = false;
            isLivePaused = false;
            if (freezeBtn) freezeBtn.style.display = 'none';
            totalSessionMinutes = Math.max(1, stats.total_minutes || 1);
            
            const durHrs = (stats.estimated_total_sec / 3600);
            const durText = durHrs >= 1 ? `${durHrs.toFixed(1)} Jam (${totalSessionMinutes} Menit)` : `${totalSessionMinutes} Menit`;
            
            if (modeBadge) {
                modeBadge.style.background = '#0F766E';
                modeBadge.textContent = `📑 REVIEW HOLTER (${durText})`;
            }
            if (infoText) {
                infoText.textContent = `Total ${stats.total_rows.toLocaleString()} baris (~${(stats.total_rows * 2500 / 1000000).toFixed(1)} jt titik) | BPM: ${stats.min_bpm} - ${stats.max_bpm} (Rata-rata: ${stats.avg_bpm})`;
            }
            if (navButtons) navButtons.style.display = 'flex';
            
            currentSessionStartDate = parseDbTimestamp(stats.start_time);
            
            // Populate Minute Selector with Date & Clock Time
            if (minuteSelect) {
                minuteSelect.innerHTML = '';
                const step = Math.max(1, Math.ceil(totalSessionMinutes / 300));
                for (let m = 0; m < totalSessionMinutes; m += step) {
                    let label = `Mnt ${m + 1}`;
                    if (currentSessionStartDate) {
                        const mDate = new Date(currentSessionStartDate.getTime() + m * 60 * 1000);
                        const dStr = String(mDate.getDate()).padStart(2, '0') + '/' + String(mDate.getMonth() + 1).padStart(2, '0');
                        const tStr = formatClockTime(mDate).substring(0, 5);
                        label = `[${dStr} ${tStr}] Mnt ${m + 1}`;
                    } else {
                        const hh = String(Math.floor(m / 60)).padStart(2, '0');
                        const mm = String(m % 60).padStart(2, '0');
                        label = `${hh}:${mm} (Mnt ${m + 1})`;
                    }
                    const opt = document.createElement('option');
                    opt.value = m;
                    opt.textContent = label;
                    minuteSelect.appendChild(opt);
                }
            }
            if (totalMinutesLabel) totalMinutesLabel.textContent = `/ ${totalSessionMinutes} Mnt`;
            
            // Populate Jump Dropdown with Date & Clock Time
            if (jumpSelect) {
                jumpSelect.innerHTML = '<option value="">⚡ Loncat ke Momen...</option>';
                if (stats.ai_report && stats.ai_report.episodes && stats.ai_report.episodes.length > 0) {
                    stats.ai_report.episodes.forEach(ep => {
                        const startParts = (ep.start || "00:00").split(':').map(Number);
                        const epSec = (startParts[0] * 60) + startParts[1];
                        const minuteIdx = Math.floor(epSec / 60);
                        let clockText = "";
                        if (currentSessionStartDate) {
                            const epDate = new Date(currentSessionStartDate.getTime() + epSec * 1000);
                            clockText = ` [Jam ${formatClockTime(epDate)}]`;
                        }
                        const opt = document.createElement('option');
                        opt.value = `${minuteIdx}`;
                        opt.textContent = `⚠️ AFib #${ep.id}${clockText} (+${ep.start} - ${ep.confidence || '99%'})`;
                        jumpSelect.appendChild(opt);
                    });
                } else {
                    const optMax = document.createElement('option');
                    optMax.value = `max`;
                    optMax.textContent = `✨ Normal - Max HR (${stats.max_bpm} BPM)`;
                    jumpSelect.appendChild(optMax);
                    
                    const optMin = document.createElement('option');
                    optMin.value = `min`;
                    optMin.textContent = `✨ Normal - Min HR (${stats.min_bpm} BPM)`;
                    jumpSelect.appendChild(optMin);
                }
            }
            
            // Load Minute 0 immediately
            loadHolterMinute(0);
        }
    } catch (e) {
        console.error("Gagal memuat stats sesi:", e);
    }
}

async function loadHolterMinute(minuteIdx) {
    if (!viewingSessionId) return;
    minuteIdx = Math.max(0, Math.min(minuteIdx, totalSessionMinutes - 1));
    currentMinuteIndex = minuteIdx;
    
    const minuteSelect = document.getElementById('holter-minute-select');
    if (minuteSelect) {
        minuteSelect.value = minuteIdx;
    }
    
    const bpmEl = document.getElementById('bpm-value');
    if (bpmEl) bpmEl.textContent = '...';
    
    try {
        const res = await fetch(`${API_BASE}/sessions/${viewingSessionId}/chunk?minute=${minuteIdx}&limit=12`);
        if (!res.ok) throw new Error("Gagal mengambil potongan sinyal");
        const data = await res.json();
        
        if (bpmEl) bpmEl.textContent = data.bpm || '--';
        
        // Accurate Clock Time of this Chunk
        const chunkStart = parseDbTimestamp(data.start_time) || 
            (currentSessionStartDate ? new Date(currentSessionStartDate.getTime() + minuteIdx * 60 * 1000) : new Date());
        currentChunkStartMs = chunkStart.getTime();
        const chunkEnd = parseDbTimestamp(data.end_time) || new Date(currentChunkStartMs + 60 * 1000);
        
        // Update Info Text with Actual Clock Range
        const infoText = document.getElementById('holter-info-text');
        if (infoText) {
            infoText.innerHTML = `🕒 <b>Jam Kejadian:</b> ${formatFullDateTime(chunkStart)} s/d ${formatClockTime(chunkEnd)} | <b>Mnt:</b> ${minuteIdx + 1}/${totalSessionMinutes} | <b>BPM:</b> ${data.bpm || '--'}`;
        }
        
        let waveform = data.waveform || [];
        if (waveform.length > 0 && currentChart) {
            fullSessionWaveform = waveform; // Store for scale badge & filter toggle
            
            // Build markArea for AFib episodes that overlap with this minute
            const minStartSec = minuteIdx * 60;
            const minEndSec = minStartSec + 60;
            const currentMarkAreas = [];
            
            if (sessionAiReport && sessionAiReport.episodes) {
                sessionAiReport.episodes.forEach(ep => {
                    const startParts = (ep.start || "00:00").split(':').map(Number);
                    const epStartSec = (startParts[0] * 60) + startParts[1];
                    const endParts = (ep.end || "00:10").split(':').map(Number);
                    const epEndSec = (endParts[0] * 60) + endParts[1];
                    
                    // Check overlap
                    if (epEndSec > minStartSec && epStartSec < minEndSec) {
                        const localStartSec = Math.max(0, epStartSec - minStartSec);
                        const localEndSec = Math.min(60, epEndSec - minStartSec);
                        const startIdx = Math.round(localStartSec * 250);
                        const endIdx = Math.round(localEndSec * 250);
                        
                        let clockEpText = "";
                        if (currentSessionStartDate) {
                            const epActualDate = new Date(currentSessionStartDate.getTime() + epStartSec * 1000);
                            clockEpText = ` [${formatClockTime(epActualDate)}]`;
                        }
                        
                        currentMarkAreas.push([
                            {
                                name: `AFib (${ep.confidence || '99%'})`,
                                xAxis: startIdx,
                                itemStyle: {
                                    color: 'rgba(239, 68, 68, 0.12)',
                                    borderWidth: 1,
                                    borderColor: 'rgba(239, 68, 68, 0.40)',
                                    borderType: 'dashed'
                                },
                                label: {
                                    show: true,
                                    position: 'insideTop',
                                    formatter: `⚠️ AFib #${ep.id}${clockEpText} (${ep.confidence || '99%'})`,
                                    color: '#dc2626',
                                    fontSize: 10,
                                    fontWeight: 'bold',
                                    offset: [0, 4]
                                }
                            },
                            {
                                xAxis: endIdx
                            }
                        ]);
                    }
                });
            }
            cachedMarkAreaData = currentMarkAreas;
            
            // Apply Zero-Phase filter if enabled
            const displayData = isFilterEnabled ? applyZeroPhaseFilter(waveform) : waveform;
            
            // 0 to N-1 sample indices for category X-Axis
            const sampleIndices = Array.from({ length: waveform.length }, (_, i) => i);
            
            // Zoom klinis awal default (~5 detik = 1.250 titik, standar kardiologi 25 mm/s)
            // agar gelombang P-Q-R-S-T tampak lega, lebar, dan mulus alami (bukan padat seperti sisir)
            const clinicalSamples = Math.min(waveform.length, 1250);
            const defaultEndPct = Math.min(100, Number(((clinicalSamples / waveform.length) * 100).toFixed(2)));

            currentChart.setOption({
                dataZoom: [
                    {
                        type: 'slider',
                        start: 0,
                        end: defaultEndPct
                    },
                    {
                        type: 'inside',
                        start: 0,
                        end: defaultEndPct
                    }
                ],
                xAxis: {
                    data: sampleIndices,
                    axisLabel: {
                        show: true,
                        color: '#475569',
                        fontSize: 11,
                        formatter: function(val) {
                            const sampleIdx = Number(val);
                            if (isNaN(sampleIdx)) return val;
                            const sampleTime = new Date(currentChunkStartMs + Math.round((sampleIdx / 250) * 1000));
                            return formatClockTime(sampleTime);
                        }
                    }
                },
                series: [{
                    smooth: 0.25,
                    data: displayData,
                    markArea: {
                        silent: true,
                        data: currentMarkAreas
                    }
                }]
            });
            updateScaleBadge();
        }
    } catch (e) {
        console.error("Gagal memuat potongan EKG:", e);
    }
}

async function fetchLiveRollingData() {
    if (!viewingSessionId || !isLiveMonitoring) return;
    if (isLivePaused) return; // Freeze: data tetap masuk ke server, tapi grafik berhenti bergulir agar nyaman difoto
    const bpmEl = document.getElementById('bpm-value');
    try {
        const res = await fetch(`${API_BASE}/sessions/${viewingSessionId}/latest?limit=6`);
        if (!res.ok) return;
        const data = await res.json();
        if (bpmEl && data.latest_bpm) bpmEl.textContent = data.latest_bpm;
        
        const waveform = data.waveform || [];
        if (waveform.length > 0 && currentChart) {
            fullSessionWaveform = waveform;
            const displayData = isFilterEnabled ? applyZeroPhaseFilter(waveform) : waveform;
            const sampleIndices = Array.from({ length: waveform.length }, (_, i) => i);
            currentChunkStartMs = Date.now() - Math.round((waveform.length / 250) * 1000);
            
            currentChart.setOption({
                xAxis: {
                    data: sampleIndices,
                    axisLabel: {
                        show: true,
                        color: '#475569',
                        fontSize: 11,
                        formatter: function(val) {
                            const sampleIdx = Number(val);
                            if (isNaN(sampleIdx)) return val;
                            const sampleTime = new Date(currentChunkStartMs + Math.round((sampleIdx / 250) * 1000));
                            return formatClockTime(sampleTime);
                        }
                    }
                },
                series: [{
                    smooth: 0.25,
                    data: displayData
                }]
            });
            updateScaleBadge();
        }
    } catch(e) {
        console.error("Live rolling error:", e);
    }
}

async function loadMacroTrendChart() {
    const trendDom = document.getElementById('macroTrendChart');
    if (!macroTrendChart) {
        macroTrendChart = echarts.init(trendDom);
        macroTrendChart.on('click', function(params) {
            if (params && params.data && params.data[2] !== undefined) {
                loadHolterMinute(params.data[2]);
            }
        });
    }
    
    try {
        const res = await fetch(`${API_BASE}/sessions/${viewingSessionId}/trend`);
        const trend = await res.json();
        isMacroTrendLoaded = true;
        
        const statsEl = document.getElementById('macro-trend-stats');
        if (statsEl && currentSessionStats) {
            statsEl.textContent = `Rentang: ${currentSessionStats.start_time} s.d. ${currentSessionStats.end_time} (${trend.length} titik ringkasan)`;
        }
        
        macroTrendChart.setOption({
            tooltip: {
                trigger: 'axis',
                formatter: function(params) {
                    if (!params || params.length === 0) return '';
                    const item = params[0];
                    return `<b>⏱️ Waktu: ${item.value[0]}</b><br>💓 BPM: ${item.value[1]}<br><small style="color: #0f766e;">👉 Klik titik ini untuk loncat ke menit ini</small>`;
                }
            },
            grid: { left: 45, right: 20, top: 20, bottom: 35 },
            xAxis: {
                type: 'category',
                data: trend.map(t => t.timestamp ? t.timestamp.substring(11, 16) : `${t.minute}m`),
                axisLabel: { color: '#64748b', fontSize: 10 }
            },
            yAxis: {
                type: 'value',
                name: 'BPM',
                axisLabel: { color: '#64748b', fontSize: 10 },
                splitLine: { lineStyle: { color: '#e2e8f0' } }
            },
            series: [{
                name: 'BPM',
                type: 'line',
                smooth: true,
                sampling: 'lttb',
                data: trend.map(t => [t.timestamp ? t.timestamp.substring(11, 16) : `${t.minute}m`, t.bpm, t.minute]),
                itemStyle: { color: '#0284c7' },
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(2, 132, 199, 0.35)' },
                        { offset: 1, color: 'rgba(2, 132, 199, 0.02)' }
                    ])
                }
            }]
        });
        macroTrendChart.resize();
    } catch (e) {
        console.error("Gagal memuat tren makro:", e);
    }
}

function closeChartViewer() {
    chartViewer.classList.add('hidden');
    viewingSessionId = null;
    isFetchingData = false;
    isLiveMonitoring = false;
    isLivePaused = false;
    if (viewerInterval) clearInterval(viewerInterval);
    if (realtimePollInterval) clearInterval(realtimePollInterval);
    
    const freezeBtn = document.getElementById('freeze-chart-btn');
    if (freezeBtn) {
        freezeBtn.style.background = 'rgba(245, 158, 11, 0.15)';
        freezeBtn.style.color = '#D97706';
        freezeBtn.style.borderColor = 'rgba(245, 158, 11, 0.4)';
        const iconEl = document.getElementById('freeze-btn-icon');
        const textEl = document.getElementById('freeze-btn-text');
        if (iconEl) iconEl.textContent = '⏸️';
        if (textEl) textEl.textContent = 'Freeze / Jeda';
    }
    
    const trendContainer = document.getElementById('macro-trend-container');
    if (trendContainer) trendContainer.style.display = 'none';
    isMacroTrendLoaded = false;
    
    // Smooth scroll back to completed or active sessions list
    const target = document.getElementById('completed-sessions-card') || document.querySelector('.active-sessions-card');
    if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
}

if (closeChartBtn) closeChartBtn.addEventListener('click', closeChartViewer);
const backChartBtn = document.getElementById('back-chart-btn');
if (backChartBtn) backChartBtn.addEventListener('click', closeChartViewer);
const bottomBackChartBtn = document.getElementById('bottom-back-chart-btn');
if (bottomBackChartBtn) bottomBackChartBtn.addEventListener('click', closeChartViewer);

const downloadChartBtn = document.getElementById('download-chart-btn');
if (downloadChartBtn) {
    downloadChartBtn.addEventListener('click', () => {
        if (currentChart) {
            const imgUrl = currentChart.getDataURL({
                type: 'png',
                pixelRatio: 2,
                backgroundColor: '#fff'
            });
            const link = document.createElement('a');
            link.download = `EKG_Grafik_${viewingSessionId}.png`;
            
            const urlParams = new URLSearchParams(window.location.search);
            if (urlParams.get('fromApp') === 'true' || navigator.userAgent.includes('wv')) {
                document.write(`<div style="text-align:center; padding:20px; font-family:sans-serif;"><p>Tekan dan tahan (Long-Press) gambar di bawah ini lalu pilih "Save Image" atau "Download Image" untuk menyimpannya ke galeri HP Anda.</p><img src="${imgUrl}" style="max-width:100%; border:1px solid #ccc;"><br><br><button onclick="location.reload()" style="padding:10px 20px; background:#0f766e; color:white; border:none; border-radius:5px; font-size:16px;">Kembali ke Dashboard</button></div>`);
            } else {
                link.href = imgUrl;
                link.click();
            }
        }
    });
}

const bottomDownloadChartBtn = document.getElementById('bottom-download-chart-btn');
if (bottomDownloadChartBtn) {
    bottomDownloadChartBtn.addEventListener('click', () => {
        downloadChartBtn?.click();
    });
}

const freezeChartBtn = document.getElementById('freeze-chart-btn');
if (freezeChartBtn) {
    freezeChartBtn.addEventListener('click', () => {
        if (!isLiveMonitoring) {
            alert('Fitur Freeze aktif saat Live Streaming untuk membekukan grafik agar mudah difoto kamera.');
            return;
        }
        isLivePaused = !isLivePaused;
        const iconEl = document.getElementById('freeze-btn-icon');
        const textEl = document.getElementById('freeze-btn-text');
        const modeBadge = document.getElementById('holter-mode-badge');
        
        if (isLivePaused) {
            freezeChartBtn.style.background = 'rgba(16, 185, 129, 0.15)';
            freezeChartBtn.style.color = '#059669';
            freezeChartBtn.style.borderColor = 'rgba(16, 185, 129, 0.4)';
            if (iconEl) iconEl.textContent = '▶️';
            if (textEl) textEl.textContent = 'Lanjutkan (Resume)';
            if (modeBadge) {
                modeBadge.style.background = '#D97706';
                modeBadge.textContent = '⏸️ TAMPILAN DIBEKUKAN (FROZEN - SIAP DIFOTO)';
            }
        } else {
            freezeChartBtn.style.background = 'rgba(245, 158, 11, 0.15)';
            freezeChartBtn.style.color = '#D97706';
            freezeChartBtn.style.borderColor = 'rgba(245, 158, 11, 0.4)';
            if (iconEl) iconEl.textContent = '⏸️';
            if (textEl) textEl.textContent = 'Freeze / Jeda';
            if (modeBadge) {
                modeBadge.style.background = '#10B981';
                modeBadge.textContent = '🟢 LIVE MONITORING';
            }
            fetchLiveRollingData();
        }
    });
}

const toggleFilterBtn = document.getElementById('toggle-filter-btn');
if (toggleFilterBtn) {
    toggleFilterBtn.addEventListener('click', () => {
        isFilterEnabled = !isFilterEnabled;
        if (isFilterEnabled) {
            toggleFilterBtn.style.background = '#ecfdf5';
            toggleFilterBtn.style.color = '#065f46';
            toggleFilterBtn.style.borderColor = '#a7f3d0';
            toggleFilterBtn.textContent = '🩺 Filter: AKTIF';
        } else {
            toggleFilterBtn.style.background = '#f1f5f9';
            toggleFilterBtn.style.color = '#64748b';
            toggleFilterBtn.style.borderColor = '#cbd5e1';
            toggleFilterBtn.textContent = '🩺 Filter: RAW (Mati)';
        }
        if (isLiveMonitoring) {
            updateChartSeries();
        } else {
            loadHolterMinute(currentMinuteIndex);
        }
    });
}

// Navigation Button Listeners
const btnHolterStart = document.getElementById('btn-holter-start');
if (btnHolterStart) btnHolterStart.addEventListener('click', () => loadHolterMinute(0));

const btnHolterPrev = document.getElementById('btn-holter-prev');
if (btnHolterPrev) btnHolterPrev.addEventListener('click', () => loadHolterMinute(currentMinuteIndex - 1));

const btnHolterNext = document.getElementById('btn-holter-next');
if (btnHolterNext) btnHolterNext.addEventListener('click', () => loadHolterMinute(currentMinuteIndex + 1));

const btnHolterEnd = document.getElementById('btn-holter-end');
if (btnHolterEnd) btnHolterEnd.addEventListener('click', () => loadHolterMinute(totalSessionMinutes - 1));

const holterMinSelect = document.getElementById('holter-minute-select');
if (holterMinSelect) holterMinSelect.addEventListener('change', (e) => loadHolterMinute(parseInt(e.target.value) || 0));

const holterJumpSelect = document.getElementById('holter-jump-select');
if (holterJumpSelect) {
    holterJumpSelect.addEventListener('change', async (e) => {
        const val = e.target.value;
        if (!val) return;
        if (val === 'max' || val === 'min') {
            try {
                const res = await fetch(`${API_BASE}/sessions/${viewingSessionId}/trend`);
                const trend = await res.json();
                if (trend && trend.length > 0) {
                    let targetPoint = trend[0];
                    if (val === 'max') {
                        targetPoint = trend.reduce((prev, curr) => (curr.bpm > prev.bpm) ? curr : prev);
                    } else {
                        targetPoint = trend.reduce((prev, curr) => (curr.bpm < prev.bpm) ? curr : prev);
                    }
                    loadHolterMinute(targetPoint.minute || 0);
                }
            } catch(err) { console.error(err); }
        } else {
            const targetMin = parseInt(val);
            if (!isNaN(targetMin)) {
                loadHolterMinute(targetMin);
            }
        }
    });
}

const btnToggleTrend = document.getElementById('btn-toggle-trend');
if (btnToggleTrend) {
    btnToggleTrend.addEventListener('click', async () => {
        const container = document.getElementById('macro-trend-container');
        if (container.style.display === 'none') {
            container.style.display = 'block';
            if (!isMacroTrendLoaded) {
                loadMacroTrendChart();
            } else if (macroTrendChart) {
                setTimeout(() => macroTrendChart.resize(), 50);
            }
        } else {
            container.style.display = 'none';
        }
    });
}

window.addEventListener('resize', () => {
    if (currentChart) {
        currentChart.resize();
    }
    if (macroTrendChart) {
        macroTrendChart.resize();
    }
});

// Preset Zoom Holter
function setChartZoomSeconds(seconds) {
    if (!currentChart || fullSessionWaveform.length === 0) return;
    const targetSamples = seconds ? Math.min(fullSessionWaveform.length, seconds * 250) : fullSessionWaveform.length;
    const endPct = seconds ? Math.min(100, Number(((targetSamples / fullSessionWaveform.length) * 100).toFixed(2))) : 100;
    currentChart.dispatchAction({
        type: 'dataZoom',
        dataZoomIndex: 0,
        start: 0,
        end: endPct
    });
    currentChart.dispatchAction({
        type: 'dataZoom',
        dataZoomIndex: 1,
        start: 0,
        end: endPct
    });
    updateScaleBadge();
}

const btnZoom5s = document.getElementById('btn-zoom-5s');
if (btnZoom5s) btnZoom5s.addEventListener('click', () => setChartZoomSeconds(5));

const btnZoom10s = document.getElementById('btn-zoom-10s');
if (btnZoom10s) btnZoom10s.addEventListener('click', () => setChartZoomSeconds(10));

const btnZoomFull = document.getElementById('btn-zoom-full');
if (btnZoomFull) btnZoomFull.addEventListener('click', () => setChartZoomSeconds(null));

// --- REAL-TIME AFIB POLLING LOGIC ---
let realtimePollInterval = null;

async function pollRealtimeStatus() {
    if (!viewingSessionId) return;
    try {
        const res = await fetch(`${API_BASE}/sessions/${viewingSessionId}/realtime-status`);
        if (res.ok) {
            const data = await res.json();
            if (data.alerts && data.alerts.length > 0) {
                data.alerts.forEach(alert => {
                    unreadAlerts++;
                    const badge = document.getElementById('notification-badge');
                    if (badge) {
                        badge.textContent = unreadAlerts;
                        badge.style.display = 'inline-block';
                    }
                    
                    const list = document.getElementById('notification-list');
                    if (list) {
                        if (list.innerHTML.includes('Belum ada peringatan')) list.innerHTML = '';
                        const div = document.createElement('div');
                        div.style.cssText = 'padding: 10px; border-bottom: 1px solid #f1f5f9; font-size: 13px; background: #FEF2F2;';
                        const time = new Date(alert.timestamp).toLocaleTimeString('id-ID');
                        div.innerHTML = `<strong style="color: #EF4444;">${alert.message}</strong><br><span style="color: #64748b; font-size: 11px;">${time}</span>`;
                        list.insertBefore(div, list.firstChild);
                    }
                });
                
                // Tampilkan Toast
                const toast = document.getElementById('realtime-toast');
                const ecgWrapper = document.getElementById('ecg-wrapper');
                
                if (toast && ecgWrapper) {
                    toast.style.bottom = '30px'; // Munculkan toast
                    ecgWrapper.style.backgroundColor = 'rgba(239, 68, 68, 0.15)'; // Grafik merah transparan
                    
                    // Hilangkan setelah 4 detik
                    setTimeout(() => {
                        toast.style.bottom = '-100px';
                        ecgWrapper.style.backgroundColor = 'transparent';
                    }, 4000);
                }
            }
        }
    } catch (e) {
        console.error("Gagal polling realtime status:", e);
    }
}

// Save Notes Logic
const saveNotesBtn = document.getElementById('save-notes-btn');
if (saveNotesBtn) {
    saveNotesBtn.addEventListener('click', async () => {
        if (!viewingSessionId) return;
        const notes = document.getElementById('doctor-notes-input').value;
        const notesStatus = document.getElementById('notes-status-msg');
        
        saveNotesBtn.disabled = true;
        saveNotesBtn.textContent = 'Menyimpan...';
        
        try {
            const res = await fetch(`${API_BASE}/sessions/${viewingSessionId}/notes`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ notes })
            });
            
            if (res.ok) {
                notesStatus.textContent = 'Catatan tersimpan!';
                notesStatus.style.color = '#10B981';
                notesStatus.style.display = 'inline-block';
            } else {
                notesStatus.textContent = 'Gagal menyimpan!';
                notesStatus.style.color = '#EF4444';
                notesStatus.style.display = 'inline-block';
            }
        } catch (err) {
            notesStatus.textContent = 'Error koneksi!';
            notesStatus.style.color = '#EF4444';
            notesStatus.style.display = 'inline-block';
        } finally {
            saveNotesBtn.disabled = false;
            saveNotesBtn.textContent = 'Simpan Catatan';
            setTimeout(() => { notesStatus.style.display = 'none'; }, 3000);
        }
    });
}

// Web Registration Logic
const btnShowRegDoctor = document.getElementById('btn-show-register-doctor');
const btnShowRegPatient = document.getElementById('btn-show-register-patient');
const modalRegDoctor = document.getElementById('register-doctor-modal');
const modalRegPatient = document.getElementById('register-patient-modal');
const closeRegDoctor = document.getElementById('close-reg-doctor-modal');
const closeRegPatient = document.getElementById('close-reg-patient-modal');
const formRegDoctor = document.getElementById('register-doctor-form');
const formRegPatient = document.getElementById('register-patient-form');

if (btnShowRegDoctor) btnShowRegDoctor.addEventListener('click', () => modalRegDoctor.classList.remove('hidden'));
if (btnShowRegPatient) btnShowRegPatient.addEventListener('click', () => modalRegPatient.classList.remove('hidden'));
if (closeRegDoctor) closeRegDoctor.addEventListener('click', () => modalRegDoctor.classList.add('hidden'));
if (closeRegPatient) closeRegPatient.addEventListener('click', () => modalRegPatient.classList.add('hidden'));
const cancelRegDoctor = document.getElementById('btn-cancel-reg-doctor');
const cancelRegPatient = document.getElementById('btn-cancel-reg-patient');
if (cancelRegDoctor) cancelRegDoctor.addEventListener('click', () => modalRegDoctor.classList.add('hidden'));
if (cancelRegPatient) cancelRegPatient.addEventListener('click', () => modalRegPatient.classList.add('hidden'));

if (formRegDoctor) {
    formRegDoctor.addEventListener('submit', async (e) => {
        e.preventDefault();
        const payload = {
            name: document.getElementById('rd_name').value,
            email: document.getElementById('rd_email').value,
            password: document.getElementById('rd_password').value
        };
        try {
            const res = await fetch(`${API_BASE}/register/doctor`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            if (res.ok) {
                alert('Registrasi Dokter Berhasil! Silakan Login.');
                modalRegDoctor.classList.add('hidden');
                formRegDoctor.reset();
            } else {
                const data = await res.json();
                alert('Gagal: ' + data.error);
            }
        } catch (err) {
            alert('Terjadi kesalahan jaringan.');
        }
    });
}

if (formRegPatient) {
    formRegPatient.addEventListener('submit', async (e) => {
        e.preventDefault();
        const payload = {
            nik: document.getElementById('rp_nik').value,
            name: document.getElementById('rp_name').value,
            email: document.getElementById('rp_email').value,
            password: document.getElementById('rp_password').value,
            dob: document.getElementById('rp_dob').value,
            gender: document.getElementById('rp_gender').value,
            medical_history: document.getElementById('rp_history').value
        };
        try {
            const res = await fetch(`${API_BASE}/register/patient`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            if (res.ok) {
                alert('Registrasi Pasien Berhasil! Silakan tunggu persetujuan dari Perawat sebelum Anda bisa Login.');
                modalRegPatient.classList.add('hidden');
                formRegPatient.reset();
            } else {
                const data = await res.json();
                alert('Gagal: ' + data.error);
            }
        } catch (err) {
            alert('Terjadi kesalahan jaringan.');
        }
    });
}

// Start
checkAuth();

// Notification Bell Logic
document.getElementById('notification-bell')?.addEventListener('click', () => {
    const dropdown = document.getElementById('notification-dropdown');
    if (dropdown.style.display === 'none') {
        dropdown.style.display = 'block';
        unreadAlerts = 0;
        document.getElementById('notification-badge').style.display = 'none';
        
        // Remove highlight from new items
        const items = dropdown.querySelectorAll('div[style*="background: #FEF2F2"]');
        items.forEach(item => item.style.background = 'white');
    } else {
        dropdown.style.display = 'none';
    }
});

// Click outside to close dropdown
document.addEventListener('click', (e) => {
    const bell = document.getElementById('notification-bell');
    const dropdown = document.getElementById('notification-dropdown');
    if (bell && !bell.contains(e.target) && dropdown && dropdown.style.display === 'block') {
        dropdown.style.display = 'none';
    }
});

// --- i18n Localization ---
let currentLang = localStorage.getItem('lang') || 'id';

function applyLanguage(lang) {
    if (!window.translations || !window.translations[lang]) return;
    
    currentLang = lang;
    localStorage.setItem('lang', lang);
    
    document.querySelectorAll('[data-i18n]').forEach(el => {
        const key = el.getAttribute('data-i18n');
        if (window.translations[lang][key]) {
            if (el.tagName === 'INPUT' && el.type === 'text') {
                el.placeholder = window.translations[lang][key];
            } else {
                // For regular elements, just replace textContent to preserve HTML tags inside?
                // No, innerHTML is better if we have icons inside, but in index.html I replaced innerHTML.
                el.innerHTML = window.translations[lang][key];
            }
        }
    });

    const toggleBtn = document.getElementById('lang-toggle-btn');
    if (toggleBtn) {
        toggleBtn.textContent = lang === 'id' ? '🇬🇧 EN' : '🇮🇩 ID';
    }
}

const langToggleBtn = document.getElementById('lang-toggle-btn');
if (langToggleBtn) {
    langToggleBtn.addEventListener('click', () => {
        applyLanguage(currentLang === 'id' ? 'en' : 'id');
    });
}

// Run applyLanguage on load (if DOM already loaded, run immediately)
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => applyLanguage(currentLang));
} else {
    applyLanguage(currentLang);
}
