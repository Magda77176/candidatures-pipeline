"""Tests for the candidatures pipeline."""

import pytest
from candidatures_graph.graph import build_graph, process_job, process_batch
from candidatures_graph.tools import score_job


class TestScoring:
    def test_perfect_match(self):
        result = score_job(
            title="Expert Python IA LLM",
            description="Développer des agents multi-agents avec LLM, RAG, FastAPI, Docker sur GCP",
            contract_type="freelance",
            tjm="450-550€",
            skills_required=["Python", "LLM", "FastAPI", "GCP", "Docker"],
            location="Full Remote",
        )
        assert result["score"] >= 8
        assert result["qualification"] == "auto_apply"
    
    def test_low_match(self):
        result = score_job(
            title="Développeur Java Spring",
            description="Application bancaire Java Spring Boot Oracle",
            contract_type="cdi",
            tjm="",
            skills_required=["Java", "Spring", "Oracle"],
            location="Lyon sur site",
        )
        assert result["score"] < 6
        assert result["qualification"] == "skip"
    
    def test_medium_match(self):
        result = score_job(
            title="Consultant SEO Senior",
            description="Audit SEO, stratégie de contenu, Google Analytics",
            contract_type="freelance",
            tjm="400€",
            skills_required=["SEO", "Analytics", "WordPress"],
            location="Paris",
        )
        assert result["score"] >= 6
    
    def test_score_max_10(self):
        result = score_job(
            title="Python IA LLM RAG Docker GCP FastAPI",
            description="Python IA LLM agents multi-agents langchain langgraph embeddings vector seo wordpress docker gcp cloud run kubernetes react next.js",
            contract_type="freelance",
            tjm="600€",
            skills_required=["Python"] * 20,
            location="Full Remote",
        )
        assert result["score"] <= 10


class TestGraph:
    def test_builds(self):
        graph = build_graph()
        assert graph is not None
    
    def test_compiles(self):
        graph = build_graph()
        compiled = graph.compile()
        assert compiled is not None
    
    def test_has_all_nodes(self):
        graph = build_graph()
        compiled = graph.compile()
        nodes = set(compiled.get_graph().nodes.keys())
        expected = {"extract", "dedup", "score", "draft", "apply", "log", "skip", "needs_review"}
        assert expected.issubset(nodes)


class TestPipeline:
    def test_process_job(self):
        result = process_job("https://free-work.com/test-python-ia", "freework")
        assert result["status"] in ("applied", "failed", "skipped", "needs_review")
        assert len(result.get("steps_log", [])) > 0
    
    def test_steps_are_traced(self):
        result = process_job("https://free-work.com/test", "freework")
        steps = result.get("steps_log", [])
        assert len(steps) >= 2  # At least extract + something


class TestBatch:
    def test_batch_processing(self):
        jobs = [
            {"url": "https://free-work.com/job1", "platform": "freework"},
            {"url": "https://free-work.com/job2", "platform": "freework"},
        ]
        result = process_batch(jobs)
        assert result["total_processed"] == 2
    
    def test_batch_respects_limit(self):
        jobs = [{"url": f"https://free-work.com/job{i}", "platform": "freework"} for i in range(5)]
        result = process_batch(jobs, max_applications=2)
        assert result["applied"] <= 2


class TestAPI:
    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient
        from main import app
        return TestClient(app)
    
    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["framework"] == "LangGraph"
    
    def test_graph(self, client):
        r = client.get("/graph")
        assert r.status_code == 200
        assert "nodes" in r.json()
    
    def test_process(self, client):
        r = client.post("/process", json={"url": "https://test.com/job", "platform": "freework"})
        assert r.status_code == 200
        assert "score" in r.json()
