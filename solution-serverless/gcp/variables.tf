variable "gcp_project_id" {
  description = "GCP Project ID"
  type        = string
}

variable "gcp_region" {
  description = "GCP region"
  type        = string
  default     = "us-central1"
}

variable "firestore_location" {
  description = "Firestore location"
  type        = string
  default     = "nam5"
}

variable "cloud_run_cpu" {
  description = "Cloud Run CPU allocation"
  type        = string
  default     = "1"
}

variable "cloud_run_memory" {
  description = "Cloud Run memory allocation"
  type        = string
  default     = "512Mi"
}

variable "min_instances" {
  description = "Minimum number of Cloud Run instances"
  type        = number
  default     = 0
}

variable "max_instances" {
  description = "Maximum number of Cloud Run instances"
  type        = number
  default     = 100
}

variable "enable_cdn" {
  description = "Enable Cloud CDN for static assets"
  type        = bool
  default     = false
}

variable "enable_warmup_scheduler" {
  description = "Enable Cloud Scheduler to keep instances warm"
  type        = bool
  default     = false
}

variable "enable_monitoring" {
  description = "Enable monitoring alerts"
  type        = bool
  default     = false
}

variable "enable_budget_alert" {
  description = "Enable budget alerts"
  type        = bool
  default     = false
}

variable "billing_account_id" {
  description = "GCP Billing Account ID (required for budget alerts)"
  type        = string
  default     = ""
}

variable "monthly_budget_amount" {
  description = "Monthly budget amount in USD"
  type        = string
  default     = "50"
}
