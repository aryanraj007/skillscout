# 🔍 SkillScout: Autonomous Skill Assessor & Learning Agent

> **Deccan AI Catalyst Hackathon 2026** — Solo Entry  
> *A resume tells you what someone claims to know — not how well they actually know it.*

SkillScout is an AI-powered application that takes a **Job Description** and a candidate's **Resume**, conversationally assesses real proficiency on each required skill, identifies gaps, and generates a **personalized learning plan** — with curated resources and time estimates.

---

## 🏗️ Architecture

```mermaid
graph TD
    A[📄 Resume PDF Upload] --> B[Parsing Agent<br/>Groq Llama-3.3]
    C[📋 Job Description] --> B
    B --> D{Skill Gap<br/>Analysis}
    D -->|Matched Skills| E[Resume Match Score]
    D -->|Gap Skills| F[Interviewer Agent<br/>Groq Llama-3.3]
    F -->|5 Adaptive Questions| G[💬 Chat Interface<br/>Candidate Answers]
    G --> H[Evaluation Agent<br/>Groq Llama-3.3]
    E --> H
    H --> I[📊 Proficiency Score<br/>40% Resume + 60% Interview]
    H --> J[Skill-Level Scores]
    I --> K[Roadmap Agent<br/>Groq Llama-3.3]
    J --> K
    K --> L[📚 4-Week Learning Plan<br/>Day-by-Day with Resources]

    style B fill:#F59E0B,color:#000
    style F fill:#F59E0B,color:#000
    style H fill:#F59E0B,color:#000
    style K fill:#F59E0B,color:#000
    style I fill:#22C55E,color:#000
    style L fill:#22C55E,color:#000
```

### Agent Pipeline

| Agent | LLM | Purpose | Latency |
|-------|-----|---------|---------|
| **Parsing Agent** | Groq (Llama-3.3-70b) | Resume + JD skill extraction, gap analysis | ~1-2s |
| **Interviewer Agent** | Groq (Llama-3.3-70b) | Real-time adaptive technical questions | ~0.3-0.5s |
| **Evaluation Agent** | Groq (Llama-3.3-70b) | Transcript analysis, weighted scoring | ~1-2s |
| **Roadmap Agent** | Groq (Llama-3.3-70b) | 4-week personalized learning plan | ~3-5s |

---

## ✨ Features

- **🔍 Intelligent Skill Parsing** — Extracts technical skills from both resume and JD using Groq's JSON mode
- **🎤 Adaptive Interview** — 5 comprehensive technical questions via low-latency Groq (questions may contain multiple parts/situations to deeply test knowledge)
- **📊 Weighted Scoring** — 40% Resume Match + 60% Interview Performance
- **📈 Per-Skill Proficiency** — Individual skill scores with progress bars
- **📚 4-Week Learning Plan** — Day-by-day roadmap with real YouTube, docs, and tutorial links
- **🌓 Unified Theme Management** — Seamless toggling between Light, Dark, and System Default themes
- **🛡️ Robust Error Handling** — Graceful fallbacks for API failures

---

## 🚀 How to Run

### Prerequisites

- Python 3.9+
- [Groq API Key](https://console.groq.com/keys)

### Setup

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_USERNAME/skillscout.git
cd skillscout

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate    # macOS/Linux
# venv\Scripts\activate     # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure API keys
cp .env.example .env
# Edit .env and add your GROQ_API_KEY

# 5. Run the app
streamlit run app.py
```

### Quick Start

1. Open `http://localhost:8501` in your browser
2. Upload a PDF resume on the main screen
3. Paste a job description on the main screen
4. Click **Analyze Skills & Identify Gaps**
5. Answer 5 interview questions in the chat (note: a single question may contain multiple parts or scenarios)
6. View your evaluation scores
8. Get your personalized 4-week learning plan

---

## 📁 Project Structure

```
skillscout/
├── app.py                  # Main Streamlit UI and navigation
├── logic.py                # Agent definitions and API wrappers
├── requirements.txt        # Python dependencies
├── .env.example            # API key template
├── .streamlit/
│   └── config.toml         # Dark theme configuration
└── README.md               # This file
```

---

## ⚖️ Technical Trade-offs

### Why Groq (Llama-3.3-70b) for all agents?

| Decision | Rationale |
|----------|-----------|
| **Unified Groq Architecture** | Previously, a dual-LLM architecture was used, but due to API quota constraints, the system was fully unified onto Groq. |
| **Groq JSON Mode** | Provides excellent structured output for complex extraction tasks like Parsing and Evaluation, returning reliable JSON objects at incredibly high speeds. |
| **Ultra-Low Latency** | Groq's LPU inference engine delivers ~300ms response times, creating a seamless, natural conversational flow for the interview agent. |
| **pdfplumber + PyPDF2** | pdfplumber handles complex layouts; PyPDF2 serves as a reliable fallback. Dual-parser approach maximizes extraction success rate. |
| **Streamlit** | Rapid prototyping with built-in chat UI, file upload, and session state. Perfect for hackathon timeline. |
| **Session state management** | Maintains interview context across reruns without external databases. |

### Scoring Formula

```
Overall Score = (0.4 × Resume Match %) + (0.6 × Interview Score %)
```

- **Resume Match (40%)** — Percentage of JD skills found in the resume
- **Interview Score (60%)** — Quality of responses evaluated by the Critic Agent

The 60/40 weighting prioritizes demonstrated knowledge over claimed skills, aligning with the hackathon's core insight: *"A resume tells you what someone claims to know — not how well they actually know it."*

---

## 🛡️ Error Handling

- **API Failures**: Graceful degradation with user-friendly error messages
- **PDF Parsing**: Dual-parser fallback (pdfplumber → PyPDF2)
- **JSON Parsing**: Regex extraction fallback when LLM outputs malformed JSON
- **Interview Fallback**: Pre-generated questions if Groq fails to generate adaptive ones

---

## 📸 Sample Inputs & Outputs

### Input
- **Resume**: Any technical resume PDF (software engineer, data scientist, etc.)
- **Job Description**: A real job posting with listed technical requirements

### Output
- **Gap Analysis**: Visual breakdown of matched vs. missing skills
- **Interview**: 5 adaptive technical questions (which may cover multiple scenarios per question) with conversational flow
- **Score**: Overall proficiency % with per-skill breakdown
- **Learning Plan**: 28-day roadmap with daily topics, activities, time estimates, and resource links

---

## 📝 License

MIT License — Built for the Deccan AI Catalyst Hackathon 2026.
