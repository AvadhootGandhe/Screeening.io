# Screening.IO — Setup & Usage Guide

## 📁 Project Structure

```
screening-io/
├── backend/
│   ├── api/
│   │   └── main.py          ← FastAPI app (entry point)
│   ├── scraper/
│   │   └── company_scraper.py
│   ├── parser/
│   │   ├── resume_parser.py
│   │   └── jd_parser.py
│   ├── github/
│   │   └── github_analyzer.py
│   ├── ai/
│   │   └── gemini_analyzer.py
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── index.html           ← Single-file UI, open in browser
```

---

## ⚙️ Prerequisites

- Python 3.10 or newer
- pip
- A modern browser (Chrome, Firefox, Edge)
- Internet connection (for scraping, GitHub API, Gemini)

---

## 🔑 API Keys Required

| Key | Where to get it | Required? |
|-----|----------------|-----------|
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/app/apikey) | ✅ Yes |
| `GITHUB_TOKEN` | [GitHub Settings → Tokens](https://github.com/settings/tokens) (classic, read-only) | Optional (prevents rate limiting) |

---

## 🚀 Backend Setup

### 1. Navigate to the backend directory

```bash
cd screening-io/backend
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Activate it:
# On macOS/Linux:
source venv/bin/activate

# On Windows:
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up environment variables

```bash
cp .env.example .env
```

Edit `.env` with your keys:

```env
GEMINI_API_KEY=AIza...your_key_here
GITHUB_TOKEN=ghp_...your_token_here   # optional
```

### 5. Run the backend

```bash
cd api
uvicorn main:app --reload --port 8000
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete.
```

The API docs are available at: `http://localhost:8000/docs`

---

## 🖥️ Frontend Setup

No build step needed — it's a single HTML file.

### Option A: Open directly in browser

```bash
open screening-io/frontend/index.html
# Or on Windows:
start screening-io/frontend/index.html
```

### Option B: Serve with Python (recommended, avoids CORS issues with some browsers)

```bash
cd screening-io/frontend
python -m http.server 3000
# Open http://localhost:3000 in your browser
```

> **Note:** The frontend talks to `http://localhost:8000` by default. If you run the backend on a different port, update the `API_BASE` constant at the top of the `<script>` section in `index.html`.

---

## 📝 How to Use

1. Start the backend (Step 5 above).
2. Open `frontend/index.html` in your browser.
3. Upload your **Resume PDF**.
4. Upload the **Job Description PDF**.
5. Enter your **GitHub Profile URL** (e.g., `https://github.com/torvalds`).
6. Enter the **Company Website URL** (e.g., `https://stripe.com`).
7. Click **Analyze My Fit**.
8. Wait ~20–40 seconds while the pipeline runs.
9. View your results:
   - **Overall Fit Score** (0–100)
   - **Project Feedback** (strong, weak, suggested)
   - **Skill Gap Analysis**
   - **Certification Suggestions**
   - **Resume Improvement Tips**

---

## 🧪 Example Inputs

| Field | Example value |
|-------|--------------|
| Resume PDF | Your CV as a PDF |
| JD PDF | A downloaded job posting as PDF |
| GitHub URL | `https://github.com/yourusername` |
| Company URL | `https://openai.com` |

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| GET | `/health` | Health check |
| POST | `/analyze` | Main analysis endpoint |
| GET | `/docs` | Swagger UI |

### `/analyze` — Form Data Parameters

| Field | Type | Description |
|-------|------|-------------|
| `resume` | File (PDF) | Candidate's resume |
| `job_description` | File (PDF) | Job description |
| `github_url` | string | GitHub profile URL |
| `company_url` | string | Company website URL |

---

## 🌿 Scalability Notes (for awareness)

This is a **student-grade local prototype**. For production:

- Replace file uploads with cloud storage (S3/GCS)
- Add a task queue (Celery + Redis) for async Gemini calls
- Cache company scraping results by URL + TTL
- Add user authentication (JWT)
- Move to a database (PostgreSQL) to store sessions
- Containerize with Docker + docker-compose
- Rate-limit the `/analyze` endpoint

---

## 🐛 Troubleshooting

| Problem | Fix |
|---------|-----|
| `GEMINI_API_KEY not set` | Make sure `.env` is in `backend/` and has your key |
| `Could not extract text from PDF` | Ensure PDF is not image-only/scanned. Try a selectable-text PDF |
| `GitHub user not found` | Check URL format: `https://github.com/username` |
| `Company URL failed` | Some sites block scrapers; try a simpler URL like the root domain |
| CORS errors in browser | Use `python -m http.server` to serve frontend, not file:// |
| Port already in use | Change port: `uvicorn main:app --port 8001` and update `API_BASE` in `index.html` |
