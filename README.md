# 🔍 ResumeLens — AI Resume Analyzer

**See your resume the way a recruiter does.**  
Upload your resume (PDF, DOCX, or TXT) and paste a target job description to get a grounded, structured match analysis: an overall match score, 5-axis rubric breakdown, evidence-backed matched skills, prioritized missing skills, experience gaps, ATS keyword coverage, before/after bullet rewrites, and an optional Recruiter View.

---

## 📸 Screenshots

> _Add screenshots or a screen recording of the Input view, Step Progress loading state, and Results Dashboard here._

---

## ✨ What Was Built

- **In-Memory Document Parsing (`core/parser.py`):**
  - Supports **PDF** (`pypdf`), **DOCX** (`python-docx`), **TXT**, or pasted text (5 MB max file limit).
  - Normalizes whitespace, removes control characters, detects likely scanned PDFs (`< 100` characters extracted), and safely truncates long inputs (`10,000` chars resume / `6,000` chars JD) with user warnings.
  - **Privacy-first:** Resumes are processed strictly in memory (`io.BytesIO`) and never written to disk or logged.
- **Structured AI Analysis & Reliability (`core/llm_client.py`, `core/schemas.py`, `core/prompts.py`):**
  - Provider-agnostic `LLMClient` interface supporting **Groq** (free tier via `openai/gpt-oss-20b`) and **OpenAI** (`gpt-4o-mini`) via OpenAI-compatible SDK.
  - Strict **Pydantic v2** schema validation (`AnalysisResult`) with automatic validation-error feedback retries (up to 2 retries) and friendly error handling for missing keys, rate limits (`429`), payload limits (`413`), and timeouts.
  - Versioned prompts (`PROMPT_VERSION = "v1.0.0"`) with an explicit weighted rubric (Skills 35%, Experience 30%, Keywords/ATS 15%, Education 10%, Impact & Clarity 10%), grounding rules (`[X%]` placeholders instead of fabricated metrics), and XML-delimiter prompt-injection defense.
- **Clean White & Blue SaaS UI (`app.py`, `ui/styles.css`, `ui/components.py`, `.streamlit/config.toml`):**
  - Forced light **White & Blue** theme with hidden Streamlit toolbar/Deploy header.
  - One-click **"Try with sample data"** demo mode (`samples/sample_resume.txt` + `samples/sample_jd.txt`).
  - Step-progress loading indicator (`st.status`) and `st.cache_data` caching by SHA-256 input hash.
  - Results dashboard with SVG donut gauge, 5 progress bars, 4 quick-stat tiles, 5 drill-down tabs, before/after rewrite cards with one-click copy buttons, top-5 action plan, optional **Recruiter View**, and optional **Tailored Summary**.
- **Report Export (`core/report.py`):**
  - Downloadable **Markdown** and **JSON** reports stamped with `PROMPT_VERSION`, plus **"Analyze another job"** to keep the resume loaded across multiple job descriptions.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["Streamlit UI<br/>(app.py + ui/)"] --> Parser["In-Memory Parser<br/>(core/parser.py)"]
    Parser --> Analyzer["Orchestrator<br/>(core/analyzer.py)"]
    Analyzer --> Prompts["Versioned Prompts<br/>(core/prompts.py)"]
    Analyzer --> LLM["LLMClient Interface<br/>(core/llm_client.py)"]
    LLM --> Provider["Groq / OpenAI API"]
    Provider --> Schema["Pydantic v2 Validation<br/>(core/schemas.py)"]
    Schema --> UI
    Schema --> Export["Markdown / JSON Export<br/>(core/report.py)"]
```

### Project Structure

```text
├── .streamlit/
│   └── config.toml         # Light White & Blue theme + minimal toolbar
├── app.py                  # Streamlit entry point (UI state & caching only)
├── core/
│   ├── analyzer.py         # Orchestration & SHA-256 input hashing
│   ├── llm_client.py       # LLMClient interface + Groq/OpenAI + retries
│   ├── parser.py           # In-memory PDF/DOCX/TXT extraction & cleaning
│   ├── prompts.py          # Versioned SYSTEM_PROMPT & USER_PROMPT_TEMPLATE
│   ├── report.py           # Markdown & JSON report exporters
│   └── schemas.py          # Pydantic v2 models (AnalysisResult)
├── ui/
│   ├── components.py       # Reusable, XSS-safe UI render functions
│   └── styles.css          # Custom White & Blue SaaS CSS
├── samples/
│   ├── sample_resume.txt   # Sample candidate resume for demo mode
│   └── sample_jd.txt       # Sample job description for demo mode
├── tests/
│   ├── test_analyzer.py    # Mocked LLM retry & score-ordering tests
│   ├── test_parser.py      # PDF/DOCX/TXT/scanned/oversized/truncation tests
│   ├── test_report.py      # Markdown & JSON export tests
│   └── test_schemas.py     # Pydantic validation & malformed JSON tests
├── .env.example
├── .gitignore
├── DEMO_SCRIPT.md          # 60-second demo walkthrough script
├── requirements.txt
└── README.md
```

---

## 🚀 Setup & Run Locally

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure your API key**
   Copy `.env.example` to `.env` and add either a **free Groq API key** (from https://console.groq.com/keys) or an **OpenAI API key**:
   ```env
   GROQ_API_KEY=gsk-your-groq-api-key-here
   GROQ_MODEL=openai/gpt-oss-20b
   ```

3. **Run the Streamlit app**
   ```bash
   streamlit run app.py
   ```
   Open `http://localhost:8501` in your browser and click **"Try with sample data"** → **"Analyze my resume →"**.

4. **Run the test suite**
   ```bash
   pytest -v
   ```

---

## 🔒 Security & Privacy

- **Zero disk storage:** Uploaded resumes are read from `BytesIO` in memory and never saved or logged.
- **Environment-based secrets:** API keys are loaded from `.env` (gitignored) or session-only sidebar input.
- **Prompt-injection & XSS defense:** Resume and JD text are wrapped in `<resume>` / `<job_description>` data delimiters, and all HTML-rendered text is escaped via `html.escape()`.

---

## ⚠️ Limitations & Future Roadmap

- **Limitations:** Image-only scanned PDFs without selectable text require OCR or pasting text manually; AI match scores are guidance rather than a guarantee of ATS pass-through.
- **Roadmap:**
  - Native Anthropic & Gemini adapters implementing `LLMClient`
  - Multi-JD comparison (rank one resume against up to 3 jobs)
  - Cover letter draft grounded in resume facts
  - PDF report export
