"""
Pipeline State — tracks a job offer through the full application flow.
"""

from typing import TypedDict, Optional, Literal


class JobState(TypedDict, total=False):
    # --- Input ---
    url: str                        # Job listing URL
    platform: str                   # "freework", "wttj", "indeed", "malt", "linkedin"
    
    # --- Extraction ---
    title: str                      # Job title
    company: str                    # Company name
    description: str                # Full job description
    contract_type: str              # "freelance", "cdi", "cdd"
    tjm: Optional[str]             # Daily rate if freelance
    location: str                   # City/remote
    skills_required: list           # ["Python", "IA", "LLM", ...]
    
    # --- Scoring ---
    score: int                      # 0-10 match score
    score_details: dict             # Breakdown by criteria
    
    # --- Dedup ---
    already_applied: bool           # Already in today's candidatures
    
    # --- Draft ---
    candidature_text: str           # Personalized application text
    draft_model: str                # "qwen-local" or "gemini"
    
    # --- Application ---
    apply_method: str               # "cloudflare_worker", "chrome_bridge", "email", "api"
    apply_result: str               # "success", "failed", "skipped"
    apply_error: Optional[str]      # Error message if failed
    
    # --- Meta ---
    status: str                     # "processing", "applied", "skipped", "failed", "needs_review"
    steps_log: list                 # Trace of all steps
    retry_count: int
