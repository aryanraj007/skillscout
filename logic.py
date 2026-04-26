"""
logic.py — Agent Definitions & API Wrappers for SkillScout
================================================================
Multi-Agent architecture:
  1. ParsingAgent      → Groq / Llama-3.3-70b (resume + JD skill extraction, gap analysis)
  2. InterviewerAgent  → Groq / Llama-3.3-70b (low-latency adaptive questioning on ALL skills)
  3. EvaluationAgent   → Groq / Llama-3.3-70b (transcript scoring, real gap identification)
  4. RoadmapAgent      → Groq / Llama-3.3-70b (personalized learning plan with adjacent skills)
"""

import json
import re
import os
from typing import Optional

from groq import Groq
import PyPDF2
import pdfplumber
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def _groq_client(api_key: Optional[str] = None) -> Groq:
    """Return a Groq client."""
    return Groq(api_key=api_key or os.getenv("GROQ_API_KEY"))


# ---------------------------------------------------------------------------
# PDF Parsing Utilities
# ---------------------------------------------------------------------------

def extract_text_from_pdf(uploaded_file) -> str:
    """
    Extract text from an uploaded PDF using pdfplumber (primary)
    with PyPDF2 as fallback.
    """
    text = ""
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception:
        pass

    # Fallback to PyPDF2 if pdfplumber yields nothing
    if not text.strip():
        try:
            uploaded_file.seek(0)
            reader = PyPDF2.PdfReader(uploaded_file)
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        except Exception as e:
            return f"[ERROR] Could not parse PDF: {e}"

    return text.strip() if text.strip() else "[ERROR] No readable text found in PDF."


# ---------------------------------------------------------------------------
# Agent 1 — Parsing Agent (Gemini)
# ---------------------------------------------------------------------------

PARSING_PROMPT = """You are an expert technical recruiter and skill-matching AI.

**TASK**: Analyze the Resume and Job Description below. Return a structured JSON object.

**Resume Text**:
{resume_text}

**Job Description**:
{job_description}

**Instructions**:
1. Extract ALL technical skills explicitly mentioned in the Resume.
2. Extract ALL technical skills required by the Job Description.
3. Identify "matched_skills" — skills present in BOTH.
4. Identify "gap_skills" — skills required by JD but missing or weak in Resume.
5. For each matched skill, estimate a confidence level (low/medium/high) based on how
   strongly the resume demonstrates that skill (projects, experience years, certifications).
6. Calculate a "resume_match_percentage" (0-100) — the fraction of JD skills
   covered by the resume.
7. Identify "all_assessment_skills" — ALL skills from the JD that should be assessed
   in an interview. This includes BOTH matched skills (to verify claims) AND gap skills
   (to test actual knowledge). Prioritize the most important ones (max 8).

Return ONLY valid JSON in this exact schema (no markdown fences):
{{
  "resume_skills": ["skill1", "skill2", ...],
  "jd_skills": ["skill1", "skill2", ...],
  "matched_skills": [
    {{"skill": "X", "confidence": "high"}},
    ...
  ],
  "gap_skills": ["skill1", "skill2", ...],
  "all_assessment_skills": ["skill1", "skill2", ...],
  "resume_match_percentage": 72
}}
"""


def run_parsing_agent(api_key: str, resume_text: str, job_description: str) -> dict:
    """
    Parsing Agent — Uses Groq to extract skills from resume & JD,
    identify gaps, and compute a match percentage.
    """
    client = _groq_client(api_key)
    prompt = PARSING_PROMPT.format(
        resume_text=resume_text,
        job_description=job_description,
    )
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        raw = response.choices[0].message.content.strip()
        # Strip markdown code fences if present
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        result = json.loads(raw)
        # Ensure all_assessment_skills exists (fallback to jd_skills)
        if "all_assessment_skills" not in result or not result["all_assessment_skills"]:
            result["all_assessment_skills"] = result.get("jd_skills", [])[:8]
        return result
    except json.JSONDecodeError:
        # Try to extract JSON from the response
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            try:
                result = json.loads(match.group())
                if "all_assessment_skills" not in result:
                    result["all_assessment_skills"] = result.get("jd_skills", [])[:8]
                return result
            except json.JSONDecodeError:
                pass
        return {
            "error": "Failed to parse Gemini response",
            "raw_response": raw,
            "resume_skills": [],
            "jd_skills": [],
            "matched_skills": [],
            "gap_skills": [],
            "all_assessment_skills": [],
            "resume_match_percentage": 0,
        }
    except Exception as e:
        return {
            "error": str(e),
            "resume_skills": [],
            "jd_skills": [],
            "matched_skills": [],
            "gap_skills": [],
            "all_assessment_skills": [],
            "resume_match_percentage": 0,
        }


# ---------------------------------------------------------------------------
# Agent 2 — Interviewer Agent (Groq / Llama 3-70b)
# Assesses ALL required skills — not just gaps — to verify real proficiency
# ---------------------------------------------------------------------------

INTERVIEW_SYSTEM_PROMPT = """You are a senior technical interviewer conducting a comprehensive skill assessment.

You are evaluating the candidate on the following skills: {all_skills}

Some of these skills the candidate CLAIMS on their resume: {claimed_skills}
Some of these are GAPS (not on resume): {gap_skills}

YOUR MISSION:
- For CLAIMED skills: Ask questions that VERIFY real depth of understanding (not surface-level).
  A resume claim doesn't prove proficiency — your questions should expose whether they truly know it.
- For GAP skills: Ask questions that test whether they have any practical exposure or adjacent knowledge.
- Adapt difficulty: if the candidate answers well, go deeper; if they struggle, simplify.

RULES:
- Ask exactly ONE question at a time.
- Questions must be technical, specific, and test real understanding (not trivia or definitions).
- Focus on practical application, problem-solving, and real-world scenarios.
- Be professional but conversational. Keep responses concise.
- After receiving an answer, briefly acknowledge it (1 sentence), then ask the next question.
- Do NOT reveal scores, give away answers, or lecture the candidate.
"""


def generate_interview_questions(
    groq_key: str,
    all_skills: list,
    claimed_skills: list,
    gap_skills: list,
    num_questions: int = 5,
) -> list:
    """
    Generate interview questions covering ALL required skills.
    Questions verify claimed skills AND probe gap skills.
    Returns a list of question strings.
    """
    client = _groq_client(groq_key)
    prompt = f"""You are creating a technical skill assessment interview.

The candidate's resume CLAIMS these skills: {', '.join(claimed_skills)}
The candidate is MISSING these skills from the JD: {', '.join(gap_skills)}

Generate exactly {num_questions} technical interview questions following these rules:

1. SKILL VERIFICATION (first ~60% of questions): Ask about skills the candidate CLAIMS to know.
2. GAP ASSESSMENT (remaining ~40% of questions): Ask about skills the candidate is MISSING.

3. EACH question MUST use a DIFFERENT question format from this list:
   - SCENARIO: "You're building X and encounter Y problem. How would you...?"
   - DEBUG: "A system using X is failing with Y symptoms. Walk me through how you'd diagnose..."
   - DESIGN: "How would you architect/design a system that needs to...?"
   - TRADEOFF: "Compare approach A vs B for doing X. When would you choose each?"
   - CODE: "Write or explain the logic for doing X. What edge cases would you handle?"
   - EXPERIENCE: "Tell me about a time you used X to solve a real problem. What went wrong?"

4. Questions MUST cover different real-world situations:
   - Production incidents and debugging
   - System design and architecture decisions
   - Performance optimization
   - Team collaboration and code review scenarios
   - Migration or upgrade scenarios

5. Questions should be progressively harder (easy → medium → hard).
6. Each question should clearly target 1-2 specific skills.
7. NO two questions should feel similar in structure or topic.

Return ONLY a JSON array of objects, no other text:
[
  {{"question": "question text", "target_skills": ["skill1", "skill2"], "type": "verification", "format": "scenario"}},
  {{"question": "question text", "target_skills": ["skill3"], "type": "gap_probe", "format": "debug"}}
]
"""
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=2048,
        )
        raw = response.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        questions_data = json.loads(raw)
        if isinstance(questions_data, list) and len(questions_data) >= num_questions:
            return questions_data[:num_questions]
        elif isinstance(questions_data, list):
            return questions_data
    except Exception:
        pass

    # Fallback: generate diverse questions from skills
    fallback = []
    formats = [
        ("scenario", "You're building a production service and need to use {skill}. A critical bug appears in production during peak traffic. Walk me through your debugging process and how {skill} plays a role."),
        ("design", "How would you design a scalable system that heavily relies on {skill}? What are the key architectural decisions and trade-offs?"),
        ("tradeoff", "What are the pros and cons of using {skill} vs its alternatives? In what scenarios would you choose each?"),
        ("debug", "A team member's code using {skill} is causing intermittent failures. The logs show no obvious errors. How would you systematically diagnose this?"),
        ("experience", "Even if you haven't used {skill} directly, what related experience do you have? How would you approach learning it for a real project?"),
    ]
    all_target = claimed_skills + gap_skills
    for i in range(min(num_questions, len(formats))):
        skill = all_target[i % len(all_target)] if all_target else "the required technology"
        fmt_name, template = formats[i]
        q_type = "verification" if skill in claimed_skills else "gap_probe"
        fallback.append({
            "question": template.format(skill=skill),
            "target_skills": [skill],
            "type": q_type,
            "format": fmt_name,
        })
    return fallback[:num_questions]


def get_interviewer_response(
    groq_key: str,
    conversation_history: list,
    all_skills: list,
    claimed_skills: list,
    gap_skills: list,
    current_question_num: int,
    total_questions: int,
) -> str:
    """
    Get the Interviewer Agent's next response given the conversation so far.
    Uses Groq / Llama-3-70b for low latency.
    """
    client = _groq_client(groq_key)
    system_msg = INTERVIEW_SYSTEM_PROMPT.format(
        all_skills=", ".join(all_skills),
        claimed_skills=", ".join(claimed_skills),
        gap_skills=", ".join(gap_skills),
    )
    system_msg += f"\n\nYou are on question {current_question_num} of {total_questions} total."

    if current_question_num > total_questions:
        system_msg += "\nAll questions have been asked. Thank the candidate and end the interview."

    messages = [{"role": "system", "content": system_msg}] + conversation_history

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.6,
            max_tokens=512,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"[Interviewer Error] {str(e)}"


# ---------------------------------------------------------------------------
# Agent 3 — Evaluation / Critic Agent (Gemini)
# Identifies REAL gaps — including skills claimed but not demonstrated
# ---------------------------------------------------------------------------

EVALUATION_PROMPT = """You are an expert technical assessment evaluator.

**TASK**: Analyze the interview transcript and evaluate the candidate's REAL proficiency
on each skill — regardless of what their resume claims.

**All Skills Assessed**: {all_skills}
**Skills Claimed on Resume**: {claimed_skills}
**Skills Missing from Resume (Gaps)**: {gap_skills}
**Resume Match Percentage**: {resume_match}%

**Interview Transcript**:
{transcript}

**EVALUATION RULES**:
1. For EACH skill assessed in the interview, assign a proficiency score (0-100):
   - 0-20: No understanding
   - 21-40: Basic awareness only
   - 41-60: Intermediate — understands concepts but lacks depth
   - 61-80: Proficient — solid understanding with practical experience
   - 81-100: Expert — deep understanding, can architect and mentor

2. Identify "verified_skills" — skills the candidate CLAIMED on resume AND demonstrated in interview.
3. Identify "unverified_claims" — skills CLAIMED on resume but NOT demonstrated well (score < 50).
4. Identify "confirmed_gaps" — skills NOT on resume AND NOT demonstrated in interview.
5. Identify "hidden_strengths" — skills NOT on resume but candidate showed knowledge of.
6. Calculate interview_score (0-100) as weighted average of all skill scores.
7. Calculate overall_score: 40% × resume_match + 60% × interview_score.

Return ONLY valid JSON:
{{
  "interview_score": 65,
  "skill_scores": {{
    "Python": 80,
    "Docker": 30,
    "REST APIs": 55,
    "Kubernetes": 15
  }},
  "verified_skills": ["Python", "REST APIs"],
  "unverified_claims": ["Docker"],
  "confirmed_gaps": ["Kubernetes"],
  "hidden_strengths": [],
  "strengths": ["Strong Python fundamentals", "Good problem-solving approach"],
  "weaknesses": ["Docker knowledge is surface-level despite resume claim", "No Kubernetes experience"],
  "real_gaps_for_learning": ["Docker", "Kubernetes"],
  "adjacent_skills_to_learn": ["CI/CD pipelines", "Container orchestration basics"],
  "overall_score": 55,
  "summary": "The candidate demonstrates solid Python skills but their Docker knowledge is weaker than their resume suggests. They would benefit from hands-on containerization projects."
}}
"""


def run_evaluation_agent(
    api_key: str,
    all_skills: list,
    claimed_skills: list,
    gap_skills: list,
    resume_match: float,
    transcript: str,
) -> dict:
    """
    Evaluation Agent — Analyzes the interview transcript, identifies
    real gaps (including unverified resume claims), and assigns
    proficiency scores using a 40/60 weighted formula.
    """
    client = _groq_client(api_key)
    prompt = EVALUATION_PROMPT.format(
        all_skills=", ".join(all_skills),
        claimed_skills=", ".join(claimed_skills),
        gap_skills=", ".join(gap_skills),
        resume_match=resume_match,
        transcript=transcript,
    )
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        raw = response.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        result = json.loads(raw)

        # Enforce weighted scoring
        interview_score = result.get("interview_score", 50)
        weighted = round(0.4 * resume_match + 0.6 * interview_score)
        result["overall_score"] = weighted
        result["score_breakdown"] = {
            "resume_weight": "40%",
            "interview_weight": "60%",
            "resume_contribution": round(0.4 * resume_match, 1),
            "interview_contribution": round(0.6 * interview_score, 1),
        }
        # Ensure real_gaps_for_learning exists
        if "real_gaps_for_learning" not in result:
            result["real_gaps_for_learning"] = result.get("confirmed_gaps", []) + result.get("unverified_claims", [])
        if "adjacent_skills_to_learn" not in result:
            result["adjacent_skills_to_learn"] = []
        return result
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            try:
                result = json.loads(match.group())
                interview_score = result.get("interview_score", 50)
                weighted = round(0.4 * resume_match + 0.6 * interview_score)
                result["overall_score"] = weighted
                return result
            except json.JSONDecodeError:
                pass
        return {
            "error": "Failed to parse evaluation",
            "interview_score": 0,
            "skill_scores": {},
            "verified_skills": [],
            "unverified_claims": [],
            "confirmed_gaps": gap_skills,
            "hidden_strengths": [],
            "strengths": [],
            "weaknesses": [],
            "real_gaps_for_learning": gap_skills,
            "adjacent_skills_to_learn": [],
            "overall_score": round(0.4 * resume_match),
            "summary": "Evaluation could not be completed.",
        }
    except Exception as e:
        return {
            "error": str(e),
            "interview_score": 0,
            "skill_scores": {},
            "verified_skills": [],
            "unverified_claims": [],
            "confirmed_gaps": gap_skills,
            "hidden_strengths": [],
            "strengths": [],
            "weaknesses": [],
            "real_gaps_for_learning": gap_skills,
            "adjacent_skills_to_learn": [],
            "overall_score": round(0.4 * resume_match),
            "summary": f"Evaluation error: {e}",
        }


# ---------------------------------------------------------------------------
# Agent 4 — Roadmap / Learning Plan Agent (Gemini)
# Focuses on REALISTIC adjacent skills with curated resources
# ---------------------------------------------------------------------------

ROADMAP_PROMPT = """You are an expert learning plan architect and career coach.

**TASK**: Create a personalized, realistic learning plan for a candidate based on their
actual skill assessment results. Focus on skills they can REALISTICALLY acquire.

**Candidate Profile**:
- Overall Proficiency Score: {overall_score}%
- Skills VERIFIED through interview: {verified_skills}
- Skills CLAIMED on resume but NOT demonstrated (needs review): {unverified_claims}
- CONFIRMED skill gaps: {confirmed_gaps}
- Adjacent skills recommended: {adjacent_skills}
- Per-skill scores: {skill_scores}
- Strengths: {strengths}
- Assessment summary: {summary}

**CRITICAL REQUIREMENTS**:
1. Focus the plan on skills the candidate can REALISTICALLY acquire given their current level.
2. Prioritize the most impactful gaps first (skills most critical for the target role).
3. For skills they CLAIMED but didn't demonstrate, include REFRESHER content (not beginner).
4. For CONFIRMED gaps, start from foundations and build up.
5. Include ADJACENT skills that complement their existing strengths and make them more employable.
6. Each day MUST include at least ONE real, working resource link:
   - YouTube: Use real channel names (freeCodeCamp, Fireship, Traversy Media, Tech With Tim, 
     NetworkChuck, TechWorld with Nana, Programming with Mosh, The Net Ninja, Web Dev Simplified)
   - Documentation: Official docs (docs.python.org, reactjs.org, kubernetes.io, docs.docker.com)
   - Practice: leetcode.com, hackerrank.com, freecodecamp.org, exercism.org, codecademy.com
   - Courses: coursera.org, udemy.com, edx.org
7. Time estimates must be realistic (1-3 hours per day).

**STRUCTURE**: 4-week plan, day-by-day:
- Week 1: Foundations — address weakest gaps and refresh unverified claims
- Week 2: Intermediate depth — hands-on projects for gap skills
- Week 3: Advanced integration — combine skills, build mini-projects
- Week 4: Portfolio project + interview preparation

Return ONLY valid JSON:
{{
  "plan_title": "Personalized Skill Development Plan",
  "focus_areas": [
    {{"skill": "Docker", "current_level": "basic", "target_level": "proficient", "priority": "high"}},
    {{"skill": "Kubernetes", "current_level": "none", "target_level": "intermediate", "priority": "medium"}}
  ],
  "weeks": [
    {{
      "week_number": 1,
      "theme": "Foundations & Skill Refreshers",
      "days": [
        {{
          "day": 1,
          "topic": "Docker Fundamentals Refresher",
          "skill_focus": "Docker",
          "activity": "Complete Docker crash course and build a containerized app",
          "time_estimate": "2 hours",
          "resources": [
            {{
              "title": "Docker Crash Course - TechWorld with Nana",
              "url": "https://www.youtube.com/watch?v=pg19Z8LL06w",
              "type": "video"
            }},
            {{
              "title": "Docker Official Getting Started",
              "url": "https://docs.docker.com/get-started/",
              "type": "docs"
            }}
          ]
        }}
      ]
    }}
  ],
  "milestones": [
    {{
      "week": 1,
      "milestone": "Complete foundations for all gap skills",
      "deliverable": "3 working code exercises",
      "skills_covered": ["Docker", "Kubernetes"]
    }}
  ],
  "total_estimated_hours": 56,
  "expected_outcomes": [
    "Docker proficiency improved from basic to intermediate",
    "Kubernetes fundamentals understood with hands-on pod deployment"
  ]
}}
"""


def run_roadmap_agent(
    api_key: str,
    overall_score: float,
    verified_skills: list,
    unverified_claims: list,
    confirmed_gaps: list,
    adjacent_skills: list,
    skill_scores: dict,
    strengths: list,
    summary: str,
) -> dict:
    """
    Roadmap Agent — Generates a personalized learning plan focused on
    realistic, adjacent skills with curated resource links using Groq.
    """
    client = _groq_client(api_key)
    prompt = ROADMAP_PROMPT.format(
        overall_score=overall_score,
        verified_skills=", ".join(verified_skills) if verified_skills else "None",
        unverified_claims=", ".join(unverified_claims) if unverified_claims else "None",
        confirmed_gaps=", ".join(confirmed_gaps) if confirmed_gaps else "None",
        adjacent_skills=", ".join(adjacent_skills) if adjacent_skills else "To be determined based on gaps",
        skill_scores=json.dumps(skill_scores),
        strengths=", ".join(strengths) if strengths else "None identified",
        summary=summary,
    )
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        raw = response.choices[0].message.content.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return {
            "error": "Failed to generate learning plan",
            "raw_response": raw if 'raw' in dir() else "No response",
            "plan_title": "Learning Plan (Generation Error)",
            "weeks": [],
            "milestones": [],
            "focus_areas": [],
        }
    except Exception as e:
        return {
            "error": str(e),
            "plan_title": "Learning Plan (Error)",
            "weeks": [],
            "milestones": [],
            "focus_areas": [],
        }


# ---------------------------------------------------------------------------
# Utility — Format transcript for evaluation
# ---------------------------------------------------------------------------

def format_transcript(conversation: list) -> str:
    """Convert a list of chat messages to a readable transcript."""
    lines = []
    for msg in conversation:
        role = "Interviewer" if msg["role"] == "assistant" else "Candidate"
        lines.append(f"**{role}**: {msg['content']}")
    return "\n\n".join(lines)
