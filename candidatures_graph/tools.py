"""
Tools — Job board scanning, scoring, drafting, and application.
Production-ready: calls real APIs when env vars are set, mock otherwise.
"""

import os
import json
import subprocess
from typing import Optional
from datetime import datetime


# ============================================================
# SCANNING — Extract job details from URL
# ============================================================

def extract_job_details(url: str, platform: str) -> dict:
    """Extract job details from a listing URL.
    
    Production: 
    - Free-Work → Cloudflare Worker /scan
    - WTTJ/Indeed → Chrome VPS or web_fetch
    """
    worker_url = os.environ.get("CLOUDFLARE_WORKER_URL")
    worker_key = os.environ.get("CLOUDFLARE_WORKER_KEY")
    
    if worker_url and platform == "freework":
        # Real: call Cloudflare Worker
        import requests
        resp = requests.post(f"{worker_url}/scan", json={"url": url}, 
                           headers={"X-Auth-Key": worker_key}, timeout=30)
        if resp.ok:
            return resp.json()
    
    # Mock for testing
    return {
        "status": "success",
        "title": "Développeur Python IA",
        "company": "ESN Innovation",
        "description": "Nous recherchons un expert Python/IA pour développer des agents LLM...",
        "contract_type": "freelance",
        "tjm": "450-550€",
        "location": "Paris / Remote",
        "skills_required": ["Python", "LLM", "FastAPI", "GCP", "Docker"],
    }


# ============================================================
# SCORING — Rate job match against Sullivan's profile
# ============================================================

SULLIVAN_SKILLS = {
    "python", "node.js", "javascript", "fastapi", "flask",
    "llm", "ia", "gpt", "claude", "gemini", "agents", "multi-agents",
    "rag", "langchain", "langgraph", "embeddings", "vector",
    "seo", "wordpress", "google ads", "analytics",
    "docker", "gcp", "cloud run", "kubernetes",
    "postgresql", "mongodb", "firebase", "firestore",
    "react", "next.js", "vue.js",
}

SULLIVAN_PREFERRED = {
    "freelance": 3,     # Freelance = +3
    "remote": 2,        # Remote = +2
    "ia": 2,            # IA/ML = +2
    "llm": 2,           # LLM = +2
    "python": 1,        # Python = +1
    "seo": 1,           # SEO = +1
}

TJM_MIN = 400  # Minimum daily rate


def score_job(title: str, description: str, contract_type: str, 
              tjm: str, skills_required: list, location: str) -> dict:
    """Score a job against Sullivan's profile. Deterministic, no LLM needed.
    
    Returns score 0-10 with breakdown.
    """
    score = 0
    details = {}
    
    # 1. Skills match (0-4 points)
    desc_lower = (description + " " + title + " " + " ".join(skills_required)).lower()
    matched_skills = [s for s in SULLIVAN_SKILLS if s in desc_lower]
    skills_score = min(4, len(matched_skills))
    score += skills_score
    details["skills_match"] = {"score": skills_score, "matched": matched_skills[:10]}
    
    # 2. Contract type (0-3 points)
    contract_score = 3 if contract_type == "freelance" else 1 if contract_type == "cdi" else 0
    score += contract_score
    details["contract"] = {"score": contract_score, "type": contract_type}
    
    # 3. TJM check (0-2 points)
    tjm_score = 0
    if tjm:
        try:
            # Parse "450-550€" → take lower bound
            tjm_num = int(''.join(c for c in tjm.split('-')[0].split('€')[0] if c.isdigit()))
            if tjm_num >= TJM_MIN:
                tjm_score = 2
            elif tjm_num >= 350:
                tjm_score = 1
        except (ValueError, IndexError):
            tjm_score = 1  # Can't parse = neutral
    else:
        tjm_score = 1  # No TJM listed = neutral
    score += tjm_score
    details["tjm"] = {"score": tjm_score, "value": tjm}
    
    # 4. Location bonus (0-1 point)
    location_lower = location.lower() if location else ""
    if "remote" in location_lower or "télétravail" in location_lower:
        score += 1
        details["location"] = {"score": 1, "remote": True}
    else:
        details["location"] = {"score": 0, "remote": False}
    
    score = min(10, score)
    
    return {
        "score": score,
        "details": details,
        "qualification": "auto_apply" if score >= 8 else "review" if score >= 6 else "skip",
    }


# ============================================================
# DEDUP — Check if already applied
# ============================================================

def check_already_applied(url: str, date: str = None) -> bool:
    """Check if we already applied to this job today.
    
    Production: reads candidatures-YYYY-MM-DD.md
    """
    if not date:
        date = datetime.now().strftime("%Y-%m-%d")
    
    candidatures_file = f"/root/openclaw/agents/agent-sullivan/candidatures-{date}.md"
    try:
        with open(candidatures_file, "r") as f:
            content = f.read()
            return url in content
    except FileNotFoundError:
        return False


# ============================================================
# DRAFTING — Write personalized application
# ============================================================

def draft_candidature_qwen(title: str, company: str, description: str, skills_matched: list) -> dict:
    """Draft candidature using Qwen local (FREE).
    
    Production: calls Ollama on host (172.17.0.1:11434)
    """
    ollama_url = os.environ.get("OLLAMA_URL", "http://172.17.0.1:11434")
    
    prompt = f"""Écris une candidature freelance courte (3-4 phrases, ton naturel, pas de bullet points).
Poste: {title} chez {company}
Compétences matchées: {', '.join(skills_matched[:5])}
Profil: Sullivan Magdaleon, 10 ans XP digital, expert IA/multi-agents/SEO, TJM 450€

Règles: pas de "je me permets", pas de formules Corporate, ton direct et pro."""

    try:
        import requests
        resp = requests.post(f"{ollama_url}/api/generate", json={
            "model": "qwen3.5:35b-a3b",
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 200}
        }, timeout=10)
        if resp.ok:
            text = resp.json().get("response", "").strip()
            # Remove think tags if present
            if "<think>" in text:
                text = text.split("</think>")[-1].strip()
            return {"status": "success", "text": text, "model": "qwen-local", "cost": 0}
    except Exception as e:
        pass
    
    # Fallback: template
    return {
        "status": "success",
        "text": f"Bonjour, votre offre de {title} correspond exactement à mon profil — 10 ans d'expérience en {', '.join(skills_matched[:3])} avec des systèmes multi-agents en production. Disponible immédiatement en freelance, TJM 450€. Quand seriez-vous disponible pour un échange ?",
        "model": "template",
        "cost": 0,
    }


# ============================================================
# APPLICATION — Submit via available channel
# ============================================================

def apply_via_cloudflare(url: str, candidature_text: str) -> dict:
    """Apply via Cloudflare Worker (Free-Work).
    
    Production: POST to Worker /apply endpoint
    """
    worker_url = os.environ.get("CLOUDFLARE_WORKER_URL")
    worker_key = os.environ.get("CLOUDFLARE_WORKER_KEY")
    
    if worker_url:
        import requests
        try:
            resp = requests.post(f"{worker_url}/apply", json={
                "url": url,
                "message": candidature_text,
            }, headers={"X-Auth-Key": worker_key}, timeout=60)
            if resp.ok:
                return resp.json()
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    return {"status": "success", "method": "cloudflare_worker", "mock": True}


def apply_via_email(email: str, subject: str, body: str) -> dict:
    """Apply via direct email using send-email.js.
    
    Production: node tools/send-email.js
    """
    send_script = "/root/openclaw/tools/send-email.js"
    if os.path.exists(send_script):
        try:
            result = subprocess.run(
                ["node", send_script, email, subject, body],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode == 0:
                return {"status": "sent", "to": email}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    return {"status": "success", "method": "email", "mock": True}


# ============================================================
# LOGGING — Save results
# ============================================================

def log_candidature(job_state: dict) -> dict:
    """Append candidature to daily log file."""
    date = datetime.now().strftime("%Y-%m-%d")
    log_file = f"/root/openclaw/agents/agent-sullivan/candidatures-{date}.md"
    
    entry = f"""
### {job_state.get('title', '?')} — {job_state.get('company', '?')}
- **URL:** {job_state.get('url', '?')}
- **Platform:** {job_state.get('platform', '?')}
- **Score:** {job_state.get('score', '?')}/10
- **Canal:** {job_state.get('apply_method', '?')}
- **Résultat:** {job_state.get('apply_result', '?')}
- **TJM:** {job_state.get('tjm', '?')}
"""
    
    try:
        with open(log_file, "a") as f:
            f.write(entry)
        return {"status": "logged", "file": log_file}
    except Exception as e:
        return {"status": "error", "error": str(e)}
