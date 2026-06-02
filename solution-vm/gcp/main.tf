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
    solution        = "solution-vm"
    deployment_type = "compute-engine-cloudsql"
    app             = "todoism"
    managed_by      = "terraform"
    cloud           = "gcp"
  }
}

# Enable required APIs
resource "google_project_service" "compute" {
  service            = "compute.googleapis.com"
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
  name                    = "todoism-network-vm"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.compute]
}

resource "google_compute_subnetwork" "main" {
  name          = "todoism-subnet-vm"
  ip_cidr_range = "10.0.0.0/24"
  region        = var.gcp_region
  network       = google_compute_network.main.id
}

# Firewall Rules
resource "google_compute_firewall" "allow_http" {
  name    = "todoism-allow-http-vm"
  network = google_compute_network.main.name

  allow {
    protocol = "tcp"
    ports    = ["5000"]
  }

  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["todoism-vm"]
}

resource "google_compute_firewall" "allow_ssh" {
  name    = "todoism-allow-ssh-vm"
  network = google_compute_network.main.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["todoism-vm"]
}

resource "google_compute_firewall" "allow_health_check" {
  name    = "todoism-allow-health-check-vm"
  network = google_compute_network.main.name

  allow {
    protocol = "tcp"
    ports    = ["5000"]
  }

  source_ranges = ["35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["todoism-vm"]
}

# Private VPC Connection for Cloud SQL
resource "google_compute_global_address" "private_ip_address" {
  name          = "todoism-private-ip-vm"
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
  name             = "todoism-db-instance-vm"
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

# Service Account for VMs
resource "google_service_account" "vm_sa" {
  account_id   = "todoism-vm-sa"
  # Note: google_service_account does not support labels natively
  display_name = "Todoism VM Service Account"
}

resource "google_project_iam_member" "vm_logging" {
  project = var.gcp_project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.vm_sa.email}"
}

resource "google_project_iam_member" "vm_monitoring" {
  project = var.gcp_project_id
  role    = "roles/monitoring.metricWriter"
  member  = "serviceAccount:${google_service_account.vm_sa.email}"
}

locals {
  startup_script = <<-EOF
    #!/bin/bash
    set -e
    apt-get update && apt-get upgrade -y
    apt-get install -y apt-transport-https ca-certificates curl software-properties-common
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | apt-key add -
    add-apt-repository "deb [arch=amd64] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable"
    apt-get update && apt-get install -y docker-ce docker-ce-cli containerd.io
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
    mkdir -p /opt/todoism && cd /opt/todoism
    cat > docker-compose.yml <<'COMPOSE'
    version: '3.8'
    services:
      app:
        image: jianutcs/todoism:latest
        ports:
          - "5000:5000"
        environment:
          - DATABASE_URL=postgresql://${var.db_username}:${var.db_password}@${google_sql_database_instance.postgres.private_ip_address}/${var.db_name}
        restart: unless-stopped
    COMPOSE
    docker-compose up -d
    curl -sSO https://dl.google.com/cloudagents/add-google-cloud-ops-agent-repo.sh
    bash add-google-cloud-ops-agent-repo.sh --also-install
    echo "Setup complete!"
  EOF
}

# Instance Template
resource "google_compute_instance_template" "app" {
  name_prefix  = "todoism-vm-template-"
  machine_type = var.machine_type
  region       = var.gcp_region

  tags   = ["todoism-vm"]
  labels = merge(local.common_labels, {
    component = "compute"
  })

  disk {
    source_image = "ubuntu-os-cloud/ubuntu-2204-lts"
    auto_delete  = true
    boot         = true
    disk_size_gb = 10
    disk_type    = "pd-standard"
  }

  network_interface {
    network    = google_compute_network.main.name
    subnetwork = google_compute_subnetwork.main.name

    access_config {}
  }

  metadata = {
    startup-script = local.startup_script
  }

  service_account {
    email  = google_service_account.vm_sa.email
    scopes = ["cloud-platform"]
  }

  scheduling {
    automatic_restart   = !var.use_preemptible
    on_host_maintenance = var.use_preemptible ? "TERMINATE" : "MIGRATE"
    preemptible         = var.use_preemptible
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [google_sql_database_instance.postgres]
}

# Health Check
resource "google_compute_health_check" "app" {
  name                = "todoism-health-check-vm"
  check_interval_sec  = 10
  timeout_sec         = 5
  healthy_threshold   = 2
  unhealthy_threshold = 3

  http_health_check {
    port         = 5000
    request_path = "/"
  }
}

# Instance Group Manager
resource "google_compute_region_instance_group_manager" "app" {
  name   = "todoism-instance-group-vm"
  region = var.gcp_region

  base_instance_name = "todoism-vm"

  version {
    instance_template = google_compute_instance_template.app.id
  }

  target_size = var.instance_count

  named_port {
    name = "http"
    port = 5000
  }

  auto_healing_policies {
    health_check      = google_compute_health_check.app.id
    initial_delay_sec = 300
  }
}

# Auto Scaler
resource "google_compute_region_autoscaler" "app" {
  name   = "todoism-autoscaler-vm"
  region = var.gcp_region
  target = google_compute_region_instance_group_manager.app.id

  autoscaling_policy {
    max_replicas    = var.max_instances
    min_replicas    = var.min_instances
    cooldown_period = 60

    cpu_utilization {
      target = 0.7
    }
  }
}

# Load Balancer Backend Service
resource "google_compute_backend_service" "app" {
  name                  = "todoism-backend-service-vm"
  protocol              = "HTTP"
  port_name             = "http"
  timeout_sec           = 30
  health_checks         = [google_compute_health_check.app.id]
  load_balancing_scheme = "EXTERNAL"

  backend {
    group           = google_compute_region_instance_group_manager.app.instance_group
    balancing_mode  = "UTILIZATION"
    capacity_scaler = 1.0
  }

  depends_on = [google_compute_health_check.app]
}

# URL Map
resource "google_compute_url_map" "app" {
  name            = "todoism-url-map-vm"
  default_service = google_compute_backend_service.app.id
}

# HTTP Proxy
resource "google_compute_target_http_proxy" "app" {
  name    = "todoism-http-proxy-vm"
  url_map = google_compute_url_map.app.id
}

# Global Forwarding Rule
resource "google_compute_global_forwarding_rule" "app" {
  name                  = "todoism-forwarding-rule-vm"
  target                = google_compute_target_http_proxy.app.id
  port_range            = "80"
  load_balancing_scheme = "EXTERNAL"

  labels = merge(local.common_labels, {
    component = "loadbalancer"
  })
}
