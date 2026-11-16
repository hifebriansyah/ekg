# DETAKITA Holter EKG K1 — Complete Product, Clinical Architecture & UI/UX Design Specification
> **Document Purpose:** Master product specification, clinical workflows, design system tokens, wireframes, and production-ready prompts specifically formatted for **Google Stitch** (and next-generation Generative UI/UX engines) to design medical-grade mobile, telemetry nurse workstations, and enterprise telecardiology interfaces.  
> **Product Brand:** `detakita`  
> **Brand Tagline:** *"Detak jantung, terekam utuh."* (Every heartbeat, recorded in full.)  
> **Intellectual Property:** Registered Patent DJKI Kemenkumham RI — Inventor: Novi Azman, S.T., M.T. & Team  
> **Target Ecosystem:** Cross-Platform Mobile Companion (Flutter / Android) & Enterprise Hospital Web Portal (Node.js / ECharts / CNN-LSTM AI Engine)  
> **Clinical Compliance:** AAMI/AHA Standard, ISO 13485 (Medical Device QMS), ISO 14971 (Risk Management), IEC 60601-1-8 (Medical Alarms), Standar Akreditasi Kemenkes RI (SBAR Handover) & PERKI Guidelines.

---

## 1. Executive Summary & Product Vision

### 1.1 The Clinical Problem
In cardiovascular care, transient arrhythmias such as Paroxysmal Atrial Fibrillation (AFib), premature ventricular contractions (PVCs), and intermittent heart blocks are the leading causes of ischemic strokes and sudden cardiac death. However, standard 10-second hospital ECGs fail to capture over 80% of intermittent arrhythmic episodes.

Conventional ambulatory Holter monitors (GE Healthcare, Philips, Schiller) suffer from major systemic bottlenecks in developing nations:
* **Prohibitive Equipment Costs:** Units cost $3,000–$6,000 USD each, limiting hospital inventory to only 2–5 units per facility.
* **Severe Waiting Queues:** Cardiac patients must wait 2–4 weeks simply to get a 24-hour test scheduled.
* **Nurse Onboarding Friction:** Complex multi-cable attachments (5-12 leads) take 15–25 minutes per patient, with no real-time verification of skin contact impedance before the patient leaves the clinic.
* **Delayed Diagnosis:** Patients must return the recorder in person, wait days for manual technician scrubbing, and return again for physician consultation.
* **High Patient Anxiety:** Confusing interfaces lead to forgotten symptom logging and accidental false alarms during daily activities (e.g. bathing).

### 1.2 The DETAKITA Solution
**DETAKITA Holter EKG K1** revolutionizes ambulatory cardiac monitoring through a streamlined, three-pillar Internet of Medical Things (IoMT) architecture:
1. **Lightweight Sensing Node (Holter K1 Hardware):** Ergonomic pebble-shaped 3-lead recorder with dual medical-grade galvanic isolation (ISO1540 / ISO7763), low power consumption (43.6 mA @ 4.04V, 176 mW, up to 75 hours continuous recording on a 3,000 mAh Li-Po battery), and an integrated tactile orange Patient Event Trigger button.
2. **Resilient Mobile Companion App (Patient & Field Nurse):** Operates on standard smartphones via BLE 5.0 at 250 Hz, encrypted QR medical ticket pairing, local ring-buffering for 100% data retention across cellular blackouts, and an empathetic, calming interface for elderly patients.
3. **Hospital Telemetry Workstation & Clinical Studio (Nurse & Cardiologist):**
   * **Nurse Fast-Intake & Central Fleet Station:** Sub-90-second onboarding, 3-lead anatomical guidance with live impedance verification ($k\Omega$), centralized monitoring for 24+ concurrent outpatients, and SBAR (Situation, Background, Assessment, Recommendation) clinical handover protocol.
   * **Cardiologist Review Studio & AI Engine:** True 25 mm/s millimeter canvas, CNN-LSTM deep learning model (98.7% sensitivity on PhysioNet MIT-BIH AFDB), digital caliper measuring tools, and 1-click Kemenkes/PERKI diagnostic PDF generation.

---

## 2. Design System & Foundational Style Tokens (Stitch Compatible)

The design system combines **Clinical Precision Minimalism** (high data density, tactical high-contrast affordances, strict chromatic discipline) with **Empathetic Patient Usability**.

### 2.1 Material 3 Clinical Color System & Semantic Tokens

```
Canvas & Surface: Sterile cool neutrals to reduce visual fatigue during 12-hour shifts.
Functional Colors: Strictly reserved for clinical significance, lead integrity, and telemetry states.
```

| Token Name | Hex Code | Material 3 Role | Clinical Meaning & Usage | Contrast Ratio |
| :--- | :--- | :--- | :--- | :--- |
| `primary` | `#005A64` | Primary Core | Primary clinical actions, active tabs, focus boundaries | 7.4:1 (WCAG AAA) |
| `primary-container` | `#0B7480` | Primary Container | Clinical brand teal, prominent buttons, verified badges | 4.8:1 (WCAG AA) |
| `on-primary` | `#FFFFFF` | On Primary | High-contrast text on primary buttons | AAA |
| `on-primary-container` | `#B5F4FF` | On Primary Container | Soft cyan text/icons inside dark teal containers | Accessible |
| `secondary` | `#12202B` | Secondary Core | Deep medical navy, screen titles, persistent headers | 14.8:1 on white |
| `surface` | `#F8F9FF` | Surface Base | Sterile clinical background canvas, low glare | Canvas Base |
| `surface-container-lowest` | `#FFFFFF` | Lowest Surface | Elevated card surfaces, diagnostic panels, white modals | Surface Base |
| `surface-container-low` | `#EFF4FF` | Low Container | Subtle module backgrounds, search bars, chip trays | Soft Tint |
| `surface-container` | `#E5EEFF` | Container | Active selection highlights, subtle card dividers | Divider / Pill |
| `surface-container-high` | `#DCE9FF` | High Container | Hover states, secondary action buttons | Interactive |
| `inverse-surface` | `#213145` | Dark Scope Surface | Inset dark navy surface for ECG oscilloscopes & telemetry | Dark Scope |
| `tertiary` | `#005C4F` | Tertiary Action | Lead integrity green, verified telemetry sync, stable data | Safe / Sync |
| `tertiary-container` | `#007766` | Tertiary Container | Optimal impedance indicator ($< 5\ \text{k}\Omega$), verified pills | Safe State |
| `tertiary-fixed` | `#26FEDC` | Telemetry Cyan | Glowing 250 Hz Lead II sweep line, real-time pulse dots | Fluorescent HUD |
| `alert-amber` | `#E07A2F` | Warning / Event | Patient Event Trigger button, motion artifacts, battery < 15% | Warning / Event |
| `error` | `#BA1A1A` / `#EF4444` | Lethal Critical Alert | AFib, Ventricular Tachycardia, Asystole, Leads Detached | High Urgency |
| `error-container` | `#FFDAD6` | Error Background | Alert banner backgrounds, urgent triage card highlights | Urgent Alert |

#### Clinical ECG Grid Tokens (AAMI/AHA Calibration)
* `--ecg-grid-major`: `#FED7AA` (5 mm major grid square = 200 ms horizontal / 0.5 mV vertical)
* `--ecg-grid-minor`: `#FFEDD5` (1 mm minor grid square = 40 ms horizontal / 0.1 mV vertical)
* `--ecg-trace-dark`: `#12202B` (Inset dark navy telemetry oscilloscope surface)
* `--ecg-trace-cyan`: `#00F5D4` / `#26FEDC` (Fluorescent cyan vector path with real-time sweep bar)
* `--ecg-trace-red`: `#DC2626` (Traditional diagnostic red trace on salmon-pink millimeter paper)

### 2.2 Typography Scale & Hierarchy

```
Headlines:        'Plus Jakarta Sans' (Approachable, modern, clear human touch)
Body & Controls:  'IBM Plex Sans' (Systematic legibility, clinical notes, procedures)
Telemetry & Data: 'JetBrains Mono' (Fixed-width tabular numbers mandatory for BPM, intervals, ms)
```

| Text Style | Font Family | Size (px / rem) | Weight | Line Height | Tracking | Usage |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Metric Display** | `JetBrains Mono` | `36px / 2.25rem` | 700 (Bold) | `40px` | `0px` | Real-time Heart Rate (BPM), Counter KPIs |
| **Headline Large** | `Plus Jakarta Sans` | `32px / 2.0rem` | 700 (Bold) | `40px` | `-0.5px` | Workstation hero titles, patient name |
| **Headline Medium**| `Plus Jakarta Sans` | `24px / 1.5rem` | 600 (SemiBold)| `32px` | `-0.2px` | Card headers, modal titles, triage headers |
| **Headline Small** | `Plus Jakarta Sans` | `20px / 1.25rem` | 600 (SemiBold)| `28px` | `0px` | Sub-panel titles, step numbers |
| **Body Large** | `IBM Plex Sans` | `16px / 1.0rem` | 500 (Medium) | `24px` | `0px` | Patient descriptions, SBAR assessments |
| **Body Medium** | `IBM Plex Sans` | `14px / 0.875rem`| 400 (Regular)| `20px` | `0px` | Form inputs, instruction steps, table rows |
| **Body Small** | `IBM Plex Sans` | `12px / 0.75rem` | 400 (Regular)| `16px` | `0px` | Auxiliary metadata, helper notes |
| **Label Large** | `JetBrains Mono` | `18px / 1.125rem`| 600 (SemiBold)| `24px` | `0px` | Timestamps, voltage scales, RM codes |
| **Label Medium** | `JetBrains Mono` | `14px / 0.875rem`| 500 (Medium) | `20px` | `0px` | Caliper intervals ($\Delta t$ ms, $\Delta V$ mV) |
| **Label Small** | `JetBrains Mono` | `12px / 0.75rem` | 500 (Medium) | `16px` | `+0.5px` | Status badges, packet counts, battery % |

### 2.3 Spatial Grid, Radius & Elevation Tokens
* **Base Grid Unit:** `4px` base increment (`0.25rem`) with `8px`, `12px`, `16px`, `24px` layout scales.
* **Corner Radii:**
  * Small (`rounded`): `4px / 0.25rem` (micro-badges, lead tags)
  * Medium (`rounded-lg`): `8px / 0.5rem` (buttons, inputs, status pills)
  * Large (`rounded-xl`): `12px / 0.75rem` (cards, telemetry modules, modals)
  * Full (`rounded-full`): `9999px` (circular pills, avatars, tactile button controls)
* **Depth & Elevation (Tonal Stratification):**
  * Level 0: App Canvas (`#F8F9FF`).
  * Level 1: White Module Panels (`#FFFFFF`) with 1px border (`#E2E8F0`) and subtle ambient tint (`0 1px 3px rgba(18, 32, 43, 0.05)`).
  * Level 2: Inset Telemetry Oscilloscope (`#213145` / `#12202B`) with inner border (`#1A2E3B`).
  * Level 3: Overlays & Tooltips with calibrated shadow (`0 8px 24px rgba(18, 32, 43, 0.12)`).
  * Critical Alert: Flashing dual-ring focus state (`0 0 0 2px #FFFFFF, 0 0 0 4px #EF4444`).

---

## 3. User Personas, Clinical Journeys & Psychology

```
+-----------------------------------------------------------------------------------------------+
| PERSONA A: Ns. Siti Rahma, S.Kep (Telemetry Nurse & Clinic Operator)                          |
| Environment: High-turnover outpatient cardiac clinic; onboards 15-20 Holter patients/shift.  |
| Goals: Onboard each patient in < 90 seconds, verify zero Bluetooth friction, ensure accurate |
|        3-lead placement with verified skin contact impedance before patient leaves.           |
| Pain Points: Confusing manual pairing, noisy signals causing callbacks, messy handovers.      |
| UI/UX Needs: 3-step fast intake, live torso vector map, 24-patient fleet monitor, SBAR tool.  |
+-----------------------------------------------------------------------------------------------+
| PERSONA B: Pak Budi Santoso (58 y/o Ambulatory Cardiac Patient)                                |
| Environment: Out-of-hospital daily routine (office, commuting, resting at home).             |
| Goals: Complete 24h test safely without disrupting daily life; accurately report palpitations. |
| Pain Points: Anxiety of electric shock, fear of detachment, hesitation when taking a shower.  |
| UI/UX Needs: Warm reassurance ("Heart safely monitored"), large touch targets, 1-tap shower    |
|              mode pause, unmissable tactile event trigger.                                    |
+-----------------------------------------------------------------------------------------------+
| PERSONA C: dr. Andi Pratama, Sp.JP (K) (Cardiologist / DPJP)                                  |
| Environment: High-density hospital diagnostic workstation; reviews 20+ recordings daily.      |
| Goals: Comprehensive 24h review in < 3 minutes, confirm paroxysmal AFib / arrhythmias, sign   |
|        official Kemenkes/PERKI diagnostic PDF reports.                                        |
| Pain Points: Clunky navigation through 21.6M points, lack of instant correlation to symptoms. |
| UI/UX Needs: 25 mm/s millimeter paper grid, 24h macro-trend scrubber, beat-by-beat calipers,  |
|              AI arrhythmia jump list, 1-click EMR sync.                                       |
+-----------------------------------------------------------------------------------------------+
```

---

## 4. Complete Information Architecture (IA)

```
                                  DETAKITA IOMT ECOSYSTEM
                                             │
      ┌──────────────────────────────────────┼──────────────────────────────────────┐
      ▼                                      ▼                                      ▼
A. PATIENT MOBILE COMPANION           B. NURSE CLINICAL WORKSTATION          C. CARDIOLOGIST STUDIO
   (Flutter / Android Phone)             (Central Telemetry / Tablet)           (Hospital Diagnostic PC)
   ├── M1: Splash & Role Login           ├── N1: Fast Intake & QR Issuer        ├── W1: Medical SSO Login
   ├── M2: Patient Home Dashboard        │   ├── SIMRS & BPJS Bridge            ├── W2: Executive KPI Hub
   ├── M3: Ticket Scanner & BLE Radar    │   ├── BLE Auto-Detect (K1)           ├── W3: Holter Review Studio
   ├── M4: 3-Lead Electrode Guide        │   └── Thermal Wristband Print        │   ├── 25 mm/s Canvas
   ├── M5: Live Telemetry 250Hz HUD      ├── N2: 3-Lead Topography & $k\Omega$  │   ├── 24h Macro Scrubber
   │   ├── Real-time Rolling Wave        │   ├── Anatomical Torso Map           │   ├── Digital Calipers
   │   ├── Dynamic BPM Pulse             │   ├── Lead II Einthoven Vector       │   └── 0.5-40Hz Filter
   │   └── Orange Event Button           │   └── Pre-flight Checklist           ├── W4: AI Arrhythmia Engine
   ├── M6: Symptom Logger Modal          ├── N3: Fleet Monitor (24 Pasien)      │   ├── Poincaré Scatter
   ├── M7: Shower Mode ("Jeda Mandi")    │   ├── Triage KPI Banner (Sinus/AFib) │   └── Burden Meter (%)
   └── M8: Completion & Return Guide     │   └── High-Density Telemetry Cards   ├── W5: DPJP EMR Notes
                                         └── N4: Alarm Log & SBAR Handover      └── W6: Diagnostic PDF (A4)
                                             ├── Priority Triage Feed
                                             └── SBAR Escalation to DPJP
```

---

## 5. Screen-by-Screen UI/UX Specifications & Blueprints

### 5.1 Nurse Clinical Workstation Screens (Web & Tablet)

---

#### Screen N1: Penerbitan Sesi & Cetak Tiket QR Pasien (Nurse Fast-Intake)
* **Clinical Purpose:** Reduce patient onboarding time from 15 minutes to under 90 seconds. Integrates SIMRS patient lookup, proximity BLE device pairing, and instant thermal ticket generation.
* **Layout Structure:**
  * **Top Clinical Context Bar:** Hospital branding (`RS Jantung Harapan Kita`), active shift indicator (`Shift Pagi-01 • 07:00 - 15:00 WIB`), gateway sync status (`Optimal • 94% Buffer Aman`).
  * **3-Step Guided Intake Stepper:**
    * `Langkah 1: Verifikasi Pasien & DPJP`
    * `Langkah 2: Pilih K1 & Durasi Preskripsi`
    * `Langkah 3: Cetak Tiket QR`
  * **Section 1 — Data Pasien & DPJP Kardiologi:**
    * Rapid search bar with barcode scanner support: `"Scan Barcode No. RM / Masukkan NIK..."`.
    * Verified Patient Card: Name (`Bpk. Budi Santoso`), RM (`CC-2026-0982`), NIK, BPJS Active badge, and preliminary clinical referral diagnosis (`Unexplained Syncope & Paroxysmal Palpitation - ICD-10: R55 / I49.8`).
    * Attending Cardiologist (DPJP) selector with clinical snapshot (`dr. Andi Pratama, Sp.JP (K)`).
  * **Section 2 — Konfigurasi Peranti Holter K1 & Preskripsi:**
    * **Proximity BLE Auto-Detect Deck:** Automatically discovers nearby K1 hardware via Bluetooth Low Energy.
    * Selected Device Card: `CardioGuardian S3 / DETAKITA-K1-SN0842` (Battery: 100%, RSSI: -42 dBm [Sangat Kuat], Status: Siap Digunakan).
    * Recording Duration Chips: `24 Jam (Standar)`, `48 Jam`, `72 Jam (Extended)`.
    * Sampling Frequency: Locked at `250 Hz (Lead II Standard)`.
    * Cloud Sync Interval: `5 Detik (Default Ambulatory)` or `1 Detik (High Surveillance)`.
  * **Section 3 — Action & Thermal Ticket Print Preview:**
    * Button: `"Terbitkan Sesi & Cetak Tiket QR Pasien"`.
    * Thermal print format sized for patient wristband or A5 medical envelope with encrypted session token, patient demographics, and doctor QR code.

---

#### Screen N2: Panduan Pemasangan & Verifikasi Impedansi Elektrode 3-Lead
* **Clinical Purpose:** Guide the nurse or patient in placing electrodes on exact Lead II anatomical landmarks and verify skin-contact impedance ($k\Omega$) before the patient departs.
* **Layout Structure (2-Column Medical Split):**
  * **Active Patient Context Bar:** Patient name, RM number, assigned device serial (`DETAKITA-K1-SN0842`), procedure, battery level (`100% LiFePO4`), and status pill: `Tahap Verifikasi Kontak Sinyal`.
  * **Left Column — Topografi Penempatan 3-Lead (Anatomical Map):**
    * Dark navy stylized torso visualization panel (`#213145`) with telemetry grid background.
    * Anatomical chest contour with clavicle, sternum, and ribcage landmark lines.
    * Modified Einthoven Triangle vector overlays:
      * **RA (Putih / Negatif):** Infraclavicular fossa kanan (bawah tulang selangka kanan).
      * **LA (Hitam / Ground):** Infraclavicular fossa kiri (bawah tulang selangka kiri).
      * **LL (Merah / Positif):** Intercostal 6–7 tulang rusuk kiri bawah (garis aksila anterior).
      * **Lead II Vector:** Prominent glowing fluorescent cyan line (`#26FEDC`) connecting RA to LL representing the primary diagnostic vector.
  * **Right Column — Verifikasi Sinyal & Impedansi Real-Time:**
    * **Live 250Hz Oscilloscope Canvas:** Inset dark monitor displaying real-time Lead II trace, dynamic heart rate (`76 BPM`), paper speed `25 mm/s`, gain `10 mm/mV`.
    * **Signal Quality Metrics Strip:**
      * Signal-to-Noise Ratio (SNR): `29.4 dB (Sangat Bersih)`.
      * Baseline Wander: `< 0.08 mV (Stabil)`.
      * Muscle Artifact Noise: `< 12 uV RMS (Minimal)`.
    * **Per-Lead Skin Contact Impedance Meter ($k\Omega$):**
      * RA Contact: `2.4 kOhm` (Optimal - Hijau).
      * LA Contact: `1.9 kOhm` (Optimal - Hijau).
      * LL Contact: `2.1 kOhm` (Optimal - Hijau).
      * *(Threshold: Green < 5 kOhm, Amber 5-10 kOhm, Red > 10 kOhm / Disconnected).*
    * **Pre-Flight Nurse Safety Checklist:**
      * [x] Kulit dibersihkan dengan alcohol swab & dikeringkan.
      * [x] Perekat elektroda merekat kuat tanpa rongga udara.
      * [x] Kabel lead terfiksasi dengan strain-relief clip.
      * [x] Uji tekan tombol keluhan fisik (LED oranye berkedip 1x).
    * **Primary Action CTA:** Full-width Teal button (`#005A64`): `"Konfirmasi Pemasangan & Mulai Perekaman 24 Jam"`.

---

#### Screen N3: Stasiun Pemantauan Telemetri Sentral (Fleet Monitor 24 Pasien)
* **Clinical Purpose:** Enable telemetry nurses to monitor up to 24 concurrent ambulatory outpatients on a single screen with automated alert prioritization.
* **Layout Structure:**
  * **Top Institutional Bar:** `RS Jantung Harapan Kita - Stasiun Telemetri Sentral`, live telemetry badge `250Hz Streaming (Latensi 34ms)`, emergency `Code Blue` dispatch button, and nurse shift card (`Ns. Siti Rahma, S.Kep`).
  * **Clinical Triage Summary KPI Banner:**
    * `Total Pasien Aktif`: `24`
    * `Normal Sinus`: `19` (79.2% stabil, hijau)
    * `Keluhan / Gejala`: `3` (Event tombol pasien baru, amber)
    * `Kritis / Aritmia`: `1` (Paroxysmal AFib, merah berkedip)
    * `Mode Jeda Mandi`: `1` (Countdown aktif, abu-abu/ungu)
  * **Search & Quick-Filter Ribbon:**
    * Search input for patient name, RM number, or room/bed.
    * Filter Pills: `Semua Pasien (24)`, `Butuh Tindakan (4)`, `⚠️ Keluhan Baru (3)`, `Baterai < 20% (1)`, `Sinyal Buruk (0)`.
  * **High-Density Multi-Patient Telemetry Grid (4x6 or 2x4 responsive cards):**
    * **Card Anatomy:**
      * **Header:** Patient name, age, RM number, room or outpatient badge, DPJP doctor name.
      * **Live Vital Center:** Heart rate in `metric-display` font (`76 BPM`), rhythm tag (`Sinus Normal`), and miniature rolling ECG sparkline waveform strip.
      * **Hardware Health Bar:** Battery percentage (`🔋 84%`), BLE RSSI (`📶 -62 dBm`), packet loss counter (`0%`), remaining time (`18j 42m`).
      * **Triage Footer:** Quick action button (`Buka Studio EKG`) and event indicators (`⚠️ 1 Keluhan 14:22`).
    * **Visual Urgency Ring States:**
      * *Critical Red Ring (pulsing):* Acute arrhythmias (e.g. Bpk. Hendra Gunawan, 138 BPM AFib, red border, action: `Intervensi Segera`).
      * *Warning Amber Ring:* Patient pressed event button (e.g. Ibu Ratna Dewi, 112 BPM, action: `Review Keluhan`).
      * *Paused Gray/Purple:* Shower Mode active with remaining countdown timer (alarms temporarily silenced).
      * *Stable Green Border:* Normal ambulatory recording.

---

#### Screen N4: Log Alarm, Keluhan Pasien & Intervensi Perawat (SBAR Protocol)
* **Clinical Purpose:** Manage incoming clinical alarms, triage patient symptom button presses, and execute standardized hospital handover communication (SBAR).
* **Layout Structure (2-Column Split):**
  * **Top Metrics Ribbon:** Incident counters (`Kritis: 2`, `Butuh Intervensi: 3`, `Terverifikasi/Selesai: 13`), urgency filter pills (`Semua`, `Kritis`, `Sedang`, `Normal`), DPJP dropdown filter, time window filter, and `Audio Beep Alarm Toggle`.
  * **Left Column (8 Columns) — High-Density Triage Feed:**
    * Chronological list of clinical incidents with severity badges:
      * **Item 1 (Critical Red):** `AI CRITICAL ALERT: Paroxysmal AFib (HR 142 BPM)` on patient Hendra Gunawan (62th). Shows exact timestamp (`14:38:10`), duration (`42s`), and a 5-second miniature ECG strip highlighting irregular RR intervals and absence of P-waves.
      * **Item 2 (Warning Amber):** `EVENT PASIEN: Dada Berdebar & Pusing` on patient Budi Santoso (58th). Shows timestamp (`14:22:05`), activity context (`Sedang Berjalan`), and ECG rhythm strip (`Sinus Takikardia 118 BPM`).
      * **Item 3 (Hardware Alert):** `LEAD DETACHED: Elektroda LL Terlepas` on patient Maria Ulfah.
  * **Right Column (4 Columns) — SBAR Clinical Handover Protocol Form:**
    * Formal hospital accreditation tool for nurse-to-cardiologist escalation:
      * **S (Situation):** *"Bpk. Hendra Gunawan (Aster 302, RM: CC-2026-0811) mengalami episode AFib akut pada pukul 14:38 WIB dengan laju nadi 142 BPM."*
      * **B (Background):** *"Pasien masuk dengan riwayat PJK dan hipertensi. Mendapat terapi Bisoprolol 5mg. Pemantauan Holter 24h dimulai pagi ini."*
      * **A (Assessment):** *"Irama EKG menunjukkan fibrilasi atrium respon ventrikel cepat, gelombang f ireguler, interval RR tidak teratur. Pasien mengeluh sesak ringan."*
      * **R (Recommendation):** *"Mohon evaluasi dokter untuk titrasi obat atau pemberian antikoagulan/antiaritmia Cito."*
    * **Action Controls:**
      * Primary CTA: `"Kirim Konsultasi Cito ke DPJP (dr. Andi)"` (via encrypted hospital SMS/WhatsApp & EMR notification).
      * Secondary Button: `"Tandai Sudah Diintervensi"` (moves card to resolved ledger).
      * Emergency Button: `"Eskalasi Code Blue"` (for ventricular fibrillation / asystole).

---

### 5.2 Patient Mobile Companion Screens (Flutter / Android)

---

#### Screen M1: Onboarding, Splash & Authentication
* Dual-role gate: `Pasien (Patient)` vs `Staf Medis / Perawat (Staff)`.
* Simple single input for `No. Rekam Medis (RM)` or `No. WhatsApp / HP` with one-time OTP.
* Quick-access demo button (`🚀 Masuk Mode Demo`) for instant testing.
* Bilingual toggle: `Bahasa Indonesia 🇮🇩` / `English 🇬🇧`.

---

#### Screen M2: Patient Home Dashboard (Pre-Monitoring)
* Warm greeting: *"Halo, Pak Budi Santoso 👋"*.
* Attending cardiologist card with doctor photo and hospital accreditation: *"dr. Andi Pratama, Sp.JP (K) - RS Jantung Harapan Kita"*.
* Large hero CTA: Pulsing button *"Mulai Pemantauan Holter (Scan Tiket QR)"*.
* 3-step illustrated patient checklist: (1) Cara pakai, (2) Jaga tetap kering, (3) Cara tekan tombol keluhan.
* 24-hour emergency hospital hotline card (*1500-888*).

---

#### Screen M3: Medical QR Ticket Scanner & BLE Radar
* Top: Camera viewfinder targeting encrypted session QR code from the clinic wristband.
* Bottom: Concentric BLE radar waves auto-discovering nearby `CardioGuardian-S3 / detakita K1`.
* Instant visual checkmark and gentle haptic vibration upon handshake.

---

#### Screen M4: Live Ambulatory Telemetry HUD (24h Active Recording)
* Hero Card: Dark navy gradient surface (`#0A192F` to `#12202B`) with rounded corners (20px).
* Centered pulsing red heart icon inside glowing ring with dynamic bold heart rate (`76 BPM`) in `JetBrains Mono`.
* Smooth continuous single-lead ECG rhythm waveform strip sweeping horizontally over faint salmon-pink millimeter grid lines.
* Two-column session metrics card: Remaining time (`23:45:10`) and Samples transmitted (`1,450,200`).
* **Unmissable Orange Event Button:** Large rounded button (`#E07A2F`, 56px height): *"⚠️ CATAT KELUHAN (DADA BERDEBAR / NYERI)"*.
* Secondary action pills: *"⏸️ Jeda Mandi (30 Mnt)"* and *"⏹️ Selesaikan Sesi"*.
* Bottom reassuring message: *"🛡️ Jantung Anda sedang dipantau secara aman oleh dr. Andi Sp.JP"*.

---

#### Screen M5: Patient Symptom Logger Modal (Bottom Sheet)
* Triggered by tapping the on-screen orange button OR pressing the physical orange tactile button on the Holter K1 hardware.
* Instant timestamp capture down to milliseconds (`14:22:05.420`).
* Large selectable symptom chips (48px touch targets for elderly hands):
  * 💓 `Dada Berdebar`
  * ⚡ `Nyeri / Tertusuk`
  * 🌀 `Pusing / Melayang`
  * 😮‍💨 `Sesak Napas`
  * 💤 `Kelelahan Mendadak`
* Activity context selector: `Duduk/Istirahat`, `Berjalan/Tangga`, `Bekerja`, `Emosi/Stres`.
* Optional 15-second voice memo recording for elderly patients unable to type.

---

#### Screen M6: Shower Mode ("Jeda Mandi") Countdown
* Amber water-droplet icon with 30-minute circular countdown timer (`28:40 tersisa`).
* Halts false "Leads Off" alerts while the patient showers.
* Large Teal CTA: `"▶️ Lanjutkan Pemantauan Holter Sekarang"`.

---

#### Screen M7: Session Completion Summary & Device Drop-Off
* Completion celebration badge: `"Perekaman 24 Jam Berhasil!"`.
* Metrics: `24 Jam 02 Menit`, `21.600.000 Sampel Terkirim`, `0% Paket Hilang`, `3 Keluhan Ditandai`.
* Drop-off instructions: Return device to the cardiac clinic by 10:00 AM tomorrow.

---

### 5.3 Cardiologist Diagnostic Workstation Screens (Web Workstation)

---

#### Screen W1: Enterprise Medical Portal Login
* Split-screen layout. Left panel features glowing 3D rendering of Holter K1 with clinical certifications (ISO 13485, ISO 14971, DJKI Patent). Right panel provides role-based login (DPJP Cardiologist, Nurse, Hospital Admin).

---

#### Screen W2: Executive Cardiology Command Center & KPI Hub
* Executive KPI metrics: Total examinations (`1,482`), AI Model Accuracy (`98.7% Sensitivitas`), Active live streams (`24 Pasien`), Average review time (`2.8 Menit / Rekaman 24 Jam`).

---

#### Screen W3: Advanced Holter Review Studio (The Flagship 25 mm/s Workstation)
* Top Studio Header: Patient demographics, date, DPJP name, quick tools (`⏸️ Jeda/Ukur`, `🩺 Filter 0.5-40Hz`, `📐 Kaliper On`, `⬇️ Export CSV`, `🖨️ Cetak PDF`).
* **Holter Timeline Navigation Bar:** Minute scrubber (`Menit 14:22 / 1440`), Event jump dropdown (`⚡ 14:22 Pasien: Dada Berdebar | 🚨 18:40 AI: AFib`), and zoom presets (`5s [25 mm/s]`, `10s`, `30s`, `60s`).
* **Collapsible 24-Hour Macro Heart Rate Trend:** Full-day line chart (00:00 to 24:00) with red shaded arrhythmia zones; clicking any point instantly jumps to that exact minute.
* **The Clinical Millimeter Canvas:** True pink/salmon millimeter grid paper (`#FED7AA` / `#FFEDD5`) calibrated at 25 mm/s and 10 mm/mV.
* **Electronic Caliper Tool:** Dual turquoise measuring crosshairs measuring RR intervals in milliseconds and displaying instantaneous heart rate ($\text{BPM} = 60{,}000 / \Delta t$).
* **Clinical Interpretation Drawer:** AI summary pre-fill, doctor's diagnostic impression editor, and 1-click official PDF export.

---

#### Screen W4: AI Arrhythmia Classifier & Poincaré Plot
* Poincaré plot ($RR_n$ vs $RR_{n+1}$) illustrating fan-shaped AFib clusters vs tight normal sinus clusters.
* Arrhythmia burden meter and physician confirmation toggles (`✅ Konfirmasi AI` / `❌ False Positive`).

---

#### Screen W5: Diagnostic Cardiology PDF Report (Print-Optimized A4)
* A4 formal clinical report conforming to Kemenkes & PERKI standards:
  1. Hospital Accredited Letterhead & Patent accreditation badge.
  2. Patient Demographics & Test Details.
  3. Executive Diagnostic Summary Badge.
  4. Heart Rate Metrics Table (Min, Max, Mean, Pauses > 2.0s, PVCs).
  5. Patient Symptoms Correlation Log Table.
  6. Three representative 10-second 25 mm/s ECG strips (Baseline, Max HR, Worst Arrhythmia).
  7. Cardiologist Signature, SIP Number, and Digital Verification QR Code.

---

## 6. Clinical Protocols, Hardware Synchronization & Heuristics

### 6.1 SBAR Clinical Communication Standard
To comply with hospital accreditation (KARS / JCI / Kemenkes), the nurse station enforces the **SBAR protocol** whenever an alert is escalated to the cardiologist:
$$\text{SBAR} = \text{Situation} + \text{Background} + \text{Assessment} + \text{Recommendation}$$
This standard eliminates ambiguous telephone orders and ensures every critical arrhythmia receives immediate, documented medical action.

### 6.2 Pre-Flight Signal Impedance & Noise Thresholds
Before a patient leaves the outpatient clinic, Screen N2 requires:
* Skin-contact impedance: $Z_{\text{contact}} < 5.0\ \text{k}\Omega$ across all 3 leads.
* Signal-to-Noise Ratio: $\text{SNR} > 25.0\ \text{dB}$.
* Baseline wander: $< 0.15\ \text{mV}$ peak-to-peak.
* High-frequency muscle artifact: $< 15\ \mu\text{V}$ RMS.

### 6.3 Dual Event Button Hardware Sync
* Pressing the physical orange tactile button on the Holter K1 hardware sends an immediate BLE interrupt packet (`0xEE`).
* The mobile app vibrates, logs the exact hardware timestamp, and opens Screen M5.
* The cloud web server places an immutable event marker pin on the cardiologist's review canvas and notifies the nurse station.

---

## 7. Ready-to-Use Prompts for Google Stitch

Copy and paste these exact prompts into **Google Stitch**:

### Stitch Prompt 1: Nurse Fast-Intake & QR Ticket Generator (Screen N1)
```text
Design a responsive enterprise web portal screen for a hospital telemetry nurse onboarding an ambulatory cardiac Holter patient called "detakita Nurse Fast-Intake".
Dimensions: Desktop Wide (1440 x 900 px).
Color Palette: Surface base (#F8F9FF), primary clinical teal (#005A64), primary container (#0B7480), deep medical navy (#12202B), safe green (#007766).
Top Bar: Title "RS Jantung Harapan Kita - Stasiun Telemetri Sentral", nurse shift badge "Shift Pagi-01 (07:00 - 15:00 WIB) - Ns. Siti Rahma", gateway sync "Optimal (94% Buffer Aman)".
Stepped Process Bar: 3 steps: "1. Data Pasien & DPJP" (Active), "2. Pilih K1 & Durasi", "3. Cetak Tiket QR".
Section 1 - Data Pasien:
- Rapid search bar with barcode scan icon: "Scan Barcode No. RM / Masukkan NIK...".
- Verified patient card: "Bpk. Budi Santoso (58 Thn / Laki-laki)", RM "CC-2026-0982", BPJS Active badge, and referral note "Unexplained Syncope & Paroxysmal Palpitation (ICD-10: R55 / I49.8)".
- DPJP selector showing doctor photo, name "dr. Andi Pratama, Sp.JP (K)", and clinic "Poli Aritmia Lt. 2".
Section 2 - Konfigurasi Peranti Holter K1:
- Proximity BLE auto-detect card: Selected unit "CardioGuardian S3 / DETAKITA-K1-SN0842" with 100% battery badge, RSSI -42 dBm (Sangat Kuat), and status "Siap Digunakan".
- Prescription chips: Duration [ 24 Jam (Standar) ] [ 48 Jam ] [ 72 Jam ], Frequency "250 Hz (Lead II Standard)", Sync "5 Detik".
Section 3 - Action & Print Preview:
- Thermal print preview box displaying wristband/ticket with patient QR code.
- Primary CTA button in deep teal (#005A64): "Terbitkan Sesi & Cetak Tiket QR Pasien".
Aesthetic: Medical-grade, crisp borders (#E2E8F0), compact spacing, zero visual clutter.
```

### Stitch Prompt 2: 3-Lead Electrode Placement & Impedance Verification (Screen N2)
```text
Design a high-precision medical workstation screen for verifying 3-lead Holter ECG electrode placement and skin impedance called "detakita Lead Verification".
Dimensions: Desktop Wide (1440 x 900 px).
Active Patient Header: Patient "Budi Santoso (58 Thn / RM: CC-2026-0982)", Device "DETAKITA-K1-SN0842", Procedure "24h Holter EKG", Battery "100%", Status "Tahap Verifikasi Kontak Sinyal".
Left Column (Torso Map):
- Dark navy container (#213145) with faint coordinate grid lines.
- Medical chest/torso outline showing modified Einthoven Triangle:
  - White electrode on upper right chest: "RA (Putih) - Infraclavicular Kanan"
  - Black electrode on upper left chest: "LA (Hitam) - Infraclavicular Kiri"
  - Red electrode on lower left ribcage: "LL (Merah) - Intercostal 6-7 Kiri"
  - Glowing fluorescent cyan vector line (#26FEDC) connecting RA to LL indicating primary Lead II vector.
Right Column (Signal & Impedance Telemetry):
- Real-time oscilloscope strip: Inset dark surface displaying live 250Hz Lead II ECG waveform, heart rate "76 BPM", speed "25 mm/s", gain "10 mm/mV".
- Signal metrics: "SNR: 29.4 dB (Sangat Bersih)", "Baseline Wander: < 0.08 mV", "Noise: < 12 uV RMS".
- Per-lead impedance meters:
  - RA: "2.4 kOhm (Optimal)" in green
  - LA: "1.9 kOhm (Optimal)" in green
  - LL: "2.1 kOhm (Optimal)" in green
- Pre-flight checklist: 4 checked items (skin cleaned with alcohol, firm adhesion, strain-relief clip locked, event button tested).
- Bottom Action: Full-width Teal button (#005A64): "Konfirmasi Pemasangan & Mulai Perekaman 24 Jam".
Aesthetic: Clinical precision, authentic medical instrumentation, dark/light contrast.
```

### Stitch Prompt 3: Central Telemetry Station 24-Patient Fleet Monitor (Screen N3)
```text
Design a dense, responsive hospital telemetry fleet monitoring station for nurses called "detakita Central Fleet Monitor".
Dimensions: Desktop Wide (1440 x 900 px).
Top Navigation: Logo "detakita Holter Core", hospital "RS Jantung Harapan Kita", live badge "● 250Hz Streaming (Latensi 34ms)", emergency red button "Code Blue", nurse shift "Ns. Siti Rahma, S.Kep".
Triage KPI Summary Row:
- Card 1: "Total Pasien: 24"
- Card 2: "Normal Sinus: 19 (79.2% Stabil)" in green
- Card 3: "Keluhan Pasien: 3 (Event Tombol)" in amber
- Card 4: "Kritis / Aritmia: 1 (AFib Paroksismal)" in red with pulsing dot
- Card 5: "Mode Jeda Mandi: 1 (Countdown Aktif)" in purple
Search & Filter Controls:
- Search input: "Cari nama pasien, No. RM, atau kamar..."
- Filter pills: [ Semua Pasien (24) ] [ Butuh Tindakan (4) - Red ] [ ⚠️ Keluhan Baru (3) - Amber ] [ Baterai < 20% ]
Patient Card Grid (High-density 4-column card grid):
Card 1 (Critical Red Border):
- Patient "Hendra Gunawan (62th / RM: CC-2026-0811)", badge "🚨 AI CRITICAL: AFIB DETECTED".
- Heart rate "138 BPM", animated irregular ECG sparkline, battery 78%, action button "Intervensi / Panggil DPJP".
Card 2 (Warning Amber Border):
- Patient "Ratna Dewi (54th / RM: CC-2026-0792)", badge "⚠️ KELUHAN PASIEN (14:22)".
- Heart rate "112 BPM (Takikardia)", action button "Review Keluhan".
Card 3 (Shower Mode):
- Patient "Ahmad Fauzi (60th)", badge "Mode Jeda Mandi", countdown "24:15 tersisa", alarms silenced.
Card 4 (Normal Sinus):
- Patient "Budi Santoso (58th)", badge "Normal Sinus", heart rate "76 BPM", battery 88%, RSSI -58 dBm, action "Buka Studio".
Aesthetic: Professional hospital monitoring station (Philips IntelliVue style), high data density, zero clutter.
```

### Stitch Prompt 4: Nurse Alarm Log & SBAR Handover Tool (Screen N4)
```text
Design a hospital nurse alarm management and SBAR clinical handover workstation screen for "detakita".
Dimensions: Desktop Wide (1440 x 900 px).
Top Controls: Incident metrics (Kritis: 2, Butuh Intervensi: 3, Selesai: 13), urgency filter buttons, DPJP filter "dr. Andi, Sp.JP", audio beep toggle "Aktif", and refresh button.
Left Column (8 Columns - Triage Feed):
- Item 1 (Critical Red): "AI CRITICAL ALERT: Paroxysmal AFib (HR 142 BPM)" on patient Hendra Gunawan. Timestamp "14:38:10", room "Aster 302", duration "42s", with a 5-second miniature ECG strip showing irregular rhythm.
- Item 2 (Warning Amber): "EVENT PASIEN: Dada Berdebar" on patient Budi Santoso. Timestamp "14:22:05", activity "Sedang Berjalan", ECG rhythm "Sinus Takikardia 118 BPM".
Right Column (4 Columns - SBAR Handover Form):
- Card Title: "Protokol Komunikasi Klinis SBAR (Eskalasi ke DPJP)"
- Field S (Situation): "Bpk. Hendra Gunawan mengalami AFib akut pukul 14:38 WIB (HR 142 BPM)."
- Field B (Background): "Riwayat PJK & hipertensi, terapi Bisoprolol 5mg."
- Field A (Assessment): "Irama AFib respon ventrikel cepat, gelombang f ireguler, pasien mengeluh sesak."
- Field R (Recommendation): "Mohon evaluasi dokter untuk titrasi obat atau terapi Cito."
- Action Buttons:
  - Primary button: "Kirim Konsultasi Cito ke DPJP (dr. Andi)" in deep teal (#005A64).
  - Secondary button: "Tandai Sudah Diintervensi".
  - Emergency red button: "Eskalasi Code Blue".
Aesthetic: Clinical governance, high-contrast alerts, standardized hospital accreditation workflow.
```

### Stitch Prompt 5: Mobile Ambulatory ECG Live HUD (Screen M4)
```text
Design a modern, clinical-grade mobile application screen in Flutter/Material 3 for a 24-hour ambulatory cardiac Holter monitor called "detakita".
Dimensions: Mobile Portrait (390 x 844 px).
Theme: Deep navy background (#0A192F), clean clinical teal (#0B7480), vibrant cyan (#3BD6C6) accents, and slate card surfaces.
Top App Bar: Live status pill "● TELEMETRI 250Hz LIVE", Lead II badge, Bluetooth icon, battery level pill "🔋 88%", and language toggle "ID".
Hero Section: Elevated cardiac monitor HUD with navy gradient (#0F2438 to #0A192F) and rounded corners (20px). Centered pulsing red heart icon, large bold 44px heart rate number "76 BPM" in JetBrains Mono, and continuous single-lead ECG rhythm waveform strip sweeping horizontally over faint salmon-pink millimeter grid lines.
Middle Section: Clean white card with 2 columns: Sisa Waktu Sesi "23:45:10" and Total Sampel "1,450,200", signal quality "99.8% (Optimal)".
Floating Action: Unmissable rounded orange button (#E07A2F, 56px height) with warning icon: "⚠️ CATAT KELUHAN (DADA BERDEBAR / NYERI)".
Secondary Actions: "⏸️ Jeda Mandi (30 Mnt)" in amber outline, and "⏹️ Selesaikan Sesi" in gray outline.
Bottom Footer: Reassuring message: "🛡️ Jantung Anda sedang dipantau secara aman oleh dr. Andi Sp.JP".
Aesthetic: Calming, trustworthy, accessible for elderly cardiac patients, high readability, WCAG AAA contrast.
```

### Stitch Prompt 6: Cardiologist Holter Review Studio (Screen W3)
```text
Design an advanced clinical Holter ECG Review Studio web interface for cardiologists.
Dimensions: Desktop Full HD (1920 x 1080 px).
Color Palette: Dark navy headers (#12202B), authentic pink/salmon ECG millimeter grid (#FED7AA / #FFEDD5), high-contrast black/red trace, clinical teal controls.
Top Studio Header: Patient "Budi Santoso (58 thn / RM: CC-2026-0982)", Date "16 Nov 2026", DPJP "dr. Andi Pratama, Sp.JP (K)". Quick actions: "⏸️ Jeda", "🩺 Filter 0.5-40Hz [ACTIVE]", "📐 Kaliper Digital [ON]", "⬇️ Export CSV", "🖨️ Cetak PDF Resmi".
Timeline Navigation: Minute scrubber "Menit 14:22 / 1440", Event jump dropdown ("⚡ 14:22 Pasien Berdebar", "🚨 18:40 AI AFib"), Zoom presets (5s, 10s, 30s, 60s).
Macro Trend Line: Collapsible 24-hour heart rate trend chart (00:00 to 24:00) with red shaded arrhythmia zones and clickable needle.
Main ECG Waveform Viewer: Authentic medical pink millimeter grid paper (25 mm/s speed, 10 mm/mV gain). Lead II 250Hz trace. Dual turquoise digital caliper crosshairs showing "RR = 820 ms | Heart Rate = 73.1 BPM". Event annotation pins at 14:22 and 18:40.
Bottom Section: AI Diagnostic Summary drawer, cardiologist clinical impression text area, and action button "Simpan ke Rekam Medis & Cetak Laporan PDF".
Aesthetic: Clinical precision, authentic medical paper, modern SaaS controls, high diagnostic clarity.
```

---

## 8. Summary of Project Workspace Resources & Live Assets

All screens and specifications in this document map directly to existing code and UI implementations in the workspace:
* **Nurse Experience Reference UI & Screens:** `d:\ekgbaru\stitch_nurse_experience\`
  * `panduan_pemasangan_verifikasi_impedansi_elektrode_3_lead\code.html` & `screen.png` (Screen N2)
  * `penerbitan_sesi_cetak_tiket_qr_pasien_nurse_fast_intake\code.html` & `screen.png` (Screen N1)
  * `stasiun_pemantauan_telemetri_sentral_fleet_monitor_24_pasien\code.html` & `screen.png` (Screen N3)
  * `log_alarm_keluhan_pasien_intervensi_perawat\code.html` & `screen.png` (Screen N4)
  * `clinical_telecardiology_system\DESIGN.md` (Full M3 Design Tokens & CSS Specification)
* **Flutter Mobile Companion App:** `d:\ekgbaru\ekg_flutter\`
  * `lib\screens\dashboard_screen.dart` (Patient Home & Prescription Overview)
  * `lib\screens\recording_screen.dart` (Live 250Hz HUD, BLE Radar & Event Handlers)
  * `lib\screens\scanner_screen.dart` (QR Ticket Scanner & Pairing)
  * `lib\screens\login_screen.dart` (Onboarding & Authentication)
* **Hospital Enterprise Web Portal:** `d:\ekgbaru\webserver\public\`
  * `index.html` (Enterprise Web Workstation & Holter Review Studio)
  * `script.js` (ECharts 25 mm/s Millimeter Canvas, Digital Calipers, Filter Engine)
  * `style.css` (Complete Design System Tokens, CSS Variables & Layout Rules)
  * `report.html` (Print-Ready Diagnostic Cardiology PDF Template)
* **AI & Clinical Benchmark Engine:** `d:\ekgbaru\ml_engine\`
  * `evaluate_heuristic_validation.py` (Heuristic validation against PhysioNet)
  * `run_channel_diagnostics.py` (Lead II signal quality metrics & SNR diagnostics)
* **Regulatory, Patent & Clinical Manuals:**
  * `PROPOSAL_IP_FINANCING_DETAKITA.md` (Patent Claims, Hardware Specifications, Battery Metrics)
  * `BUKU_PANDUAN_PENGGUNAAN_DETAKITA.html` (Official Holter K1 Patient User Manual)
  * `DOKUMEN_MANAJEMEN_RISIKO_HOLTER_EKG.html` (ISO 14971 Clinical Risk Management)
