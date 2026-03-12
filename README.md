# Candidatures Pipeline — LangGraph

Automated freelance job application pipeline. Scans job boards, scores offers against Sullivan's profile, drafts personalized applications with Qwen local ($0), and applies automatically.

## The Graph

```
extract job details → dedup (already applied?)
                         │
                    ┌────┴────┐
                    ▼         ▼
                  new      duplicate
                    │         │
                  score     skip → END
                    │
         ┌─────────┼─────────┐
         ▼         ▼         ▼
      score ≥8   6-7       < 6
         │         │         │
       draft    review     skip → END
         │      (ask Sullivan)
       apply
         │
        log → END
```

## Cost: $0/day

| Component | Before (sub-agents) | After (LangGraph) |
|-----------|--------------------|--------------------|
| Scoring | Sonnet LLM (~$0.50) | Deterministic code ($0) |
| Routing | Sonnet LLM (~$0.30) | if/else ($0) |
| Drafting | Sonnet LLM (~$1.00) | Qwen 35B local ($0) |
| Browser | Chrome VPS | Cloudflare Worker (free) |
| **Total/day** | **~$6-9** (3 crons) | **~$0** |

## Quick Start

```bash
pip install langgraph fastapi uvicorn

# Process one job
python -c "
from candidatures_graph import process_job
r = process_job('https://free-work.com/some-job', 'freework')
print(r['score'], r['status'])
"

# Run API
python main.py  # :8082

# Run tests
pytest tests/ -v  # 14 tests
```

## Scoring Criteria (deterministic)

| Criteria | Points | Logic |
|----------|--------|-------|
| Skills match | 0-4 | Count matched skills from 30+ known skills |
| Contract type | 0-3 | Freelance=3, CDI=1, other=0 |
| TJM | 0-2 | ≥450€=2, ≥350€=1, else=0 |
| Location | 0-1 | Remote/télétravail=1 |
| **Threshold** | | ≥8=auto-apply, 6-7=review, <6=skip |

## Integration

```bash
# Env vars for production
export CLOUDFLARE_WORKER_URL=https://freework-browser.workers.dev
export CLOUDFLARE_WORKER_KEY=freework-scanner-2026
export OLLAMA_URL=http://172.17.0.1:11434
```

## Author

**Sullivan Magdaleon** — AI & Automation Engineer
