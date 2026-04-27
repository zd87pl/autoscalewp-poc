"""
DeployGraphAnalyzer

Analyzes causal chains between code changes and infrastructure behavior.
Fleet-wide pattern detection for agency/multi-site customers.

Concepts:
- Deploy node: a git push with metadata
- Impact edge: observed infrastructure change within N minutes post-deploy
- Fleet analog: similar sites that deployed similar changes
"""

from collections import Counter, defaultdict
from typing import Any, Dict, List


class DeployGraphAnalyzer:
    def __init__(self, memory_store):
        self.memory = memory_store

    def analyze(self, site_id: str, deploy_event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze a single deploy event in context of historical graph.
        """
        changed_files = deploy_event.get("changed_files", [])
        plugins = deploy_event.get("plugin_changes", [])

        # Has this exact file pattern caused issues before on this site?
        historical_hit_rate = self._pattern_hit_rate(site_id, changed_files)

        # Fleet analog: what % of sites with similar changes spiked?
        fleet_analog = self._fleet_analog_analysis(changed_files, plugins)

        # Detect known conflict pairs from memory
        conflict_warnings = self._detect_conflict_pairs(site_id, changed_files, plugins)

        return {
            "pattern_hit_rate": round(historical_hit_rate, 2),
            "fleet_analog_spike_rate": round(fleet_analog["spike_rate"], 2),
            "fleet_analog_sample_size": fleet_analog["sample_size"],
            "conflict_warnings": conflict_warnings,
            "known_failure_signatures": self._known_failure_signatures(changed_files),
        }

    def penalize_recent_pattern(self, site_id: str):
        """
        After a rollback, downgrade the weight of recent deploy patterns
        so the predictor is less likely to recommend aggressive scaling
        for similar future deploys.
        """
        deploys = self.memory.get_recent_deploys(site_id, limit=3)
        for d in deploys:
            d["prediction"]["probability"] = max(0.0, d["prediction"].get("probability", 0.5) - 0.2)
            d["prediction"]["confidence"] = "low"

    def fleet_wide_analysis(self) -> Dict[str, Any]:
        """
        Cross-site intelligence for agency dashboard.
        """
        all_sites = self.memory.list_sites()
        plugin_counter = Counter()
        rollback_rate_by_plugin = defaultdict(lambda: {"rollbacks": 0, "deploys": 0})
        hot_patterns = []

        for site_id in all_sites:
            deploys = self.memory.get_recent_deploys(site_id, limit=20)
            rollbacks = self.memory.get_rollbacks(site_id)
            for d in deploys:
                plugins = d.get("plugin_changes", [])
                for p in plugins:
                    plugin_counter[p] += 1
                    rollback_rate_by_plugin[p]["deploys"] += 1
            for r in rollbacks:
                # Attribute rollback to most recently deployed plugin(s)
                if deploys:
                    for p in deploys[0].get("plugin_changes", []):
                        rollback_rate_by_plugin[p]["rollbacks"] += 1

        # Find high-risk plugins
        for plugin, counts in rollback_rate_by_plugin.items():
            if counts["deploys"] > 3:
                rate = counts["rollbacks"] / counts["deploys"]
                if rate > 0.25:
                    hot_patterns.append({
                        "plugin": plugin,
                        "rollback_rate": round(rate, 2),
                        "sample_deploys": counts["deploys"]
                    })

        return {
            "sites_monitored": len(all_sites),
            "most_deployed_plugins": plugin_counter.most_common(5),
            "high_risk_plugins": hot_patterns,
            "recommendation": "preemptive_scale_before_plugin_updates" if hot_patterns else "none",
        }

    def _pattern_hit_rate(self, site_id: str, changed_files: List[str]) -> float:
        deploys = self.memory.get_recent_deploys(site_id, limit=20)
        if not deploys:
            return 0.0

        hits = 0
        for d in deploys:
            prev_files = d.get("changed_files", [])
            overlap = set(f.lower() for f in prev_files) & set(f.lower() for f in changed_files)
            if len(overlap) >= max(1, len(changed_files) // 2):
                if d.get("prediction", {}).get("probability", 0) > 0.5:
                    hits += 1

        return hits / len(deploys)

    def _fleet_analog_analysis(self, changed_files: List[str], plugins: List[str]) -> Dict[str, Any]:
        all_sites = self.memory.list_sites()
        analog_hits = 0
        analog_spikes = 0

        for site_id in all_sites:
            deploys = self.memory.get_recent_deploys(site_id, limit=10)
            for d in deploys:
                prev_plugins = d.get("plugin_changes", [])
                if set(prev_plugins) & set(plugins):
                    analog_hits += 1
                    if d.get("prediction", {}).get("probability", 0) > 0.5:
                        analog_spikes += 1

        rate = analog_spikes / analog_hits if analog_hits else 0.0
        return {"spike_rate": rate, "sample_size": analog_hits}

    def _detect_conflict_pairs(self, site_id: str, changed_files: List[str], plugins: List[str]) -> List[str]:
        warnings = []
        all_items = [f.lower() for f in changed_files] + [p.lower() for p in plugins]
        if "yoast" in all_items and "woocommerce" in all_items:
            warnings.append("yoast_woo_interaction_historically_cpu_heavy")
        if "elementor" in all_items and "wpml" in all_items:
            warnings.append("elementor_wpml_memory_leak_signature")
        return warnings

    def _known_failure_signatures(self, changed_files: List[str]) -> List[str]:
        sigs = []
        lowered = " ".join(changed_files).lower()
        if "functions.php" in lowered and "header" in lowered:
            sigs.append("theme_header_change_may_break_cdn_cache")
        if "wp-config" in lowered:
            sigs.append("config_change_requires_opcache_flush")
        return sigs
