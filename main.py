"""
Candidatures Pipeline API — FastAPI + LangGraph
Scans job boards, scores offers, drafts applications, and applies automatically.
"""

import os
from fastapi import FastAPI
from pydantic import BaseModel, Field
from candidatures_graph.graph import process_job, process_batch, build_graph

app = FastAPI(
    title="Candidatures Pipeline",
    description="Automated freelance job application pipeline with LangGraph",
    version="1.0.0",
)


class JobRequest(BaseModel):
    url: str
    platform: str = "freework"


class BatchRequest(BaseModel):
    jobs: list[JobRequest]
    max_applications: int = Field(40, description="Daily application limit")


@app.post("/process")
async def process_single(req: JobRequest):
    result = process_job(req.url, req.platform)
    return {
        "url": result.get("url"),
        "title": result.get("title"),
        "company": result.get("company"),
        "score": result.get("score"),
        "status": result.get("status"),
        "channel": result.get("apply_method"),
        "steps": result.get("steps_log", []),
    }


@app.post("/batch")
async def process_batch_endpoint(req: BatchRequest):
    jobs = [{"url": j.url, "platform": j.platform} for j in req.jobs]
    return process_batch(jobs, max_applications=req.max_applications)


@app.get("/graph")
async def graph_info():
    graph = build_graph()
    compiled = graph.compile()
    return {
        "nodes": list(compiled.get_graph().nodes.keys()),
        "flow": "extract → dedup → score → [draft → apply → log | needs_review | skip]",
        "thresholds": {"auto_apply": "≥ 8", "review": "6-7", "skip": "< 6"},
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "framework": "LangGraph",
        "llm": "Qwen 35B local ($0)" if os.environ.get("OLLAMA_URL") else "template",
        "browser": "Cloudflare Worker" if os.environ.get("CLOUDFLARE_WORKER_URL") else "mock",
    }


@app.get("/")
async def root():
    return {
        "name": "Candidatures Pipeline",
        "description": "Automated freelance job hunting with LangGraph",
        "cost": "$0 (Qwen local + deterministic routing)",
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8082))
    uvicorn.run(app, host="0.0.0.0", port=port)
