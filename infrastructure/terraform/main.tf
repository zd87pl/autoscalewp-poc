# WP Engine Atlas + GCP Infrastructure for AutoscaleWP PoC
# In production, this would provision the full stack including Atlas environments,
# GKE clusters, and Cloud SQL. For the PoC, we show the wiring patterns.

terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.23"
    }
  }
}

provider "google" {
  project = var.gcp_project
  region  = var.gcp_region
}

# GKE Autopilot cluster — serverless Kubernetes, ideal for autoscale workloads
resource "google_container_cluster" "wp_autoscale" {
  name     = "wp-autoscale-${var.environment}"
  location = var.gcp_region

  enable_autopilot = true

  network    = google_compute_network.wp_vpc.name
  subnetwork = google_compute_subnetwork.wp_subnet.name

  # WP Engine Atlas integration: workload identity for secure API calls
  workload_identity_config {
    workload_pool = "${var.gcp_project}.svc.id.goog"
  }
}

resource "google_compute_network" "wp_vpc" {
  name                    = "wp-vpc-${var.environment}"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "wp_subnet" {
  name          = "wp-subnet-${var.environment}"
  ip_cidr_range = "10.0.0.0/18"
  region        = var.gcp_region
  network       = google_compute_network.wp_vpc.id
}

# Cloud SQL for WordPress — read replicas managed by the agent
resource "google_sql_database_instance" "wp_primary" {
  name             = "wp-primary-${var.environment}"
  database_version = "MYSQL_8_0"
  region           = var.gcp_region

  settings {
    tier              = var.db_tier
    availability_type = var.environment == "production" ? "REGIONAL" : "ZONAL"

    # Agent-managed read replica scaling
    insights_config {
      query_insights_enabled = true
    }
  }
}

# Pub/Sub topic for deploy events → agent ingestion
resource "google_pubsub_topic" "deploy_events" {
  name = "wp-deploy-events-${var.environment}"
}

# Service account for the agent — least privilege
resource "google_service_account" "agent_sa" {
  account_id   = "autoscalewp-agent"
  display_name = "AutoscaleWP Agent"
}

resource "google_project_iam_member" "agent_gke" {
  role   = "roles/container.developer"
  member = "serviceAccount:${google_service_account.agent_sa.email}"
}

resource "google_project_iam_member" "agent_pubsub" {
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.agent_sa.email}"
}
