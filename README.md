# IQ_Wave — RF Signal Analysis & Demodulation Platform

Professional SIGINT-grade web application for analyzing raw RF signal captures (HF/VHF/UHF bands stored as `.wav` or `.IQ` files), automatically identifying signal parameters, and reconstructing the original data stream.

---

## Quick Start (Docker)

```bash
git clone <repo>
cd IQ_Wave
cp .env.example .env          # edit secrets if needed
docker compose up --build
```

Then open:
- **Frontend**: http://localhost:5173
- **API docs**: http://localhost:8000/docs

---

## Quick Start (Local Dev)

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run Postgres + Redis (via Docker or native)
docker compose up postgres redis -d

# Apply migrations
alembic upgrade head

# Start API
uvicorn app.main:app --reload --port 8000

# Start Celery worker (separate terminal)
celery -A celery_app worker --loglevel=info
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

---

## Architecture

```
IQ_Wave/
├── frontend/          React 19 + Vite + TypeScript
│   └── src/
│       ├── pages/     DashboardPage, NewAnalysisPage, WorkspacePage, SettingsPage
│       ├── components/
│       │   ├── plots/ WaterfallPlot, ConstellationPlot, PSDPlot
│       │   └── panels/ DetectedParamsPanel, BitstreamView
│       ├── api/       TanStack Query hooks + Axios client
│       └── store/     Zustand (WebSocket job state)
│
├── backend/
│   ├── app/           FastAPI application
│   │   ├── routers/   auth, projects, jobs, analysis, ws, export, sync_words
│   │   ├── models/    SQLAlchemy ORM models
│   │   └── services/  auth_service, redis_service
│   ├── dsp/           ← Framework-agnostic DSP module (pure NumPy/SciPy)
│   │   ├── ingest.py          .wav + .iq file loading, SigMF metadata
│   │   ├── parameter_estimation.py  PSD, spectrogram, modulation classifier
│   │   ├── demodulators.py    FSK/PSK/QAM demodulators
│   │   ├── deinterleavers.py  Block/convolutional/diagonal/pseudo-random
│   │   ├── fec.py             Viterbi (scikit-commpy), Reed-Solomon, LDPC stub
│   │   └── correlator.py      Sync word cross-correlation
│   ├── workers/       Celery tasks (detect, demod, deinterleave, fec, correlate)
│   └── migrations/    Alembic migrations
│
└── docker-compose.yml  postgres + redis + backend + celery + frontend
```

---

## Analysis Pipeline

```
Upload .wav/.iq
    ↓
Detect Parameters (FFT, PSD, modulation classification)
    ↓ WebSocket progress
Demodulate (FSK / PSK / QAM)
    ↓
De-Interleave (block / convolutional / diagonal / pseudo-random)
    ↓
FEC Decode (Viterbi / Reed-Solomon)
    ↓
Correlate (sync word cross-correlation → header/payload segmentation)
    ↓
Export (JSON report / PDF / raw bits)
```

Each stage is a **separate Celery task** — stages can be re-run with different parameters without redoing earlier stages.

---

## API Reference

Full interactive docs at **http://localhost:8000/docs** (Swagger UI).

Key endpoints:

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | JWT login |
| GET | `/api/projects` | List projects |
| POST | `/api/projects/{id}/upload` | Upload signal file (chunked) |
| POST | `/api/projects/{id}/analyze` | Start parameter detection job |
| POST | `/api/projects/{id}/demodulate` | Run demodulation |
| POST | `/api/projects/{id}/deinterleave` | Run de-interleaving |
| POST | `/api/projects/{id}/fec-decode` | Run FEC decoding |
| POST | `/api/projects/{id}/correlate` | Run sync word correlation |
| WS | `/ws/jobs/{job_id}` | Live job progress (WebSocket) |
| GET | `/api/projects/{id}/export/json` | Download JSON report |
| GET | `/api/projects/{id}/export/pdf` | Download PDF report |
| GET | `/api/projects/{id}/export/bits` | Download decoded bitstream |

---

## Supported Signal Formats

| Format | Extension | Notes |
|--------|-----------|-------|
| WAV (stereo I/Q) | `.wav` | L=I, R=Q; any sample rate |
| Raw IQ float32 | `.iq`, `.bin`, `.raw` | Interleaved I,Q float32 |
| Raw IQ int16 | `.iq` | Interleaved, auto-scaled |
| SigMF | `.sigmf-data` + `.sigmf-meta` | Metadata auto-parsed |

---

## Modulation Support

| Modulation | Demodulator | Status |
|-----------|-------------|--------|
| BPSK | Phase discriminator + Costas loop | ✅ |
| QPSK | Phase discriminator + 4th power | ✅ |
| 8PSK | Phase discriminator | ✅ |
| QAM-16 | Rectangular slicer | ✅ |
| QAM-64 | Rectangular slicer | ✅ |
| 2-FSK | Frequency discriminator | ✅ |
| 4-FSK | M-ary frequency discriminator | ✅ |

## FEC Support

| Scheme | Library | Status |
|--------|---------|--------|
| Convolutional + Viterbi | scikit-commpy | ✅ |
| Reed-Solomon | reedsolo | ✅ |
| LDPC | — | 🔶 Stub (returns input) |
# IQ_WAV
