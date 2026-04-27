"""
SpikePredictor

Predicts post-deploy traffic spikes and resource exhaustion using:
1. Deploy-graph patterns (what changed -> historical impact)
2. Time-series context (day-of-week, seasonality, marketing calendar)
3. Fleet-wide analogs (similar sites that deployed similar changes)

In a production system, this would use a lightweight ML model
(Prophet, XGBoost, or a small neural net) trained on the deploy graph.
For the PoC, we use a rule-based system with probabilistic weights
derived from agent memory.
"""

import random
from datetime import datetime
from typing import Any, Dict, List, Optional


class SpikePredictor:
    def __init__(self, memory_store):
        self.memory = memory_store
        # Weighted heuristics for the PoC
        self.file_weights = {
            "woocommerce": 0.35,
            "checkout": 0.40,
            "cart": 0.35,
            "elementor": 0.15,
            "wpml": 0.20,
            "admin-ajax": 0.25,
            "functions.php": 0.10,
            "plugin": 0.15,
            "theme": 0.08,
        }

    def predict(self, site_id: str, deploy_event: Dict[str, Any], graph_insights: Dict[str, Any]) -> Dict[str, Any]:
        """
        Returns a prediction dict with:
        - predicted_traffic_change: float (e.g. 1.45 = +45%)
        - probability: float 0-1
        - confidence: low | medium | high
        - primary_trigger: str (the file/plugin pattern driving the prediction)
        - expected_peak_seconds: int (time after deploy when peak hits)
        """
        changed_files = deploy_event.get("changed_files", [])
        branch = deploy_event.get("branch", "main")
        plugin_changes = deploy_event.get("plugin_changes", [])

        base_probability = 0.1
        max_multiplier = 1.0
        primary_trigger = None

        # Heuristic: plugin updates are riskier than content changes
        if plugin_changes:
            base_probability += 0.15 * len(plugin_changes)
            primary_trigger = plugin_changes[0]

        for f in changed_files:
            f_lower = f.lower()
            for keyword, weight in self.file_weights.items():
                if keyword in f_lower:
                    base_probability += weight
                    if max_multiplier < (1.0 + weight):
                        max_multiplier = 1.0 + weight
                        primary_trigger = keyword

        # Branch factor: main deploys are "real" traffic; feature branches are not
        if branch == "main":
            base_probability += 0.2
            max_multiplier += 0.1

        # Memory factor: has this site had post-deploy spikes before?
        memory_factor = self._memory_spike_factor(site_id)
        base_probability += memory_factor

        # Fleet analog factor: did similar sites spike after similar deploys?
        fleet_factor = graph_insights.get("fleet_analog_spike_rate", 0.0)
        base_probability += fleet_factor * 0.3

        # Clamp
        probability = min(base_probability, 0.95)
        predicted_multiplier = min(max_multiplier + memory_factor, 3.0)

        confidence = self._confidence(base_probability, len(changed_files))
        peak_time = self._estimate_peak_time(primary_trigger, changed_files)

        return {
            "predicted_traffic_multiplier": round(predicted_multiplier, 2),
            "predicted_traffic_change": f"+{int((predicted_multiplier - 1) * 100)}%",
            "probability": round(probability, 2),
            "confidence": confidence,
            "primary_trigger": primary_trigger or "general_deploy",
            "expected_peak_seconds": peak_time,
            "model_version": "poc-heuristic-v0.1",
        }

    def estimate_typical_post_deploy_spike(self, site_id: str, recent_deploys: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Used by the CI webhook to decide on preemptive scaling."""
        if not recent_deploys:
            return {"probability": 0.0, "typical_multiplier": 1.0}

        spike_count = sum(1 for d in recent_deploys if d.get("prediction", {}).get("probability", 0) > 0.5)
        probability = spike_count / len(recent_deploys)

        multipliers = [d["prediction"]["predicted_traffic_multiplier"] for d in recent_deploys if "prediction" in d]
        typical_multiplier = sum(multipliers) / len(multipliers) if multipliers else 1.0

        return {
            "probability": round(probability, 2),
            "typical_multiplier": round(typical_multiplier, 2),
            "sample_size": len(recent_deploys)
        }

    def _memory_spike_factor(self, site_id: str) -> float:
        """Query agent memory: does this site historically spike after deploys?"""
        deploys = self.memory.get_recent_deploys(site_id, limit=10)
        if not deploys:
            return 0.0

        spike_memory = sum(1 for d in deploys if d.get("prediction", {}).get("probability", 0) > 0.6)
        return 0.05 * spike_memory

    def _confidence(self, probability: float, file_count: int) -> str:
        if file_count < 2 and probability < 0.4:
            return "low"
        if probability > 0.7 and file_count > 3:
            return "high"
        return "medium"

    def _estimate_peak_time(self, trigger: Optional[str], files: List[str]) -> int:
        """Estimate seconds until peak based on change type."""
        if trigger in ["checkout", "cart", "woocommerce"]:
            return 180  # 3 min: checkout changes hit fast
        if "admin-ajax" in str(files).lower():
            return 60   # 1 min: ajax endpoints are immediate
        if trigger in ["plugin", "theme"]:
            return 300  # 5 min: plugin changes take a bit to manifest
        return 240      # 4 min: default
