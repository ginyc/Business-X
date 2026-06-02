variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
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

variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.micro"
}

variable "fargate_cpu" {
  description = "Fargate CPU units"
  type        = string
  default     = "256"
}

variable "fargate_memory" {
  description = "Fargate memory in MB"
  type        = string
  default     = "512"
}

variable "app_count" {
  description = "Number of app instances"
  type        = number
  default     = 2
}

variable "min_capacity" {
  description = "Minimum number of tasks for auto scaling"
  type        = number
  default     = 1
}

variable "max_capacity" {
  description = "Maximum number of tasks for auto scaling"
  type        = number
  default     = 10
}
