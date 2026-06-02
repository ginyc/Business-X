variable "gcp_project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "gcp_region" {
  description = "GCP region"
  type        = string
  default     = "us-central1"
}

variable "db_name" {
  description = "Database name"
  type        = string
  default     = "todoism"
}

variable "db_username" {
  description = "Database username"
  type        = string
  default     = "todoism_user"
  sensitive   = true
}

variable "db_password" {
  description = "Database password"
  type        = string
  sensitive   = true
}

variable "db_tier" {
  description = "Cloud SQL instance tier"
  type        = string
  default     = "db-f1-micro"
}

variable "gke_machine_type" {
  description = "GKE node machine type"
  type        = string
  default     = "e2-small"
}

variable "gke_node_count" {
  description = "Initial number of GKE nodes"
  type        = number
  default     = 2
}

variable "gke_min_nodes" {
  description = "Minimum number of GKE nodes"
  type        = number
  default     = 1
}

variable "gke_max_nodes" {
  description = "Maximum number of GKE nodes"
  type        = number
  default     = 5
}

variable "use_preemptible" {
  description = "Use preemptible VMs for cost savings"
  type        = bool
  default     = false
}

variable "k8s_replicas" {
  description = "Number of Kubernetes pod replicas"
  type        = number
  default     = 2
}

variable "k8s_cpu_request" {
  description = "Kubernetes CPU request"
  type        = string
  default     = "100m"
}

variable "k8s_memory_request" {
  description = "Kubernetes memory request"
  type        = string
  default     = "256Mi"
}

variable "k8s_cpu_limit" {
  description = "Kubernetes CPU limit"
  type        = string
  default     = "500m"
}

variable "k8s_memory_limit" {
  description = "Kubernetes memory limit"
  type        = string
  default     = "512Mi"
}

variable "hpa_min_replicas" {
  description = "HPA minimum replicas"
  type        = number
  default     = 1
}

variable "hpa_max_replicas" {
  description = "HPA maximum replicas"
  type        = number
  default     = 10
}
