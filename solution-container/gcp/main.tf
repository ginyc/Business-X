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
  project = var.gcp_project_id
  region  = var.gcp_region
}

# Common labels for cost tracking
locals {
  common_labels = {
    solution        = "solution-container"
    deployment_type = "gke-cloudsql"
    app             = "todoism"
    managed_by      = "terraform"
    cloud           = "gcp"
  }
}

# Enable required APIs
resource "google_project_service" "container" {
  service            = "container.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "sqladmin" {
  service            = "sqladmin.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "servicenetworking" {
  service            = "servicenetworking.googleapis.com"
  disable_on_destroy = false
}

# VPC Network
resource "google_compute_network" "main" {
  name                    = "todoism-network-s2"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "main" {
  name          = "todoism-subnet-s2"
  ip_cidr_range = "10.0.0.0/24"
  region        = var.gcp_region
  network       = google_compute_network.main.id

  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "10.1.0.0/16"
  }

  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = "10.2.0.0/16"
  }
}

# Private VPC Connection for Cloud SQL
resource "google_compute_global_address" "private_ip_address" {
  name          = "todoism-private-ip-s2"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 16
  network       = google_compute_network.main.id

  labels = merge(local.common_labels, {
    component = "network"
  })
}

resource "google_service_networking_connection" "private_vpc_connection" {
  network                 = google_compute_network.main.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.private_ip_address.name]

  depends_on = [google_project_service.servicenetworking]
}

# Cloud SQL Instance
resource "google_sql_database_instance" "postgres" {
  name             = "todoism-db-instance-s2"
  database_version = "POSTGRES_15"
  region           = var.gcp_region

  settings {
    tier              = var.db_tier
    availability_type = "ZONAL"
    disk_size         = 10
    disk_type         = "PD_SSD"

    user_labels = merge(local.common_labels, {
      component = "database"
    })

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.main.id
    }

    backup_configuration {
      enabled = false
    }
  }

  deletion_protection = false

  depends_on = [
    google_project_service.sqladmin,
    google_service_networking_connection.private_vpc_connection
  ]
}

resource "google_sql_database" "database" {
  name     = var.db_name
  instance = google_sql_database_instance.postgres.name
}

resource "google_sql_user" "user" {
  name     = var.db_username
  instance = google_sql_database_instance.postgres.name
  password = var.db_password
}

# GKE Cluster
resource "google_container_cluster" "primary" {
  name     = "todoism-gke-cluster"
  location = var.gcp_region

  resource_labels = merge(local.common_labels, {
    component = "compute"
  })

  remove_default_node_pool = true
  initial_node_count       = 1

  network    = google_compute_network.main.name
  subnetwork = google_compute_subnetwork.main.name

  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }

  workload_identity_config {
    workload_pool = "${var.gcp_project_id}.svc.id.goog"
  }

  deletion_protection = false

  depends_on = [
    google_project_service.container
  ]
}

resource "google_container_node_pool" "primary_nodes" {
  name       = "todoism-node-pool"
  location   = var.gcp_region
  cluster    = google_container_cluster.primary.name
  node_count = var.gke_node_count

  # GCP resource-level labels for billing attribution
  node_config {
    preemptible  = var.use_preemptible
    machine_type = var.gke_machine_type
    disk_size_gb = 50     
    disk_type    = "pd-standard"
    # resource_labels: GCP billing labels applied to the node pool resource itself
    resource_labels = merge(local.common_labels, {
      component = "compute"
    })

    # labels: Kubernetes node labels (for scheduling, not billing)
    labels = {
      app             = "todoism"
      solution        = "solution-container"
    }

    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform"
    ]

    metadata = {
      disable-legacy-endpoints = "true"
    }
  }

  autoscaling {
    min_node_count = var.gke_min_nodes
    max_node_count = var.gke_max_nodes
  }
}

# Configure Kubernetes provider
data "google_client_config" "default" {}

provider "kubernetes" {
  host  = "https://${google_container_cluster.primary.endpoint}"
  token = data.google_client_config.default.access_token
  cluster_ca_certificate = base64decode(
    google_container_cluster.primary.master_auth[0].cluster_ca_certificate,
  )
}

# Kubernetes Deployment
resource "kubernetes_deployment" "todoism" {
  metadata {
    name = "todoism-deployment"
    labels = {
      app = "todoism"
    }
  }

  spec {
    replicas = var.k8s_replicas

    selector {
      match_labels = {
        app = "todoism"
      }
    }

    template {
      metadata {
        labels = {
          app = "todoism"
        }
      }

      spec {
        container {
          image = "jianutcs/todoism:latest"
          name  = "todoism"

          port {
            container_port = 5000
          }

          env {
            name  = "DATABASE_URL"
            value = "postgresql://${var.db_username}:${var.db_password}@${google_sql_database_instance.postgres.private_ip_address}/${var.db_name}"
          }

          resources {
            limits = {
              cpu    = var.k8s_cpu_limit
              memory = var.k8s_memory_limit
            }
            requests = {
              cpu    = var.k8s_cpu_request
              memory = var.k8s_memory_request
            }
          }
        }
      }
    }
  }

  depends_on = [
    google_container_node_pool.primary_nodes,
    google_sql_database_instance.postgres
  ]
}

# Kubernetes Service
resource "kubernetes_service" "todoism" {
  metadata {
    name = "todoism-service"
  }

  spec {
    selector = {
      app = "todoism"
    }

    port {
      port        = 80
      target_port = 5000
    }

    type = "LoadBalancer"
  }

  depends_on = [kubernetes_deployment.todoism]
}

# Horizontal Pod Autoscaler
resource "kubernetes_horizontal_pod_autoscaler_v2" "todoism" {
  metadata {
    name = "todoism-hpa"
  }

  spec {
    scale_target_ref {
      api_version = "apps/v1"
      kind        = "Deployment"
      name        = kubernetes_deployment.todoism.metadata[0].name
    }

    min_replicas = var.hpa_min_replicas
    max_replicas = var.hpa_max_replicas

    metric {
      type = "Resource"
      resource {
        name = "cpu"
        target {
          type                = "Utilization"
          average_utilization = 70
        }
      }
    }

    metric {
      type = "Resource"
      resource {
        name = "memory"
        target {
          type                = "Utilization"
          average_utilization = 80
        }
      }
    }
  }

  depends_on = [kubernetes_deployment.todoism]
}
