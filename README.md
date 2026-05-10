# AI Finance Credit Follow-Up Email Agent

An intelligent workflow automation system that helps finance teams reduce overdue receivables through automated, context-aware payment follow-up emails.

> Built with **LangGraph** + **Google Gemini** + **FastAPI** + **React (Vite)** + **shadcn/ui**

---

## Features

- **Smart Data Ingestion** — Supports CSV, Excel (.xlsx), and SQLite sources with automatic validation
- **Escalation Matrix** — 4-stage tone escalation from friendly reminders to final notices
- **AI-Powered Emails** — Google Gemini (gemini-2.0-flash) generates personalized, context-aware follow-up emails
- **Dry-Run Mode** — Safe simulation mode for testing without sending real emails
- **Audit Trail** — Complete, immutable logging of all communications
- **Escalation Management** — Auto-escalates 30+ day overdue accounts for human review
- **REST API** — FastAPI endpoints for integration and automation
- **Dashboard** — React Single-Page Application (SPA) with a minimal, modern UI powered by shadcn/ui
- **Security** — Input sanitization, prompt injection protection, credential management
- **Rate Limiting** — Graceful handling of LLM rate limits and quotas

---

## Architecture

```
CSV/Excel/DB → Data Ingestion → Validation → Overdue Detection → Tone Assignment
                                                                        │
                                              ┌─────────────────────────┤
                                              ▼                         ▼
                                     Escalation Queue          LLM Email Generation
                                              │                         │
                                              │              ┌──────────┤
                                              │              ▼          ▼
                                              │        Dry-Run Log   Email Send
                                              │              │          │
                                              └──────────────┴──────────┘
                                                             │
                                                     Audit Database
                                                             │
                                                   FastAPI ← React SPA
```

### Escalation Matrix

| Stage | Days Overdue | Tone | Action |
|-------|-------------|------|--------|
| 1 | 1–7 days | Warm & Friendly | Gentle reminder |
| 2 | 8–14 days | Polite but Firm | Payment confirmation request |
| 3 | 15–21 days | Formal & Serious | 48-hour response deadline |
| 4 | 22–30 days | Stern & Urgent | Final notice, escalation warning |
| 5 | 30+ days | Escalated | Human review queue, no auto-email |

---

## Quick Start

### 1. Clone & Setup Backend

```bash
git clone <repository> "Finance Agent"
cd "Finance Agent"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Setup Frontend

```bash
cd frontend
npm install
cd ..
```

### 3. Configure

```bash
cp .env.example .env
# Edit .env with your Google Gemini API key
```

**Required:** `GOOGLE_API_KEY` — Get one from Google AI Studio.

### 4. Run the Full Stack

```bash
# Start API + React Dashboard together
python main.py serve
```
- The React Frontend will be available at: **http://localhost:5173**
- The FastAPI Backend runs at: **http://localhost:8000**

---

## Usage

### CLI Commands

```bash
# Process invoices (dry-run — default, safe)
python main.py process --source data/sample_invoices.csv

# Process invoices (live — sends real emails)
python main.py process --source data/sample_invoices.csv --live

# Start FastAPI server only
python main.py api

# Start React frontend only
python main.py dashboard

# Start both API + Dashboard
python main.py serve
```

### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/process-invoices` | Trigger invoice processing |
| `GET` | `/api/audit-logs` | Query audit history |
| `GET` | `/api/audit-logs/export` | Export logs as CSV |
| `GET` | `/api/escalated` | List escalated accounts |
| `POST` | `/api/escalated/{id}/resolve` | Resolve an escalation |
| `GET` | `/api/stats` | Dashboard statistics |
| `GET` | `/api/health` | Health check |

---

## Project Structure

```
finance-followup-agent/
├── main.py                          # CLI entry point
├── requirements.txt                 # Backend dependencies
├── .env.example                     # Environment template
├── README.md
├── frontend/                        # React SPA (Vite)
│   ├── src/
│   │   ├── components/ui/           # shadcn/ui components
│   │   ├── pages/                   # Overview, AuditLogs, Escalations
│   │   └── lib/api.ts               # Axios HTTP client
│   └── package.json                 # Frontend dependencies
├── app/
│   ├── agents/
│   │   └── email_agent.py           # LangGraph workflow (Gemini Integration)
│   ├── api/
│   │   ├── routes.py                # FastAPI endpoints
│   │   └── server.py                # FastAPI app
│   ├── models/
│   │   ├── schemas.py               # Pydantic models
│   │   └── database.py              # SQLAlchemy ORM
│   ├── prompts/
│   │   └── system_prompt.py         # LLM prompts
│   ├── services/
│   │   ├── data_ingestion.py        # CSV/Excel/DB loader
│   │   ├── overdue_detector.py      # Overdue calculation
│   │   ├── tone_engine.py           # Tone escalation
│   │   ├── email_sender.py          # SMTP/API/dry-run
│   │   ├── audit_logger.py          # Audit trail
│   │   └── escalation_manager.py    # Escalation handling
│   └── utils/
│       ├── config.py                # Settings
│       └── sanitizer.py             # Input sanitization
├── data/
│   └── sample_invoices.csv          # Test invoices
└── tests/                           # Pytest suite
```

---

## Security

- **Prompt Injection Protection** — Input sanitization strips injection patterns
- **Credential Management** — `.env` file with `.gitignore` protection
- **Structured Outputs** — Forces JSON format to prevent hallucination
- **PII Handling** — Sensitive data masked in logs
- **Anti-Hallucination** — LLM constrained to provided data only

---

## Testing

```bash
# Run all 61 tests
python -m pytest tests/ -v
```

Testing covers:
- Pydantic model validation
- Escalation stage boundaries
- Data ingestion edge cases
- Tone engine assignment logic

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Google Gemini (gemini-2.0-flash) |
| Agent Framework | LangGraph |
| Backend | FastAPI |
| Frontend | React + Vite + TailwindCSS + shadcn/ui |
| Database | SQLite + SQLAlchemy |
| Data Processing | pandas + openpyxl |
| Email | SMTP / SendGrid |
| Config | python-dotenv + Pydantic Settings |

---

## Sample Email Output

### Stage 1 (Warm & Friendly)

> **Subject:** Friendly Reminder – Invoice INV-2025-004 Pending
>
> Hi Rajesh,
>
> Hope you're doing well! This is a quick reminder that Invoice INV-2025-004
> for ₹45,000.00 was due on 20 April 2025.
>
> If payment has already been processed, please ignore this message.
> Otherwise, you can complete payment using the link below.
>
> Payment Link: https://pay.example.com/inv004
>
> Thank you for your continued partnership.
>
> Best Regards,
> Finance Team

### Stage 4 (Stern & Urgent)

> **Subject:** FINAL NOTICE – Invoice INV-2025-004 Overdue
>
> Dear Mr. Kapoor,
>
> This is our final reminder regarding Invoice INV-2025-004 amounting to
> ₹45,000.00, now overdue by 28 days.
>
> Failure to process payment within 24 hours may result in escalation
> to our recovery and legal review team.
>
> Please contact us immediately if there are any issues.
>
> Regards,
> Finance Collections Team
