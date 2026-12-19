"""AI Plan and assistant answers for students on the COMMON schema (CSV imports / LMS).

These students have scores, skill gaps, readiness and engagement, but not the full learning record (no target role,
no trained-model drivers). Everything here is built only from the fields that are actually known; unknown values are
never guessed and the risk estimate is never used or shown.
"""
import json
import re
from typing import List

from .llm import LLMClient

ATTENDANCE_TARGET = 75.0

SKILL_TIPS = {
    "Programming": "Solve 3 to 4 coding problems a week and rebuild one small program from scratch each weekend.",
    "Technical": "Revisit the topics where you lost marks in recent assessments and re-attempt those questions.",
    "Aptitude": "Practise timed quantitative and logical-reasoning sets for 30 minutes a day.",
    "Communication": "Explain one concept aloud each day and do two mock interviews a week with a peer or your mentor.",
    "Problem Solving": "Break each problem into steps on paper before you code, and study one solved example daily.",
    "Domain Knowledge": "Review the course modules covered so far and write a one-page summary of each.",
}

SUGGESTIONS = ["What should I learn next?", "Which skills should I improve?", "Which project should I build?",
               "Am I placement ready?", "How is my attendance and activity?", "How can I improve my interview score?"]

INTENTS = [
    ("plan", r"\b(plan)\b"),
    ("readiness", r"\b(ready|readiness|placement|placed|hire|hiring|job.?ready)\b"),
    ("project", r"\b(project|portfolio|build|capstone)\b"),
    ("skills", r"\bskills?\b"),
    ("role_fit", r"\b(role|career|which job|job roles?|fit|suit)\b"),
    ("interview", r"\b(interview|communicat|resume|cv|hr round)\b"),
    ("engagement", r"\b(risk|flag|attendance|activity|engag|login|behind|falling|assignment)\b"),
    ("skills", r"\b(improve|weak|gap|strengthen)\b"),
    ("learn_next", r"\b(learn|study|next|course|topic|roadmap|start)\b"),
    ("greeting", r"\b(hi|hello|hey|help)\b"),
]


def detect_intent(q: str) -> str:
    q = q.lower()
    for name, pat in INTENTS:
        if re.search(pat, q):
            return name
    return "unknown"


def _first(p: dict) -> str:
    return (p["student"].get("name") or "there").split()[0]


def _below(p: dict) -> List[dict]:
    items = [s for s in p.get("skills", []) if s.get("status") == "below benchmark" and s.get("gap")]
    return sorted(items, key=lambda s: s["gap"], reverse=True)


def _known(p: dict) -> dict:
    return p.get("known") or {}


def _readiness_line(p: dict) -> str:
    r = p.get("readiness") or {}
    if r.get("overall") is None:
        return "There is not enough data yet for a readiness score."
    return f"Your placement readiness is {r['overall']:.0f}/100 ({r['band']})."


def plan(p: dict) -> dict:
    """The same shape the chat widget already shows: {summary, recommendations[], source}."""
    k = _known(p)
    recs = []
    for i, s in enumerate(_below(p)[:3]):
        recs.append({"priority": "high" if i == 0 else "medium", "category": "Skill", "title": f"Work on {s['skill']}",
                     "action": SKILL_TIPS.get(s["skill"], "Practise this skill a little every day and ask your mentor for feedback."),
                     "reason": f"Your {s['skill']} score is {s['score']:.0f}; the benchmark is {s['benchmark']:.0f}.",
                     "timeframe": "Next 4 weeks", "audience": "student"})
    att = k.get("attendance_pct")
    if att is not None and att < ATTENDANCE_TARGET:
        recs.append({"priority": "high", "category": "Attendance", "title": "Improve your attendance",
                     "action": f"Aim to keep attendance at {ATTENDANCE_TARGET:.0f}% or above and catch up on missed sessions with your mentor.",
                     "reason": f"Your attendance is {att:.0f}%.", "timeframe": "Next 4 weeks", "audience": "student"})
    total, done = k.get("assignments_total"), k.get("assignments_completed")
    if total and done is not None and done < total:
        recs.append({"priority": "medium", "category": "Assignments", "title": "Complete your pending assignments",
                     "action": "List the open assignments, finish the oldest first, and ask your mentor about anything you are stuck on.",
                     "reason": f"{done} of {total} assignments are submitted.", "timeframe": "Next 2 weeks", "audience": "student"})
    if (p.get("engagement") or {}).get("level") == "low":
        recs.append({"priority": "medium", "category": "Engagement", "title": "Be more active on the learning platform",
                     "action": "Log in on a fixed schedule and complete a few learning activities each day.",
                     "reason": "Your recent learning activity is low.", "timeframe": "Next 2 weeks", "audience": "student"})
    if not recs:
        weak = [s for s in p.get("skills", []) if s.get("score") is not None]
        if weak:
            recs.append({"priority": "low", "category": "Growth", "title": "Keep your momentum",
                         "action": "You meet the benchmark in every measured skill. Build a small stretch project to deepen one of them.",
                         "reason": "No skill is below benchmark.", "timeframe": "Next 4 weeks", "audience": "student"})
        else:
            recs.append({"priority": "low", "category": "Data", "title": "More data is needed",
                         "action": "Your plan appears once more of your marks and activity are recorded. Ask your mentor to add them.",
                         "reason": "Too few scores are available yet.", "timeframe": "When available", "audience": "student"})
    summary = f"{_first(p)}, {_readiness_line(p)[0].lower() + _readiness_line(p)[1:]}"
    if _below(p):
        summary += f" Your biggest gap is {_below(p)[0]['skill']}."
    return {"source": "rules", "summary": summary, "recommendations": recs[:6]}


def _offline(intent: str, p: dict) -> str:
    first, below, k = _first(p), _below(p), _known(p)
    r = p.get("readiness") or {}
    if intent == "plan":
        out = plan(p)
        return out["summary"] + "\n" + "\n".join(f"- {x['title']}: {x['action']}" for x in out["recommendations"][:4])
    if intent in ("learn_next", "skills"):
        if not below:
            measured = [s for s in p.get("skills", []) if s.get("score") is not None]
            if not measured:
                return "I don't have enough skill scores yet. Ask your mentor to add your assessment marks and I can be specific."
            return "You meet the benchmark in every measured skill. Deepen one of them with a small stretch project."
        lines = [f"- {s['skill']}: {s['score']:.0f} (benchmark {s['benchmark']:.0f}). {SKILL_TIPS.get(s['skill'], '')}" for s in below[:3]]
        return f"{first}, here is what to work on next, in priority order:\n" + "\n".join(lines)
    if intent == "project":
        course = p["student"].get("course") or "your course"
        if below:
            return (f"Build a small portfolio project for {course} that makes you practise {below[0]['skill']}, "
                    f"your lowest skill right now ({below[0]['score']:.0f} against a benchmark of {below[0]['benchmark']:.0f}). "
                    "Keep it small, put it on GitHub and explain it in a 5-minute walkthrough.")
        return f"Build a small portfolio project for {course} that combines the skills you are strongest in, put it on GitHub and explain it in a 5-minute walkthrough."
    if intent == "role_fit":
        return ("Matching you to specific job roles needs the full learning record, which is not available for imported students. "
                + _readiness_line(p))
    if intent == "readiness":
        comps = [c for c in r.get("components", []) if c.get("score") is not None]
        if r.get("overall") is None or not comps:
            return "There is not enough data yet for a readiness score. Ask your mentor to add your assessment marks."
        weakest = min(comps, key=lambda c: c["score"])
        return f"{_readiness_line(p)} Your weakest area is {weakest['label']} ({weakest['score']:.0f}/100)."
    if intent == "engagement":
        bits = []
        if k.get("attendance_pct") is not None:
            bits.append(f"attendance {k['attendance_pct']:.0f}%")
        if k.get("assignments_total"):
            bits.append(f"{k.get('assignments_completed', 0)} of {k['assignments_total']} assignments submitted")
        lvl = (p.get("engagement") or {}).get("level")
        if lvl and lvl != "unknown":
            bits.append(f"learning activity {lvl}")
        if not bits:
            return "I don't have attendance or activity data for you yet."
        return "Here is where you stand: " + ", ".join(bits) + ". Steady attendance and regular activity are the quickest ways to improve."
    if intent == "interview":
        s = p["student"]
        comm = next((x for x in p.get("skills", []) if x["skill"] == "Communication"), None)
        parts = []
        if comm and comm.get("score") is not None:
            parts.append(f"communication {comm['score']:.0f}/100")
        for key, label in (("mock_interview_score", "mock interviews"), ("resume_score", "resume")):
            if s.get(key) is not None:
                parts.append(f"{label} {s[key]:.0f}/100")
        base = ("Your scores: " + ", ".join(parts) + ". ") if parts else ""
        return (base + "Do two mock interviews a week using the STAR method, record a 5-minute project walkthrough, "
                "and ask your mentor to review your resume.")
    return ("I can help with what to learn next, which skills to improve, which project to build, your placement readiness "
            "and your attendance. What would you like to know?")


def _facts(p: dict) -> dict:
    return {"student": {k: v for k, v in p["student"].items() if v is not None}, "skills": p.get("skills"),
            "readiness": {"overall": (p.get("readiness") or {}).get("overall"), "band": (p.get("readiness") or {}).get("band"),
                          "components": {c["label"]: c["score"] for c in (p.get("readiness") or {}).get("components", [])}},
            "engagement": p.get("engagement"), "known": _known(p), "weekly_activity": p.get("weekly_activity")}


def answer(question: str, p: dict, history: List[dict], llm: LLMClient) -> dict:
    from .assistant import ASSISTANT_SYSTEM
    intent = detect_intent(question)
    if llm.available:
        msgs = [{"role": m["role"], "content": m["content"]} for m in history[-8:] if m["role"] in ("user", "assistant")]
        msgs.append({"role": "user", "content": question})
        text = llm.complete(ASSISTANT_SYSTEM + "Only these facts exist about the student; say so if something is not in them "
                            "(no target role, no risk score). Student facts: " + json.dumps(_facts(p)), msgs, max_tokens=500)
        if text:
            return {"answer": text, "source": "llm", "intent": intent, "suggestions": SUGGESTIONS[:3]}
    return {"answer": _offline(intent, p), "source": "rules", "intent": intent, "suggestions": SUGGESTIONS[:4]}