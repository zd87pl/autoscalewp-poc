"""
ScalingOrchestrator

Translates predictions and declarative intents into infrastructure actions.
In production, this would call WP Engine Atlas APIs, GCP Autoscaler,
or Kubernetes HPA. For the PoC, we simulate the control plane and
emit structured "plans" that a real driver would execute.
"""

import math
from typing import Any, Dict


class ScalingOrchestrator:
    # Simulated cost model: $ per node per day
    NODE_COST_PER_DAY = 12.0

    def __init__(self, memory_store):
        self.memory = memory_store
        # Simulated current state store
        self._simulated_state: Dict[str, Dict[str, Any]] = {}

    def recommend(self, site_id: str, prediction: Dict[str, Any]) -> Dict[str, Any]:
        """
        Given a prediction, recommend a scaling action.
        """
        prob = prediction.get("probability", 0)
        multiplier = prediction.get("predicted_traffic_multiplier", 1.0)

        current_nodes = self._simulated_state.get(site_id, {}).get("nodes", 2)
        intent = self.memory.get_intents(site_id)
        max_nodes = intent.get("max_nodes", 20) if intent else 20
        cost_ceiling = intent.get("cost_ceiling_usd", 500.0) if intent else 500.0

        if prob < 0.3:
            action = "hold"
            target_nodes = current_nodes
        elif prob < 0.6:
            action = "prewarm"
            target_nodes = min(math.ceil(current_nodes * 1.3), max_nodes)
        else:
            action = "preemptive_scale"
            target_nodes = min(math.ceil(current_nodes * multiplier), max_nodes)

        # Hard ceiling: cost guardrail
        max_affordable = math.floor(cost_ceiling / self.NODE_COST_PER_DAY)
        if target_nodes > max_affordable:
            target_nodes = max(max_affordable, current_nodes)
            action = "scale_capped_by_cost"

        estimated_cost = target_nodes * self.NODE_COST_PER_DAY

        return {
            "action": action,
            "current_nodes": current_nodes,
            "target_nodes": target_nodes,
            "estimated_cost_per_day": round(estimated_cost, 2),
            "cost_ceiling": cost_ceiling,
            "max_nodes_allowed": max_nodes,
            "reason": f"prediction_probability={prob}, multiplier={multiplier}",
        }

    def execute_preemptive_scale(self, site_id: str, typical_spike: Dict[str, Any]):
        """
        Called by CI webhook. In production, this would POST to WP Engine / GCP.
        """
        current = self._simulated_state.get(site_id, {"nodes": 2})
        target = math.ceil(current["nodes"] * typical_spike.get("typical_multiplier", 1.2))
        self._simulated_state[site_id] = {"nodes": target, "last_action": "preemptive_scale"}

    def plan_from_intent(self, site_id: str, intent: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        Reconcile a declarative ScaleIntent with current state.
        """
        target = max(intent.get("min_nodes", 2), min(intent.get("max_nodes", 20), current.get("nodes", 2)))
        return {
            "nodes": target,
            "strategy": intent.get("strategy", "predictive"),
            "auto_repair": True,
        }

    def current_state(self, site_id: str) -> Dict[str, Any]:
        return self._simulated_state.get(site_id, {"nodes": 2, "last_action": "none"})

    def estimate_cost(self, plan: Dict[str, Any]) -> float:
        nodes = plan.get("nodes", 2)
        return round(nodes * self.NODE_COST_PER_DAY, 2)
