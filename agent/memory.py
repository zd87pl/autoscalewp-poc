"""
AgentMemory

Persistent memory layer for the AutoscaleWP agent.
In production, this would be PostgreSQL + Redis or a vector DB.
For the PoC, we use in-memory structures with JSON serialization
to demonstrate the concept.

Key capabilities:
- Per-site deploy history
- Rollback tracking (negative reinforcement)
- Declarative intent storage
- "Quirks" — learned stack-specific anomalies
"""

import json
import os
from collections import defaultdict
from typing import Any, Dict, List, Optional


class AgentMemory:
    def __init__(self, persistence_path: Optional[str] = None):
        self.persistence_path = persistence_path or os.environ.get("AGENT_MEMORY_PATH", "/tmp/agent_memory.json")
        # In-memory store: site_id -> {deploys, rollbacks, intents, quirks}
        self._store: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            "deploys": [],
            "rollbacks": [],
            "intents": [],
            "quirks": []
        })
        self._load()

    def _load(self):
        if os.path.exists(self.persistence_path):
            try:
                with open(self.persistence_path, "r") as f:
                    raw = json.load(f)
                    for site_id, data in raw.items():
                        self._store[site_id] = data
            except Exception:
                pass

    def _save(self):
        with open(self.persistence_path, "w") as f:
            json.dump(dict(self._store), f, indent=2, default=str)

    def record_deploy(self, site_id: str, deploy_record: Dict[str, Any]):
        self._store[site_id]["deploys"].insert(0, deploy_record)
        # Keep last 100 deploys
        self._store[site_id]["deploys"] = self._store[site_id]["deploys"][:100]
        self._extract_quirk(site_id, deploy_record)
        self._save()

    def record_rollback(self, site_id: str, rollback_record: Dict[str, Any]):
        self._store[site_id]["rollbacks"].insert(0, rollback_record)
        self._store[site_id]["rollbacks"] = self._store[site_id]["rollbacks"][:50]
        self._save()

    def record_intent(self, site_id: str, intent: Dict[str, Any]):
        self._store[site_id]["intents"].insert(0, intent)
        self._store[site_id]["intents"] = self._store[site_id]["intents"][:20]
        self._save()

    def get_recent_deploys(self, site_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        return self._store[site_id]["deploys"][:limit]

    def get_rollbacks(self, site_id: str) -> List[Dict[str, Any]]:
        return self._store[site_id]["rollbacks"]

    def get_intents(self, site_id: str) -> List[Dict[str, Any]]:
        return self._store[site_id]["intents"]

    def get_quirks(self, site_id: str) -> List[Dict[str, Any]]:
        return self._store[site_id]["quirks"]

    def list_sites(self) -> List[str]:
        return list(self._store.keys())

    def site_memory_size(self, site_id: str) -> int:
        return len(self._store[site_id]["deploys"])

    def _extract_quirk(self, site_id: str, deploy_record: Dict[str, Any]):
        """
        Learn stack quirks from deploy outcomes.
        PoC rule: if a deploy involved 'elementor' + 'wpml' and had high prediction,
        record it as a known memory-heavy combo.
        """
        files = deploy_record.get("changed_files", [])
        prediction = deploy_record.get("prediction", {})
        file_str = " ".join(files).lower()
        if "elementor" in file_str and "wpml" in file_str and prediction.get("probability", 0) > 0.4:
            quirk = {
                "pattern": "elementor + wpml",
                "observation": "historically_memory_intensive",
                "recommendation": "preemptively_restart_php_fpm_after_deploy",
                "confidence": "medium"
            }
            if quirk not in self._store[site_id]["quirks"]:
                self._store[site_id]["quirks"].append(quirk)
