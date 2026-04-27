output "cluster_name" {
  description = "GKE cluster name"
  value       = google_container_cluster.wp_autoscale.name
}

output "cluster_endpoint" {
  description = "GKE cluster endpoint"
  value       = google_container_cluster.wp_autoscale.endpoint
}

output "database_connection_name" {
  description = "Cloud SQL connection name for proxy"
  value       = google_sql_database_instance.wp_primary.connection_name
}

output "deploy_events_topic" {
  description = "Pub/Sub topic for deploy events"
  value       = google_pubsub_topic.deploy_events.name
}
