# AutoscaleWP Architecture

## Overview

AutoscaleWP is an **agentic AI infrastructure layer** that sits between your Git workflow and your WordPress hosting. It is not a host itself — it is an intelligence layer that controls scaling, predicts traffic, and accumulates memory.

```
Developer Push
      ↓
GitHub Actions / GitLab CI
      ↓
Agentic Review (predict impact)
      ↓
Canary Deploy with Health Gate
      ↓
AutoscaleWP Agent
   ├── Predictor (spike probability)
   ├── Deploy Graph Analyzer (causal chains)
   ├── Memory (per-site history + quirks)
   └── Scaler (orchestrate WP Engine / GCP)
      ↓
WP Engine Atlas / GKE
```

## Core Components

### 1. Agent Server (`agent/`)

A FastAPI service that exposes the control plane.

**Endpoints:**
- `POST /v1/deploy` — Ingest deploy event, return prediction + recommendation
- `POST /v1/deploy/start` — CI webhook; may trigger preemptive scaling
- `POST /v1/deploy/rollback` — Record failure, penalize pattern
- `POST /v1/scale` — Apply declarative intent from repo contract
- `GET /v1/sites/{id}/memory` — Debug agent memory
- `GET /v1/fleet/intelligence` — Cross-site risk detection

### 2. Predictor (`predictor.py`)

Uses a hybrid model for the PoC:
- **Heuristic layer**: weighted rules based on changed files (WooCommerce checkout = high weight)
- **Memory layer**: per-site historical spike rate
- **Fleet layer**: analog site behavior for similar deploys

Production path: Replace heuristics with XGBoost or small Transformer trained on deploy graph sequences.

### 3. Deploy Graph Analyzer (`deploy_graph.py`)

Treats every deploy as a node in a causal graph.

- **Pattern hit rate**: Has this file combination caused issues before?
- **Fleet analogs**: What happened on other sites with the same plugin update?
- **Conflict detection**: Known bad pairs (e.g., Elementor + WPML memory leak signature)
- **Failure signatures**: Theme header changes breaking CDN cache, etc.

### 4. Agent Memory (`memory.py`)

Persistent (JSON-backed in PoC, PostgreSQL in production) store of:
- Deploy history with predictions
- Rollback events (negative reinforcement)
- Declarative intents from repo contracts
- **Quirks**: Automatically learned stack anomalies

Example learned quirk:
```json
{
  "pattern": "elementor + wpml",
  "observation": "historically_memory_intensive",
  "recommendation": "preemptively_restart_php_fpm_after_deploy"
}
```

### 5. Scaling Orchestrator (`scaler.py`)

Translates predictions into infrastructure plans.

- Respects cost ceilings from `autoscale.yml`
- Chooses between: `hold`, `prewarm`, `preemptive_scale`, `scale_capped_by_cost`
- In production: calls WP Engine Atlas API, GCP Autoscaler, or K8s HPA

### 6. Declarative Intent Contract (`contracts/autoscale.yml`)

Lives in the customer's repo at `.wpengine/autoscale.yml`.

Version-controlled infrastructure policy that the agent reconciles on every deploy. Creates **workflow lock-in**: migrating away means losing the agent that interprets and enforces this contract.

### 7. CI/CD Integration (`.github/workflows/deploy.yml`)

Demonstrates the agentic gate pattern:
1. Build container
2. **Agent analyzes deploy impact** → posts PR comment
3. Canary rollout (10%)
4. **Agent health gate** watches for 5 minutes
5. Auto-promote to 100% or auto-rollback

## Data Flow

```
Git Push
  │
  └▶ Deploy Event → Agent API
              │
              ├▶ Deploy Graph Analyzer (pattern matching + fleet analogs)
              ├▶ Predictor (spike probability + timeline)
              └▶ Scaler (cost-aware plan)
                          │
                          ├▶ Preemptive scale (if probability > 0.6)
                          └▶ Hold / Prewarm (if lower)
              │
              └▶ Record in Agent Memory
                          │
                          └▶ Update quirks, penalize if rollback
```

## Infrastructure

### Kubernetes (GKE Autopilot)

- **Deployment**: WordPress + Cloud SQL Proxy + Agent Sidecar
- **HPA**: Baseline autoscaling on CPU/memory; annotations allow agent to override
- **Ingress**: GCE L7 with CDN

### WP Engine Atlas Integration

PoC simulates the API contract. In production:
- Agent calls Atlas GraphQL API to create/resize environments
- Leverages Atlas's container platform for sub-10s container spinup
- Single billing: WP Engine base + AutoscaleWP agent fee on one invoice

### Cost Arbitrage

The predictive model enables **pre-emptive scaling** 3-5 minutes before traffic hits. This allows purchasing:
- Spot/preemptible instances at 30-60% discount
- WP Engine reserved pool capacity before on-demand pricing kicks in

## Security

- Workload Identity for GCP API access (no long-lived service account keys)
- CI secrets scoped per-environment
- Agent sidecar runs with read-only metrics access; no shell access to WordPress container

## PoC Limitations

- Predictor is heuristic-based, not a trained ML model
- Memory uses JSON file, not a database
- Scaler simulates infrastructure actions; does not call real WP Engine APIs
- No TLS/mTLS on agent API
- Single-node agent; no HA

## Production Roadmap

| Milestone | Target |
|-----------|--------|
| v0.2 | PostgreSQL + Redis memory backend |
| v0.3 | XGBoost predictor with 90-day retraining |
| v0.4 | WP Engine Atlas API integration |
| v0.5 | Fleet intelligence dashboard for agencies |
| v0.6 | Slack/Discord bot for conversational control |
| v1.0 | General availability with SOC 2 Type II |
