# 🔍 SkillScout — Autonomous Skill Assessor & Learning Agent

> **Live Demo:** https://skillscout-ar.streamlit.app/

> A resume tells you what someone claims to know — not how well they actually know it.

SkillScout is an AI-powered skill assessment and learning application that goes beyond resume keyword matching. It takes a **Job Description** and a candidate's **Resume**, identifies the skills required for the role, tests those skills through an adaptive technical interview, evaluates the candidate's responses, and generates a personalized learning roadmap.

---

## 🚀 Live Demo

👉 **https://skillscout-ar.streamlit.app/**

You can try the complete application directly in your browser without setting up anything locally.

---

## 🧠 How It Works

SkillScout follows a simple four-stage pipeline:

```text
Resume + Job Description
          │
          ▼
   ┌───────────────┐
   │ Parsing Agent │
   └───────┬───────┘
           ▼
    Skill Gap Analysis
           │
           ▼
 ┌────────────────────┐
 │ Interviewer Agent  │
 └─────────┬──────────┘
           ▼
    Technical Interview
           │
           ▼
 ┌────────────────────┐
 │ Evaluation Agent   │
 └─────────┬──────────┘
           ▼
     Skill Evaluation
           │
           ▼
 ┌────────────────────┐
 │   Roadmap Agent    │
 └─────────┬──────────┘
           ▼
    4-Week Learning Plan
```

### 1. Parse

The application extracts relevant technical skills from the **resume** and **job description** and compares them to identify potential gaps.

### 2. Interview

The candidate receives five technical questions based on the skills required for the role.

Questions can include multiple parts, follow-up scenarios, and practical situations to test actual understanding.

### 3. Evaluate

The candidate's answers are analyzed and scored. Skill-level results are generated along with an overall proficiency score.

### 4. Learn

Based on the identified gaps, SkillScout generates a **28-day personalized learning plan** with topics, activities, estimated study time, and useful resources.

---

## ✨ Features

### 🔍 Intelligent Skill Parsing

Extracts technical skills from resumes and job descriptions using structured LLM output.

### 🎤 Adaptive Technical Interview

Generates technical questions based on the candidate's target role and required skills.

Instead of simply asking generic questions, the interview can include multiple parts and real-world scenarios.

### 📊 Weighted Skill Scoring

SkillScout uses the following scoring model:

```text
Overall Score =
(40% × Resume Match) +
(60% × Interview Performance)
```

The interview receives a higher weight because demonstrated knowledge is more meaningful than simply having a technology listed on a resume.

### 📈 Per-Skill Proficiency

Candidates receive individual scores for relevant skills, making it easier to understand exactly where they stand.

### 📚 Personalized Learning Roadmap

Generates a 4-week learning plan containing:

* Daily topics
* Learning activities
* Estimated time
* Recommended resources
* Skill-specific learning progression

### 🌓 Theme Support

Supports:

* Light Mode
* Dark Mode
* System Default

### 🛡️ Error Handling

Includes fallbacks for API failures, PDF extraction problems, malformed model responses, and interview-generation failures.

---

## 🏗️ Agent Architecture

SkillScout uses four specialized AI agents.

| Agent                 | Model                | Responsibility                           | Approx. Latency |
| --------------------- | -------------------- | ---------------------------------------- | --------------- |
| **Parsing Agent**     | Groq + Llama 3.3 70B | Resume/JD parsing and skill-gap analysis | ~1–2s           |
| **Interviewer Agent** | Groq + Llama 3.3 70B | Adaptive technical questions             | ~0.3–0.5s       |
| **Evaluation Agent**  | Groq + Llama 3.3 70B | Answer analysis and scoring              | ~1–2s           |
| **Roadmap Agent**     | Groq + Llama 3.3 70B | Personalized learning plan               | ~3–5s           |

---

## ⚙️ Tech Stack

| Technology        | Purpose                            |
| ----------------- | ---------------------------------- |
| **Python**        | Core application logic             |
| **Streamlit**     | Web interface and application flow |
| **Groq**          | LLM inference                      |
| **Llama 3.3 70B** | AI agents                          |
| **pdfplumber**    | Primary PDF text extraction        |
| **PyPDF2**        | PDF parsing fallback               |
| **Session State** | Maintains interview context        |

---

## 🤔 Why Groq + Llama 3.3 70B?

The project uses Groq across all four agents to keep the architecture simple and consistent.

### Low Latency

Fast inference is especially important during the interview. Candidates should be able to have a natural conversation without long waits between questions.

### Structured Output

The model's structured responses are useful for tasks such as:

* Skill extraction
* Gap analysis
* Evaluation
* Score generation
* Learning-plan generation

### One AI Stack

Using the same model provider across the pipeline reduces architectural complexity and makes the application easier to maintain.

---

## 📄 Resume Processing

SkillScout uses a dual-parser approach:

### pdfplumber

Used as the primary PDF parser and works well with resumes containing more complex layouts.

### PyPDF2

Used as a fallback when the primary extraction method does not successfully extract the required text.

This helps the application handle a wider range of resume formats.

---

## 🧮 Scoring

The final score combines resume information with demonstrated interview performance.

### Resume Match — 40%

Measures how closely the candidate's resume matches the technical skills mentioned in the job description.

### Interview Performance — 60%

Measures the candidate's demonstrated understanding based on their interview responses.

```text
Overall Score =
0.4 × Resume Match %
+
0.6 × Interview Score %
```

The goal is to reduce the difference between **"I have this skill on my resume"** and **"I can actually demonstrate this skill."**

---

## 🛡️ Error Handling

SkillScout includes several fallback mechanisms.

**API failures**
User-friendly error messages are shown instead of allowing the application to fail completely.

**PDF parsing failures**
The application falls back from `pdfplumber` to `PyPDF2`.

**Malformed JSON**
A fallback extraction method attempts to recover structured information when the model does not return valid JSON.

**Interview generation failures**
Pre-generated questions can be used if dynamic question generation is unavailable.

---

## 🚀 Run Locally

### Requirements

* Python 3.9+
* Groq API key

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/skillscout.git
cd skillscout
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

```bash
# macOS/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure the API key

Create a `.env` file:

```bash
cp .env.example .env
```

Then add your Groq API key:

```env
GROQ_API_KEY=your_api_key_here
```

### 5. Start the application

```bash
streamlit run app.py
```

The application will be available at:

```text
http://localhost:8501
```

---

## 🖥️ Using the Application

1. Open SkillScout.
2. Upload your resume as a PDF.
3. Paste the target job description.
4. Click **Analyze Skills & Identify Gaps**.
5. Review the identified skills and gaps.
6. Answer the five technical interview questions.
7. View your overall and per-skill scores.
8. Open your personalized 4-week learning plan.

---

## 📁 Project Structure

```text
skillscout/
│
├── app.py                  # Streamlit UI and application flow
├── logic.py                # Agents, prompts, scoring and API logic
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
│
├── .streamlit/
│   └── config.toml         # Streamlit configuration
│
└── README.md               # Project documentation
```

---

## 📊 Example Output

For a software engineering role, SkillScout can produce results such as:

### Skill Assessment

```text
Python       ████████████████░░  82%
SQL          ████████████░░░░░░  65%
Docker       ████████░░░░░░░░░░  42%
Kubernetes   ████░░░░░░░░░░░░░░  20%
```

### Overall Evaluation

```text
Overall Score:     68%
Resume Match:      75%
Interview Score:   63%
```

### Learning Plan

The system then creates a 28-day roadmap focused on the candidate's weakest areas, with daily topics, practical activities, time estimates, and learning resources.

---

## 🔗 Links

**Live Application:**
https://skillscout-ar.streamlit.app/

**Source Code:**
https://github.com/aryanraj007/skillscout

---

## 📜 License

This project is licensed under the **MIT License**.
