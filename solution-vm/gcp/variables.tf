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
  # Options:
  # - db-f1-micro: Shared CPU, 0.6 GB RAM (~$7.67/month)
  # - db-g1-small: Shared CPU, 1.7 GB RAM (~$25.60/month)
  # - db-n1-standard-1: 1 vCPU, 3.75 GB RAM (~$57/month)
}

variable "machine_type" {
  description = "Compute Engine machine type"
  type        = string
  default     = "e2-micro"
  # Options:
  # - e2-micro: 2 vCPU, 1 GB RAM (~$6/month, free tier eligible)
  # - e2-small: 2 vCPU, 2 GB RAM (~$12/month)
  # - e2-medium: 2 vCPU, 4 GB RAM (~$24/month)
  # - n1-standard-1: 1 vCPU, 3.75 GB RAM (~$25/month)
}

variable "use_preemptible" {
  description = "Use preemptible VMs for cost savings (70-80% cheaper, but can be interrupted)"
  type        = bool
  default     = false
}

variable "use_committed_use" {
  description = "Use committed use discount (1 or 3 year commitment for 37-55% savings)"
  type        = bool
  default     = false
}

variable "instance_count" {
  description = "Initial number of VM instances"
  type        = number
  default     = 1
}

variable "min_instances" {
  description = "Minimum number of instances for auto scaling"
  type        = number
  default     = 1
}

variable "max_instances" {
  description = "Maximum number of instances for auto scaling"
  type        = number
  default     = 5
}
