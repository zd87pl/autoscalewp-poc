"""
AutoscaleWP Agent Server
FastAPI entrypoint for the agentic AI infrastructure layer.
Serves both the API and the marketing/demo landing page.
"""

import hashlib
import json
import os
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from deploy_graph import DeployGraphAnalyzer
from memory import AgentMemory
from predictor import SpikePredictor
from scaler import ScalingOrchestrator

app = FastAPI(title="AutoscaleWP Agent", version="0.1.0-poc")

# Static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize core components
memory = AgentMemory()
predictor = SpikePredictor(memory)
scaler = ScalingOrchestrator(memory)
graph_analyzer = DeployGraphAnalyzer(memory)


class DeployEvent(BaseModel):
    site_id: str
    commit_sha: str
    branch: str
    changed_files: List[str]
    author: Optional[str] = None
    plugin_changes: Optional[List[str]] = None
    theme_changes: Optional[List[str]] = None


class ScaleIntent(BaseModel):
    site_id: str
    min_nodes: int = 2
    max_nodes: int = 20
    cost_ceiling_usd: float = 500.0
    strategy: str = "predictive"  # predictive | reactive | canary


@app.get("/")
def landing(request: Request):
    """Beautiful marketing/demo landing page."""
    stats = {
        "sites_monitored": len(memory.list_sites()),
        "deploys_analyzed": sum(memory.site_memory_size(s) for s in memory.list_sites()),
        "predictions_made": 0,
    }
    response = templates.TemplateResponse("index.html", {"request": request, "stats": stats})
    response.headers["Cache-Control"] = "public, max-age=60"
    response.headers["X-AutoscaleWP-Edge"] = "fly.io"
    return response


@app.get("/health")
def health():
    return {"status": "ok", "agent_memory_sites": memory.list_sites(), "cloudflare_ready": True}


@app.post("/v1/deploy")
def receive_deploy(event: DeployEvent):
    """
    Ingest a deploy event, run deploy-graph analysis, predict impact,
    and return a scaling recommendation.
    """
    # 1. Analyze deploy graph patterns
    graph_insights = graph_analyzer.analyze(event.site_id, event.dict())

    # 2. Predict traffic impact
    prediction = predictor.predict(event.site_id, event.dict(), graph_insights)

    # 3. Generate scaling recommendation
    recommendation = scaler.recommend(event.site_id, prediction)

    # 4. Persist to agent memory
    memory.record_deploy(event.site_id, {
        **event.dict(),
        "prediction": prediction,
        "recommendation": recommendation,
        "timestamp": datetime.utcnow().isoformat()
    })

    return {
        "site_id": event.site_id,
        "commit_sha": event.commit_sha,
        "graph_insights": graph_insights,
        "prediction": prediction,
        "recommendation": recommendation,
        "agent_memory_size": memory.site_memory_size(event.site_id)
    }


@app.post("/v1/deploy/start")
def deploy_start(payload: dict):
    """Webhook called by CI when deploy starts. Agent may pre-scale."""
    site_id = payload.get("site_id")
    commit_sha = payload.get("commit_sha")

    # Look up memory for this site's typical deploy behavior
    recent = memory.get_recent_deploys(site_id, limit=5)
    typical_spike = predictor.estimate_typical_post_deploy_spike(site_id, recent)

    if typical_spike["probability"] > 0.6:
        scaler.execute_preemptive_scale(site_id, typical_spike)

    return {
        "site_id": site_id,
        "preemptive_scale": typical_spike["probability"] > 0.6,
        "typical_spike": typical_spike
    }


@app.post("/v1/deploy/rollback")
def deploy_rollback(payload: dict):
    """Record rollback event and update model weights negatively."""
    site_id = payload.get("site_id")
    reason = payload.get("reason")

    memory.record_rollback(site_id, {
        "reason": reason,
        "timestamp": datetime.utcnow().isoformat()
    })

    # Feedback loop: recent deploys leading to rollback get downweighted
    graph_analyzer.penalize_recent_pattern(site_id)

    return {"status": "rollback_recorded", "site_id": site_id}


@app.post("/v1/scale")
def apply_scale_intent(intent: ScaleIntent):
    """Apply a declarative scaling intent from the customer's repo contract."""
    memory.record_intent(intent.site_id, intent.dict())

    current = scaler.current_state(intent.site_id)
    plan = scaler.plan_from_intent(intent.site_id, intent.dict(), current)

    return {
        "site_id": intent.site_id,
        "current_state": current,
        "planned_state": plan,
        "estimated_cost": scaler.estimate_cost(plan)
    }


@app.get("/v1/sites/{site_id}/memory")
def get_site_memory(site_id: str):
    """Expose agent memory for debugging / transparency."""
    return {
        "site_id": site_id,
        "deploys": memory.get_recent_deploys(site_id, limit=20),
        "rollbacks": memory.get_rollbacks(site_id),
        "intents": memory.get_intents(site_id),
        "known_quirks": memory.get_quirks(site_id)
    }


@app.get("/v1/fleet/intelligence")
def fleet_intelligence():
    """
    Cross-site pattern detection for agency customers.
    Identifies plugin conflicts, shared vulnerability windows, etc.
    """
    return graph_analyzer.fleet_wide_analysis()


@app.get("/demo/predict")
def demo_predict():
    """Interactive demo endpoint: simulates a deploy prediction."""
    demo_event = DeployEvent(
        site_id="demo-store-01",
        commit_sha="a1b2c3d",
        branch="main",
        changed_files=["woocommerce/checkout.php", "plugins/elementor/core.php"],
        plugin_changes=["woocommerce"],
    )
    return receive_deploy(demo_event)
