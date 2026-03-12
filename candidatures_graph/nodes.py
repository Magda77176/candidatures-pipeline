"""
Graph Nodes — Each step in the candidature pipeline.
"""

from candidatures_graph.state import JobState
from candidatures_graph import tools


def extract(state: JobState) -> JobState:
    """Node 1: Extract job details from URL."""
    steps = state.get("steps_log", [])
    
    result = tools.extract_job_details(state["url"], state["platform"])
    
    if result.get("status") == "success":
        state["title"] = result.get("title", "Unknown")
        state["company"] = result.get("company", "Unknown")
        state["description"] = result.get("description", "")
        state["contract_type"] = result.get("contract_type", "unknown")
        state["tjm"] = result.get("tjm")
        state["location"] = result.get("location", "")
        state["skills_required"] = result.get("skills_required", [])
        steps.append(f"extracted: {state['title']} @ {state['company']}")
    else:
        state["status"] = "failed"
        state["apply_error"] = "extraction failed"
        steps.append(f"extraction failed for {state['url']}")
    
    state["steps_log"] = steps
    return state


def dedup(state: JobState) -> JobState:
    """Node 2: Check if already applied."""
    steps = state.get("steps_log", [])
    
    state["already_applied"] = tools.check_already_applied(state["url"])
    
    if state["already_applied"]:
        steps.append("DEDUP: already applied today — skipping")
    else:
        steps.append("dedup: new offer")
    
    state["steps_log"] = steps
    return state


def score(state: JobState) -> JobState:
    """Node 3: Score the job match (deterministic, no LLM)."""
    steps = state.get("steps_log", [])
    
    result = tools.score_job(
        title=state.get("title", ""),
        description=state.get("description", ""),
        contract_type=state.get("contract_type", ""),
        tjm=state.get("tjm", ""),
        skills_required=state.get("skills_required", []),
        location=state.get("location", ""),
    )
    
    state["score"] = result["score"]
    state["score_details"] = result["details"]
    steps.append(f"scored: {result['score']}/10 ({result['qualification']}) — skills: {len(result['details']['skills_match']['matched'])}")
    
    state["steps_log"] = steps
    return state


def draft(state: JobState) -> JobState:
    """Node 4: Draft personalized candidature (Qwen local = $0)."""
    steps = state.get("steps_log", [])
    
    skills_matched = state.get("score_details", {}).get("skills_match", {}).get("matched", [])
    
    result = tools.draft_candidature_qwen(
        title=state.get("title", ""),
        company=state.get("company", ""),
        description=state.get("description", ""),
        skills_matched=skills_matched,
    )
    
    state["candidature_text"] = result["text"]
    state["draft_model"] = result["model"]
    steps.append(f"drafted via {result['model']} (cost: ${result['cost']})")
    
    state["steps_log"] = steps
    return state


def apply_job(state: JobState) -> JobState:
    """Node 5: Submit application via best available channel."""
    steps = state.get("steps_log", [])
    
    platform = state.get("platform", "")
    
    if platform == "freework":
        state["apply_method"] = "cloudflare_worker"
        result = tools.apply_via_cloudflare(state["url"], state["candidature_text"])
    else:
        state["apply_method"] = "manual"
        result = {"status": "success", "mock": True}
    
    state["apply_result"] = result.get("status", "unknown")
    if result.get("error"):
        state["apply_error"] = result["error"]
    
    steps.append(f"applied via {state['apply_method']}: {state['apply_result']}")
    state["steps_log"] = steps
    return state


def log_result(state: JobState) -> JobState:
    """Node 6: Log candidature to daily file."""
    steps = state.get("steps_log", [])
    
    tools.log_candidature(state)
    state["status"] = "applied" if state.get("apply_result") == "success" else "failed"
    steps.append(f"logged — final status: {state['status']}")
    
    state["steps_log"] = steps
    return state


def skip(state: JobState) -> JobState:
    """Dead end: score too low or already applied."""
    steps = state.get("steps_log", [])
    state["status"] = "skipped"
    state["apply_result"] = "skipped"
    reason = "already applied" if state.get("already_applied") else f"score {state.get('score', 0)}/10 < 6"
    steps.append(f"skipped: {reason}")
    state["steps_log"] = steps
    return state


def needs_review(state: JobState) -> JobState:
    """Pause: score 6-7, needs Sullivan's approval."""
    steps = state.get("steps_log", [])
    state["status"] = "needs_review"
    steps.append(f"needs review: score {state.get('score', 0)}/10 — waiting for Sullivan")
    state["steps_log"] = steps
    return state
