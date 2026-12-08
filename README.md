# BriefReady

**Turn unclear project requests into clear, actionable project briefs.**

BriefReady is an AI-powered project requirement analysis web application that helps freelancers, clients, and small teams understand project requests before development begins.

It analyzes a client's request and separates confirmed requirements, unclear details, and missing information. It then generates an editable project brief, deliverables checklist, and prioritized clarification questions.

## Problem Statement

Clients often describe projects through informal messages without clearly specifying pages, features, deadlines, budgets, or expected outcomes.

This can lead to misunderstandings, scope creep, delays, and wasted effort.

BriefReady helps reduce these problems by turning unstructured project requests into organized and evidence-based requirements.

## Key Features

- **Requirement Classification:** Separates Confirmed, Unclear, and Missing requirements.
- **Evidence-Linked Analysis:** Connects extracted requirements to the original request.
- **Ambiguity Detection:** Identifies vague descriptions that need clarification.
- **Project Brief Generation:** Creates an editable brief from confirmed requirements.
- **Deliverables Checklist:** Generates actionable tasks from confirmed scope.
- **Clarification Questions:** Suggests prioritized questions for the client.
- **AI Analysis:** Integrates the Gemini API for structured requirement analysis.
- **Rule-Based Fallback:** Continues analysis when the AI service is unavailable.
- **Copy Support:** Allows users to copy the generated brief, checklist, and questions.

## Technology Stack

### Frontend
- React
- TypeScript
- Vite
- CSS

### Backend
- Python
- FastAPI
- Pydantic

### AI Integration
- Google Gemini API
- Structured output validation
- Rule-based fallback analysis

### Testing
- Pytest
- Regression test suite (TC-01 to TC-31)

## Project Structure

```text
BriefReady/
├── backend/
│   ├── tests/
│   ├── analyzer.py
│   ├── evidence_validator.py
│   ├── gemini_service.py
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.ts
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites
- Python 3.11 or later (a compatible Python version)
- Node.js and npm
- Gemini API key (optional for rule-based fallback)

### 1. Clone the repository

```bash
git clone https://github.com/SowmiyaS3031/BriefReady.git
cd BriefReady
```

### 2. Configure the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment.

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file using `.env.example` as a reference and configure your Gemini API key using the variable names provided in that file.

Start the backend:

```bash
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Start the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local URL displayed by Vite, usually:

http://localhost:5173

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Backend root endpoint |
| GET | `/health` | Health check |
| POST | `/analyze` | Analyze a project request |

## Testing

Run backend tests from the backend directory:

```bash
python -m pytest -q
```

The project includes a regression suite covering 31 representative project-request scenarios.

## Privacy and Security

- Gemini API credentials must be stored in the backend `.env` file.
- Never commit API keys or other secrets.
- The `.env` file is excluded through Git ignore rules.
- Human review is required before treating generated requirements as final.

## Current Limitations

- Gemini API availability depends on the configured API quota and service access.
- When Gemini is unavailable, the application uses rule-based fallback analysis.
- AI-generated requirements may need human review.
- Deployment and user-testing status should be updated as those activities are completed.

## Team Alpha Devs

- **Sowmiya S**
- **Siva S**

---

**BriefReady – Clarity before momentum.**
