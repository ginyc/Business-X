terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

# Common labels for cost tracking
locals {
  common_labels = {
    solution        = "solution-serverless"
    deployment_type = "cloudrun-firestore"
    app             = "todoism"
    managed_by      = "terraform"
    cloud           = "gcp"
  }
}

# Enable required APIs
resource "google_project_service" "cloudrun" {
  service            = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "firestore" {
  service            = "firestore.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "storage" {
  service            = "storage-api.googleapis.com"
  disable_on_destroy = false
}

# Firestore Database
resource "google_firestore_database" "database" {
  project     = var.gcp_project_id
  name        = "(default)"
  location_id = var.firestore_location
  type        = "FIRESTORE_NATIVE"

  depends_on = [google_project_service.firestore]
}

# Service Account for Cloud Run
resource "google_service_account" "cloudrun_sa" {
  account_id   = "todoism-cloudrun-sa"
  # Note: google_service_account does not support labels natively
  display_name = "Cloud Run Service Account for Todoism"
}

# Grant Firestore access to Cloud Run service account
resource "google_project_iam_member" "firestore_user" {
  project = var.gcp_project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.cloudrun_sa.email}"
}

# Cloud Run Service
resource "google_cloud_run_v2_service" "app" {
  name     = "todoism-service-s3"
  location = var.gcp_region
  labels = merge(local.common_labels, {
    component = "compute"
  })

  template {
    containers {
      image = "docker.io/jianutcs/todoism:cloudrun"

      ports {
        container_port = 5000
      }

      env {
        name  = "FIRESTORE_PROJECT_ID"
        value = var.gcp_project_id
      }

      env {
        name  = "USE_FIRESTORE"
        value = "true"
      }

      env {
        name  = "GCP_PROJECT"
        value = var.gcp_project_id
      }

      resources {
        limits = {
          cpu    = var.cloud_run_cpu
          memory = var.cloud_run_memory
        }
      }
    }

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    timeout          = "300s"
    service_account  = google_service_account.cloudrun_sa.email
  }

  traffic {
    type    = "TRAFFIC_TARGET_ALLOCATION_TYPE_LATEST"
    percent = 100
  }

  depends_on = [
    google_project_service.cloudrun,
    google_firestore_database.database
  ]
}

# Cloud Run IAM - Allow unauthenticated access
resource "google_cloud_run_service_iam_member" "public_access" {
  service  = google_cloud_run_v2_service.app.name
  location = google_cloud_run_v2_service.app.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# Cloud Storage bucket for static assets
resource "google_storage_bucket" "static_assets" {
  name          = "${var.gcp_project_id}-todoism-static-s3"
  location      = var.gcp_region
  force_destroy = true
  labels = merge(local.common_labels, {
    component = "storage"
  })

  uniform_bucket_level_access = true

  website {
    main_page_suffix = "index.html"
    not_found_page   = "404.html"
  }

  depends_on = [google_project_service.storage]
}

resource "google_storage_bucket_iam_member" "public_read" {
  bucket = google_storage_bucket.static_assets.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}

# Cloud CDN Backend Bucket
resource "google_compute_backend_bucket" "static_backend" {
  name        = "todoism-static-backend-s3"
  bucket_name = google_storage_bucket.static_assets.name
  enable_cdn  = var.enable_cdn

}

# Cloud CDN URL Map
resource "google_compute_url_map" "cdn" {
  count           = var.enable_cdn ? 1 : 0
  name            = "todoism-cdn-url-map"
  default_service = google_compute_backend_bucket.static_backend.id

}

# Global HTTP Proxy
resource "google_compute_target_http_proxy" "cdn" {
  count   = var.enable_cdn ? 1 : 0
  name    = "todoism-cdn-proxy"
  url_map = google_compute_url_map.cdn[0].id

}

# Global Forwarding Rule
resource "google_compute_global_forwarding_rule" "cdn" {
  count      = var.enable_cdn ? 1 : 0
  name       = "todoism-cdn-forwarding-rule"
  target     = google_compute_target_http_proxy.cdn[0].id
  port_range = "80"

  labels = merge(local.common_labels, {
    component = "loadbalancer"
  })
}

# Cloud Scheduler (for keeping Cloud Run warm)
resource "google_cloud_scheduler_job" "warmup" {
  count       = var.enable_warmup_scheduler ? 1 : 0
  name        = "todoism-warmup-s3"
  description = "Keep Cloud Run instance warm"
  schedule    = "*/5 * * * *"
  time_zone   = "UTC"

  http_target {
    http_method = "GET"
    uri         = "${google_cloud_run_v2_service.app.uri}/health"
  }

  depends_on = [google_cloud_run_v2_service.app]
}

# Cloud Monitoring Alert
resource "google_monitoring_alert_policy" "high_latency" {
  count        = var.enable_monitoring ? 1 : 0
  display_name = "High Latency Alert"
  combiner     = "OR"

  conditions {
    display_name = "Cloud Run request latency"

    condition_threshold {
      filter          = "resource.type=\"cloud_run_revision\" AND metric.type=\"run.googleapis.com/request_latencies\""
      duration        = "60s"
      comparison      = "COMPARISON_GT"
      threshold_value = 1000

      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_DELTA"
      }
    }
  }

  notification_channels = []

  user_labels = merge(local.common_labels, {
    component = "monitoring"
  })

  alert_strategy {
    auto_close = "1800s"
  }
}

# Budget Alert
resource "google_billing_budget" "monthly_budget" {
  count           = var.enable_budget_alert && var.billing_account_id != "" ? 1 : 0
  billing_account = var.billing_account_id
  display_name    = "Todoism Monthly Budget"

  budget_filter {
    projects = ["projects/${var.gcp_project_id}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = var.monthly_budget_amount
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }

  threshold_rules {
    threshold_percent = 0.9
  }

  threshold_rules {
    threshold_percent = 1.0
  }
}
