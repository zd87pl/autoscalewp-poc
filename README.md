# AutoscaleWP — Agentic Managed WordPress

> The AI infrastructure agent for teams who deploy WordPress like software engineers.

## What is this?

A proof-of-concept for a **CI/CD-native, dev-centric managed WordPress platform** that uses agentic AI to predict traffic spikes before they happen, autoscale infrastructure preemptively, and accumulate institutional memory across every deploy.

Built for:
- Headless WordPress engineers running Next.js/Nuxt frontends
- Agency DevOps leads managing 50-500 sites
- WooCommerce platform engineers who treat infrastructure as code

## Core Unfair Advantages Demonstrated

1. **Deploy-Graph Data Flywheel** — Every Git push trains the prediction model
2. **Infrastructure-as-Code Lock-In** — Declarative intent files live in your repo
3. **Agent Memory** — Persistent AI memory of your stack's quirks, failures, and optimizations
4. **Predictive Pre-Emption** — Scale *before* the spike using spot/preemptible compute
5. **Fleet Intelligence** — Cross-site pattern detection for agency-wide protection

## Quick Start

```bash
# Clone and enter
git clone https://github.com/zd87pl/autoscalewp-poc.git
cd autoscalewp-poc

# Start the agent locally
cd agent
pip install -r requirements.txt
python -m uvicorn main:app --reload

# In another terminal, trigger a simulated deploy
curl -X POST http://localhost:8000/v1/deploy \
  -H "Content-Type: application/json" \
  -d '{
    "site_id": "demo-store-01",
    "commit_sha": "abc123",
    "branch": "main",
    "changed_files": ["woocommerce/checkout.php", "plugins/elementor/core.php"]
  }'
```

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full technical breakdown.

## Repo Structure

```
├── .github/workflows/
│   └── deploy.yml              # CI/CD with agentic gates
├── agent/
│   ├── main.py                 # FastAPI agent server
│   ├── predictor.py            # ML spike prediction
│   ├── scaler.py               # Scaling orchestrator
│   ├── memory.py               # Agent memory layer
│   ├── deploy_graph.py         # Deploy graph analyzer
│   └── Dockerfile
├── contracts/
│   └── autoscale.yml           # Declarative infrastructure intent
├── infrastructure/
│   ├── terraform/              # GCP + WP Engine Atlas patterns
│   └── kubernetes/             # K8s manifests with HPA
├── cli/
│   └── autoscalewp.py          # Developer CLI
└── wordpress/
    └── Dockerfile              # Optimized WP container
```

## Status

**PoC / Experimental** — Not production-ready. Demonstrates concepts for fundraising and technical validation.

## License

MIT
