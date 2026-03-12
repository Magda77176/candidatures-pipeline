"""
Graph Definition — Candidature pipeline as a LangGraph StateGraph.

Flow:
    extract → dedup → [already applied? skip] → score
                                                   │
                                    ┌──────────────┼──────────────┐
                                    ▼              ▼              ▼
                                 score ≥ 8     score 6-7      score < 6
                                    │              │              │
                                 draft          review          skip
                                    │              
                                 apply
                                    │
                                  log → END
"""

from langgraph.graph import StateGraph, END
from candidatures_graph.state import JobState
from candidatures_graph import nodes


# ============================================================
# ROUTING — Deterministic, no LLM
# ============================================================

def route_after_dedup(state: JobState) -> str:
    """Already applied? → skip."""
    if state.get("already_applied"):
        return "skip"
    return "score"


def route_after_score(state: JobState) -> str:
    """Route by score: auto-apply / review / skip."""
    score = state.get("score", 0)
    if score >= 8:
        return "draft"       # Auto-apply
    elif score >= 6:
        return "needs_review" # Ask Sullivan
    else:
        return "skip"         # Not worth it


# ============================================================
# BUILD
# ============================================================

def build_graph() -> StateGraph:
    """Build the candidature pipeline graph."""
    
    graph = StateGraph(JobState)
    
    # Nodes
    graph.add_node("extract", nodes.extract)
    graph.add_node("dedup", nodes.dedup)
    graph.add_node("score", nodes.score)
    graph.add_node("draft", nodes.draft)
    graph.add_node("apply", nodes.apply_job)
    graph.add_node("log", nodes.log_result)
    graph.add_node("skip", nodes.skip)
    graph.add_node("needs_review", nodes.needs_review)
    
    # Edges
    graph.set_entry_point("extract")
    graph.add_edge("extract", "dedup")
    
    # Branch 1: already applied?
    graph.add_conditional_edges("dedup", route_after_dedup, {
        "skip": "skip",
        "score": "score",
    })
    
    # Branch 2: score threshold
    graph.add_conditional_edges("score", route_after_score, {
        "draft": "draft",
        "needs_review": "needs_review",
        "skip": "skip",
    })
    
    # Linear: draft → apply → log → END
    graph.add_edge("draft", "apply")
    graph.add_edge("apply", "log")
    graph.add_edge("log", END)
    graph.add_edge("skip", END)
    graph.add_edge("needs_review", END)
    
    return graph


# ============================================================
# RUN
# ============================================================

def process_job(url: str, platform: str = "freework") -> JobState:
    """Process a single job listing."""
    graph = build_graph()
    app = graph.compile()
    
    initial: JobState = {
        "url": url,
        "platform": platform,
        "steps_log": [],
        "retry_count": 0,
        "already_applied": False,
        "message_sent": False,
    }
    
    return app.invoke(initial)


def process_batch(jobs: list[dict], max_applications: int = 40) -> dict:
    """Process a batch of jobs with daily application limit.
    
    Args:
        jobs: [{"url": "...", "platform": "freework"}, ...]
        max_applications: Daily limit (default 40)
    
    Returns:
        Summary with results per job.
    """
    graph = build_graph()
    app = graph.compile()
    
    results = []
    applied_count = 0
    
    for job in jobs:
        if applied_count >= max_applications:
            break
        
        initial: JobState = {
            "url": job["url"],
            "platform": job.get("platform", "freework"),
            "steps_log": [],
            "retry_count": 0,
            "already_applied": False,
        }
        
        result = app.invoke(initial)
        results.append(result)
        
        if result.get("status") == "applied":
            applied_count += 1
    
    return {
        "total_processed": len(results),
        "applied": applied_count,
        "skipped": sum(1 for r in results if r.get("status") == "skipped"),
        "needs_review": sum(1 for r in results if r.get("status") == "needs_review"),
        "failed": sum(1 for r in results if r.get("status") == "failed"),
        "results": results,
    }
