# BriefReady

**Turn unclear project requests into clear, actionable project briefs.**

BriefReady is a project requirement analysis web application designed to help freelancers, clients, and development teams understand project requests before development begins.

It transforms unstructured client requests into structured requirements, identifies missing information, highlights project risks, and generates an actionable project brief.

The goal is simple: **Clarity before momentum.**

---

## Problem Statement

Project requirements are often communicated through informal messages without clearly defining features, scope, deadlines, budgets, or expected outcomes.

This can lead to:
- Misunderstandings between clients and developers.
- Unclear project scope.
- Unexpected requirements.
- Budget and scheduling risks.
- Delays during development.

BriefReady helps address these challenges by converting client requests into structured, evidence-based project information.

## Key Features

### 1. Requirement Analysis
- Identifies project requirements from natural-language requests.
- Classifies requirements as Confirmed, Unclear, or Missing.
- Displays evidence from the original client request.
- Detects ambiguous and incomplete information.

### 2. Project Readiness & Risk Analysis
- Evaluates project readiness.
- Identifies potential project risks.
- Classifies risks by impact level.
- Provides recommended actions to reduce project uncertainty.

### 3. Project Brief Generation
- Generates a structured project overview.
- Separates confirmed requirements from unresolved information.
- Provides an editable project brief.
- Helps establish a clearer project scope.

### 4. Deliverables Checklist
- Generates actionable tasks from confirmed requirements.
- Allows users to track project deliverables.
- Supports adding and managing checklist items.

### 5. Clarification Questions
- Generates relevant follow-up questions.
- Prioritizes questions based on project importance.
- Helps clients and developers resolve missing information.

### 6. Export and Copy
- Export project briefs as PDF.
- Copy the generated project brief.
- Copy deliverables checklists.
- Copy clarification questions.

### 7. Analysis Engine
- Rule-based requirement extraction and classification.
- Evidence validation.
- Structured analysis support.
- Gemini API integration with fallback handling.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript |
| Build Tool | Vite |
| Styling | CSS |
| PDF Export | html2pdf.js |
| Backend | Python, FastAPI |
| Data Validation | Pydantic |
| AI Integration | Google Gemini API |
| Testing | Pytest |

---

## Project Architecture

```text
BriefReady/
│
├── backend/
│   ├── tests/
│   │   ├── test_analyzer.py
│   │   ├── test_gemini_integration.py
│   │   ├── test_structured_extraction.py
│   │   └── test_risk_engine.py
│   │
│   ├── analyzer.py
│   ├── evidence_validator.py
│   ├── gemini_service.py
│   ├── risk_engine.py
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   └── styles.css
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.ts
│
├── .gitignore
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.11 or later
- Node.js and npm
- Git
- Gemini API key (if using Gemini integration)

### 1. Clone the Repository

```bash
git clone https://github.com/SowmiyaS3031/BriefReady.git
cd BriefReady
```

### 2. Set Up the Backend

Create a virtual environment from the project root:

```bash
python -m venv .venv
```

Activate it using Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install backend dependencies:

```bash
pip install -r backend/requirements.txt
```

Configure environment variables:

1. Navigate to the `backend` directory.
2. Create a `.env` file using `.env.example` as a reference.
3. Add the required Gemini API configuration if using Gemini integration.

Start the backend:

```powershell
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Backend runs at:

`http://127.0.0.1:8000`

### 3. Set Up the Frontend

Open a new terminal:

```powershell
cd D:\BriefReady\frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Open the local URL displayed by Vite, usually:

`http://localhost:5173`

### 4. Production Build

From the frontend directory:

```bash
npm run build
```

This runs TypeScript checks and generates the production build inside the `dist` directory.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Backend root endpoint |
| GET | `/health` | Backend health check |
| POST | `/analyze` | Analyze project requirements |

---

## Testing

Run backend tests from the project root with the virtual environment activated:

```bash
python -m pytest backend/tests -q
```

The project also includes regression testing for representative project-request scenarios.

### Latest Validation

- Backend test suite: **590 passed, 89 skipped**
- Frontend TypeScript build: Passed
- Vite production build: Passed
- Browser functionality: Tested
- PDF export: Tested
- Copy functionality: Tested

*These results represent the current development validation, not a guarantee of future test runs.*

---

## Privacy and Security

- Store API credentials in the backend `.env` file.
- Never expose API keys in frontend code.
- Do not commit environment files containing secrets.
- Review generated requirements before treating them as final project commitments.

---

## Current Limitations

- Analysis quality depends on the clarity and completeness of the client request.
- Gemini integration depends on API availability and configured access.
- Rule-based analysis may not interpret every complex or context-dependent statement perfectly.
- Generated briefs and recommendations should be reviewed by a human before being shared as final agreements.

---

## Team Alpha Devs

- **Sowmiya S**
- **Siva S**

---

**BriefReady — Clarity before momentum.**