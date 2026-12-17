# ChitPoster AI — Automated Chit Fund Advertisement Generator

Production-ready full-stack web application for automating daily chit fund WhatsApp Status posters while strictly preserving 100% of original text, amounts, logos, photographs, and contact details.

## Architecture

- **Backend**: Python FastAPI + SQLAlchemy + APScheduler + OpenCV & Pillow Image Compositing Engine
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + Framer Motion + Lucide React
- **Database**: SQLite for local development (`backend/chitposter.db`), PostgreSQL-ready via `DATABASE_URL` in `backend/.env`

## Quick Start (Local Development)

### 1. Start the Backend API
```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```

### 2. Start the Frontend Dashboard
```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` and sign in with:
- **Username**: `admin`
- **Password**: `ChitAdmin@2026` (configurable via `ADMIN_USERNAME` / `ADMIN_PASSWORD` in `backend/.env`)

## Key Capabilities

- **100% Content Preservation**: Uses OpenCV LAB masking + Canny edge protection + Smart Poster Template Editor locked regions. Never uses generative AI to redraw posters.
- **Dynamic IST Date & Month Engine**: Automatically computes Current Month and Next Month in `Asia/Kolkata`, handling December → January year rollovers and leap years.
- **Automatic Booked Slot Rules**: `1–10 → 3`, `11–20 → 6`, `21–31 → 9` (customizable in Automation & WhatsApp settings).
- **5 Distinct Daily Themes**: Royal Blue + Gold, Emerald Green + White, Burgundy + Cream, Purple + Silver, Orange + Dark Navy.
- **Image Validation Engine**: Verifies dimensions, `>= 99.5%` foreground pixel fidelity, dynamic region rendering, and OCR verification (when Tesseract is installed).
- **Meta WhatsApp Business Cloud API**: Encrypts access tokens with Fernet, delivers 5 validated images to the owner's WhatsApp chat, tracks message IDs/statuses, prevents duplicate sends, and separates Demo Mode from Live API mode.
