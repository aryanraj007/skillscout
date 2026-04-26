"""
app.py — SkillScout: Autonomous Skill Assessor & Learning Agent
=====================================================================
Main Streamlit UI with multi-step workflow:
  Step 1: Upload Resume + Job Description → Parsing Agent
  Step 2: Adaptive Technical Interview → Interviewer Agent (Groq)
  Step 3: Evaluation & Scoring → Evaluation Agent (Groq)
  Step 4: Personalized Learning Plan → Roadmap Agent (Groq)
"""

import os
import streamlit as st
from dotenv import load_dotenv
from logic import (
    extract_text_from_pdf,
    run_parsing_agent,
    generate_interview_questions,
    get_interviewer_response,
    run_evaluation_agent,
    run_roadmap_agent,
    format_transcript,
)

# Load .env file so API keys are available automatically
load_dotenv()

# ---------------------------------------------------------------------------
# Page Configuration
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="SkillScout — AI Skill Assessor",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Theme Toggle + Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* Loading animation */
@keyframes shimmer {
    0% { background-position: -200% 0; }
    100% { background-position: 200% 0; }
}
@keyframes pulse-glow {
    0%, 100% { box-shadow: 0 0 5px rgba(108, 99, 255, 0.3); }
    50% { box-shadow: 0 0 25px rgba(108, 99, 255, 0.6); }
}
@keyframes float {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-5px); }
}

.main-header {
    background: linear-gradient(135deg, #6C63FF 0%, #3B82F6 50%, #8B5CF6 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 2.8rem;
    font-weight: 700;
    text-align: center;
    margin-bottom: 0;
    animation: float 3s ease-in-out infinite;
}

.sub-header {
    text-align: center;
    color: var(--text-color);
    font-size: 1.1rem;
    margin-bottom: 2rem;
    opacity: 0.8;
}

.metric-card {
    background: var(--secondary-background-color);
    border: 1px solid var(--primary-color);
    border-radius: 16px;
    padding: 1.5rem;
    text-align: center;
    box-shadow: 0 4px 20px rgba(108, 99, 255, 0.1);
    transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.metric-label {
    color: var(--text-color);
    opacity: 0.8;
}

section[data-testid="stSidebar"] {
    background: var(--secondary-background-color);
}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session State Initialization
# ---------------------------------------------------------------------------
def init_state():
    defaults = {
        "step": 1,
        "resume_text": "",
        "job_description": "",
        "parsing_result": None,
        "interview_questions": [],
        "current_q": 0,
        "conversation": [],
        "interview_done": False,
        "evaluation": None,
        "roadmap": None,
        "groq_key": os.getenv("GROQ_API_KEY", ""),
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# ---------------------------------------------------------------------------
# Sidebar — Clean: Resume Upload + JD + Progress (NO API keys shown)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🔍 SkillScout")
    st.divider()

    # Progress tracker
    st.markdown("## 📍 Progress")
    step = st.session_state.step
    steps = [
        ("1", "Skill Analysis", "📊"),
        ("2", "Interview", "🎤"),
        ("3", "Evaluation", "📈"),
        ("4", "Learning Plan", "📚"),
    ]
    for num, label, icon in steps:
        i = int(num)
        if step > i:
            st.markdown(f'<div class="step-item step-done">✅ {icon} {label}</div>', unsafe_allow_html=True)
        elif step == i:
            st.markdown(f'<div class="step-item step-active">🔵 {icon} {label}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="step-item step-pending">⚪ {icon} {label}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown('<h1 class="main-header">🔍 SkillScout</h1>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Autonomous Skill Assessor & Personalized Learning Agent</p>',
            unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helper: Display parsing results
# ---------------------------------------------------------------------------
def _show_parsing_results(result):
    st.markdown("---")
    st.markdown("### 📋 Analysis Results")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{result.get('resume_match_percentage', 0)}%</div>
            <div class="metric-label">Resume Match</div>
        </div>""", unsafe_allow_html=True)
    with col2:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{len(result.get('matched_skills', []))}</div>
            <div class="metric-label">Matched Skills</div>
        </div>""", unsafe_allow_html=True)
    with col3:
        st.markdown(f"""<div class="metric-card">
            <div class="metric-value">{len(result.get('gap_skills', []))}</div>
            <div class="metric-label">Skill Gaps</div>
        </div>""", unsafe_allow_html=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**✅ Matched Skills**")
        for s in result.get("matched_skills", []):
            skill = s["skill"] if isinstance(s, dict) else s
            conf = s.get("confidence", "medium") if isinstance(s, dict) else "medium"
            st.markdown(f'<span class="match-tag">{skill} ({conf})</span>', unsafe_allow_html=True)

    with col_b:
        st.markdown("**❌ Gap Skills**")
        for s in result.get("gap_skills", []):
            st.markdown(f'<span class="gap-tag">{s}</span>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Step 1 — Input & Parsing
# ---------------------------------------------------------------------------
if st.session_state.step == 1:
    st.markdown("### 📊 Step 1: Skill Gap Analysis")
    st.markdown("Upload your resume and paste the job description in the sidebar, then click **Analyze**.")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**📄 Upload Resume**")
        uploaded_file = st.file_uploader("Upload your resume (PDF)", type=["pdf"], help="Max 10MB PDF file")
        if uploaded_file:
            with st.spinner("📖 Reading your resume..."):
                st.session_state.resume_text = extract_text_from_pdf(uploaded_file)
            if st.session_state.resume_text.startswith("[ERROR]"):
                st.error(st.session_state.resume_text)
            else:
                st.success(f"✅ Resume loaded ({len(st.session_state.resume_text):,} chars)")
                with st.expander("View extracted text", expanded=False):
                    st.text(st.session_state.resume_text[:2000] + ("..." if len(st.session_state.resume_text) > 2000 else ""))
        elif st.session_state.resume_text and not st.session_state.resume_text.startswith("[ERROR]"):
            st.success("✅ Resume already loaded.")
            with st.expander("View extracted text", expanded=False):
                st.text(st.session_state.resume_text[:2000] + ("..." if len(st.session_state.resume_text) > 2000 else ""))

    with col2:
        st.markdown("**📋 Paste Job Description**")
        jd = st.text_area("Job Description", height=200,
                          value=st.session_state.job_description,
                          placeholder="Paste the full job description here...",
                          label_visibility="collapsed")
        st.session_state.job_description = jd

    # Analyze button
    can_analyze = (
        st.session_state.resume_text
        and not st.session_state.resume_text.startswith("[ERROR]")
        and st.session_state.job_description
        and st.session_state.groq_key
    )

    if st.button("🔍 Analyze Skills & Identify Gaps", disabled=not can_analyze, use_container_width=True, type="primary"):
        # Show animated loading
        loading_placeholder = st.empty()
        loading_placeholder.markdown('<div class="loading-bar"></div>', unsafe_allow_html=True)
        with st.status("🤖 AI Agents are analyzing your profile...", expanded=True) as status:
            st.write("📄 Parsing resume content...")
            st.write("📋 Extracting JD requirements...")
            st.write("🔍 Comparing skills & identifying gaps...")
            result = run_parsing_agent(st.session_state.groq_key, st.session_state.resume_text, st.session_state.job_description)
            status.update(label="✅ Analysis complete!", state="complete")
        loading_placeholder.empty()

        if "error" in result and not result.get("gap_skills"):
            st.error(f"Analysis failed: {result['error']}")
        else:
            st.session_state.parsing_result = result
            st.session_state.step = 2

            # Build skill lists for assessment
            claimed = [s["skill"] if isinstance(s, dict) else s for s in result.get("matched_skills", [])]
            gaps = result.get("gap_skills", [])
            all_skills = result.get("all_assessment_skills", claimed + gaps)

            # Pre-generate interview questions covering ALL skills
            if st.session_state.groq_key and all_skills:
                with st.status("🎯 Preparing your interview...", expanded=True) as status:
                    st.write("🧠 Analyzing skill gaps...")
                    st.write("📝 Crafting diverse assessment questions...")
                    questions = generate_interview_questions(
                        st.session_state.groq_key,
                        all_skills=all_skills,
                        claimed_skills=claimed,
                        gap_skills=gaps,
                        num_questions=5,
                    )
                    status.update(label="✅ Interview ready!", state="complete")
                    st.session_state.interview_questions = questions
                    # Format first question
                    q1 = questions[0]
                    q1_text = q1["question"] if isinstance(q1, dict) else q1
                    q1_skills = ", ".join(q1.get("target_skills", [])) if isinstance(q1, dict) else ""
                    skill_note = f"\n_Assessing: {q1_skills}_" if q1_skills else ""
                    st.session_state.conversation = [
                        {"role": "assistant", "content": f"Welcome! I'll be assessing your technical skills today across multiple areas. Let's begin.\n\n**Question 1/{len(questions)}:**\n{q1_text}{skill_note}"}
                    ]
                    st.session_state.current_q = 1

            st.rerun()

    # Show previous results if available
    if st.session_state.parsing_result and st.session_state.step == 1:
        _show_parsing_results(st.session_state.parsing_result)


# ---------------------------------------------------------------------------
# Step 2 — Adaptive Interview
# ---------------------------------------------------------------------------
if st.session_state.step == 2:
    result = st.session_state.parsing_result
    if not result:
        st.session_state.step = 1
        st.rerun()

    # Show skills being assessed
    st.markdown("### 🎤 Step 2: Technical Interview")
    all_skills = result.get("all_assessment_skills", result.get("jd_skills", []))
    claimed = [s["skill"] if isinstance(s, dict) else s for s in result.get("matched_skills", [])]
    gaps = result.get("gap_skills", [])
    st.info(f"📝 Assessing **{len(all_skills)}** skills: {', '.join(all_skills)}\n\n✅ Verifying resume claims: {', '.join(claimed[:4])}{'...' if len(claimed) > 4 else ''}  |  ❌ Probing gaps: {', '.join(gaps[:4])}{'...' if len(gaps) > 4 else ''}")

    if not st.session_state.groq_key:
        st.warning("⚠️ Please enter your Groq API key in the sidebar to start the interview.")
        st.stop()

    questions = st.session_state.interview_questions
    total_q = len(questions)
    current_q = st.session_state.current_q

    # Progress bar
    # Progress bar
    if st.session_state.interview_done:
        st.progress(1.0, text=f"Interview Complete! ({total_q}/{total_q} answered)")
    else:
        answered = max(0, current_q - 1)
        progress_val = min(answered / total_q, 1.0) if total_q > 0 else 0.0
        st.progress(progress_val, text=f"Question {min(current_q, total_q)}/{total_q}")

    # Display chat history
    for msg in st.session_state.conversation:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Interview completion check
    if st.session_state.interview_done:
        st.success("✅ Interview complete! Click below to get your evaluation.")
        if st.button("📊 Get Evaluation", use_container_width=True, type="primary"):
            st.session_state.step = 3
            st.rerun()
    else:
        # Chat input
        user_answer = st.chat_input("Type your answer here...")
        if user_answer:
            # Add user message
            st.session_state.conversation.append({"role": "user", "content": user_answer})

            if current_q >= total_q:
                # All questions answered
                closing = "Thank you for your responses! The interview is now complete. Click the button below to see your evaluation."
                st.session_state.conversation.append({"role": "assistant", "content": closing})
                st.session_state.interview_done = True
            else:
                # Get next question from interviewer
                next_q_num = current_q + 1
                # Build acknowledgment + next question
                with st.spinner("Interviewer is thinking..."):
                    response = get_interviewer_response(
                        st.session_state.groq_key,
                        st.session_state.conversation,
                        all_skills=all_skills,
                        claimed_skills=claimed,
                        gap_skills=gaps,
                        current_question_num=next_q_num,
                        total_questions=total_q,
                    )
                # If the LLM response doesn't include the next question, append it
                next_q_data = questions[current_q] if current_q < len(questions) else None
                if next_q_data:
                    next_q_text = next_q_data["question"] if isinstance(next_q_data, dict) else next_q_data
                    target = ", ".join(next_q_data.get("target_skills", [])) if isinstance(next_q_data, dict) else ""
                    skill_note = f"\n_Assessing: {target}_" if target else ""
                    if next_q_text not in response:
                        response += f"\n\n**Question {next_q_num}/{total_q}:**\n{next_q_text}{skill_note}"

                st.session_state.conversation.append({"role": "assistant", "content": response})
                st.session_state.current_q = next_q_num

            st.rerun()


# ---------------------------------------------------------------------------
# Step 3 — Evaluation & Scoring
# ---------------------------------------------------------------------------
if st.session_state.step == 3:
    st.markdown("### 📊 Step 3: Evaluation & Scoring")

    result = st.session_state.parsing_result
    if not st.session_state.evaluation:
        transcript = format_transcript(st.session_state.conversation)
        claimed = [s["skill"] if isinstance(s, dict) else s for s in result.get("matched_skills", [])]
        gaps = result.get("gap_skills", [])
        all_skills = result.get("all_assessment_skills", claimed + gaps)
        loading_placeholder = st.empty()
        loading_placeholder.markdown('<div class="loading-bar"></div>', unsafe_allow_html=True)
        with st.status("🧠 Evaluating your performance...", expanded=True) as status:
            st.write("📝 Analyzing interview transcript...")
            st.write("🔍 Verifying claimed skills vs demonstrated knowledge...")
            st.write("🎯 Calculating proficiency scores...")
            evaluation = run_evaluation_agent(
                api_key=st.session_state.groq_key,
                all_skills=all_skills,
                claimed_skills=claimed,
                gap_skills=gaps,
                resume_match=result.get("resume_match_percentage", 0),
                transcript=transcript,
            )
            status.update(label="✅ Evaluation complete!", state="complete")
        loading_placeholder.empty()
        st.session_state.evaluation = evaluation

    eval_data = st.session_state.evaluation

    # Overall Score Display
    overall = eval_data.get("overall_score", 0)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("🎯 Overall Score", f"{overall}%",
                  help="Weighted: 40% Resume + 60% Interview")
    with col2:
        st.metric("📄 Resume Match",
                  f"{result.get('resume_match_percentage', 0)}%")
    with col3:
        st.metric("🎤 Interview Score",
                  f"{eval_data.get('interview_score', 0)}%")

    # Score breakdown
    breakdown = eval_data.get("score_breakdown", {})
    if breakdown:
        st.markdown("#### Score Breakdown")
        bc1, bc2 = st.columns(2)
        with bc1:
            st.markdown(f"📄 Resume Contribution (40%): **{breakdown.get('resume_contribution', 0)}** pts")
            st.progress(result.get("resume_match_percentage", 0) / 100)
        with bc2:
            st.markdown(f"🎤 Interview Contribution (60%): **{breakdown.get('interview_contribution', 0)}** pts")
            st.progress(eval_data.get("interview_score", 0) / 100)

    # Skill-level scores
    skill_scores = eval_data.get("skill_scores", {})
    if skill_scores:
        st.markdown("#### Skill Proficiency Levels")
        for skill, score in skill_scores.items():
            col_s, col_b = st.columns([1, 3])
            with col_s:
                st.markdown(f"**{skill}**")
            with col_b:
                st.progress(min(score / 100, 1.0), text=f"{score}%")

    # Verified vs Unverified Skills
    col_v1, col_v2 = st.columns(2)
    with col_v1:
        st.markdown("#### ✅ Verified Skills")
        for s in eval_data.get("verified_skills", []):
            st.markdown(f'<span class="match-tag">{s}</span>', unsafe_allow_html=True)
        hidden = eval_data.get("hidden_strengths", [])
        if hidden:
            st.markdown("**🌟 Hidden Strengths** (not on resume)")
            for s in hidden:
                st.markdown(f'<span class="skill-tag">{s}</span>', unsafe_allow_html=True)
    with col_v2:
        st.markdown("#### ⚠️ Unverified Resume Claims")
        for s in eval_data.get("unverified_claims", []):
            st.markdown(f'<span class="gap-tag">{s}</span>', unsafe_allow_html=True)
        st.markdown("#### ❌ Confirmed Gaps")
        for s in eval_data.get("confirmed_gaps", []):
            st.markdown(f'<span class="gap-tag">{s}</span>', unsafe_allow_html=True)

    # Strengths & Weaknesses
    col_sw1, col_sw2 = st.columns(2)
    with col_sw1:
        st.markdown("#### 💪 Strengths")
        for s in eval_data.get("strengths", []):
            st.markdown(f"- ✅ {s}")
    with col_sw2:
        st.markdown("#### 📈 Areas for Improvement")
        for w in eval_data.get("weaknesses", []):
            st.markdown(f"- 🔸 {w}")

    # Summary
    st.markdown("#### 📝 Assessment Summary")
    st.info(eval_data.get("summary", "No summary available."))

    # Real gaps identified for learning
    real_gaps = eval_data.get("real_gaps_for_learning", [])
    adjacent = eval_data.get("adjacent_skills_to_learn", [])
    if real_gaps or adjacent:
        st.markdown("#### 🎯 Skills to Focus On")
        if real_gaps:
            st.markdown("**Real Gaps:** " + ", ".join(real_gaps))
        if adjacent:
            st.markdown("**Adjacent Skills to Acquire:** " + ", ".join(adjacent))

    # Next step
    st.markdown("---")
    if st.button("📚 Generate Personalized Learning Plan", use_container_width=True, type="primary"):
        st.session_state.step = 4
        st.rerun()


# ---------------------------------------------------------------------------
# Step 4 — Learning Plan / Roadmap
# ---------------------------------------------------------------------------
if st.session_state.step == 4:
    st.markdown("### 📚 Step 4: Personalized Learning Plan")

    eval_data = st.session_state.evaluation or {}
    result = st.session_state.parsing_result or {}

    if not st.session_state.roadmap:
        loading_placeholder = st.empty()
        loading_placeholder.markdown('<div class="loading-bar"></div>', unsafe_allow_html=True)
        with st.status("📖 Building your personalized learning plan...", expanded=True) as status:
            st.write("🎯 Analyzing your skill gaps and strengths...")
            st.write("📚 Curating learning resources (YouTube, docs, courses)...")
            st.write("📅 Creating day-by-day schedule with time estimates...")
            roadmap = run_roadmap_agent(
                api_key=st.session_state.groq_key,
                overall_score=eval_data.get("overall_score", 50),
                verified_skills=eval_data.get("verified_skills", []),
                unverified_claims=eval_data.get("unverified_claims", []),
                confirmed_gaps=eval_data.get("real_gaps_for_learning", result.get("gap_skills", [])),
                adjacent_skills=eval_data.get("adjacent_skills_to_learn", []),
                skill_scores=eval_data.get("skill_scores", {}),
                strengths=eval_data.get("strengths", []),
                summary=eval_data.get("summary", ""),
            )
            status.update(label="✅ Learning plan ready!", state="complete")
        loading_placeholder.empty()
        st.session_state.roadmap = roadmap

    roadmap = st.session_state.roadmap

    if "error" in roadmap and not roadmap.get("weeks"):
        st.error(f"Failed to generate plan: {roadmap.get('error')}")
        st.json(roadmap)
    else:
        # Plan header
        st.markdown(f"#### {roadmap.get('plan_title', '4-Week Learning Plan')}")
        total_hours = roadmap.get("total_estimated_hours", "N/A")
        st.markdown(f"⏱️ **Total Estimated Time**: {total_hours} hours")

        # Focus areas
        focus_areas = roadmap.get("focus_areas", [])
        if focus_areas:
            st.markdown("#### 🎯 Focus Areas")
            for fa in focus_areas:
                priority = fa.get('priority', 'medium')
                p_icon = '🔴' if priority == 'high' else '🟡' if priority == 'medium' else '🟢'
                st.markdown(f"- {p_icon} **{fa.get('skill', 'N/A')}**: {fa.get('current_level', '?')} → {fa.get('target_level', '?')} ({priority} priority)")

        # Milestones
        milestones = roadmap.get("milestones", [])
        if milestones:
            st.markdown("#### 🏆 Weekly Milestones")
            for m in milestones:
                st.markdown(f"- **Week {m.get('week', '?')}**: {m.get('milestone', '')} → _{m.get('deliverable', '')}_")

        # Week-by-week tabs
        weeks = roadmap.get("weeks", [])
        if weeks:
            week_tabs = st.tabs([f"📅 Week {w.get('week_number', i+1)}" for i, w in enumerate(weeks)])
            for tab, week in zip(week_tabs, weeks):
                with tab:
                    st.markdown(f"**Theme**: {week.get('theme', 'N/A')}")
                    days = week.get("days", [])
                    for day in days:
                        with st.expander(f"Day {day.get('day', '?')}: {day.get('topic', 'Topic')} — ⏱️ {day.get('time_estimate', 'N/A')}"):
                            st.markdown(f"**Activity**: {day.get('activity', 'N/A')}")
                            resources = day.get("resources", [])
                            if resources:
                                st.markdown("**Resources:**")
                                for r in resources:
                                    rtype = r.get("type", "link")
                                    icon = "🎥" if rtype == "video" else "📖" if rtype == "docs" else "🔗"
                                    st.markdown(f"- {icon} [{r.get('title', 'Resource')}]({r.get('url', '#')})")

    # Reset button
    st.markdown("---")
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        if st.button("🔄 Start New Assessment", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()
    with col_r2:
        if st.button("📋 View Interview Transcript", use_container_width=True):
            with st.expander("Full Transcript", expanded=True):
                st.markdown(format_transcript(st.session_state.conversation))


