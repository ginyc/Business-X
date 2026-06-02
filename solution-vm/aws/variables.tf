variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "eu-north-1"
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

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.micro"
  # Options:
  # - t3.micro: 2 vCPU, 1 GB RAM (~$7.50/month)
  # - t3.small: 2 vCPU, 2 GB RAM (~$15/month)
  # - t3.medium: 2 vCPU, 4 GB RAM (~$30/month)
}

variable "use_reserved_instance" {
  description = "Use reserved instance pricing (1-year commitment for cost savings)"
  type        = bool
  default     = false
}

variable "use_spot_instance" {
  description = "Use spot instances for cost savings (can be interrupted)"
  type        = bool
  default     = false
}

variable "asg_min_size" {
  description = "Minimum number of EC2 instances"
  type        = number
  default     = 1
}

variable "asg_max_size" {
  description = "Maximum number of EC2 instances"
  type        = number
  default     = 5
}

variable "asg_desired_capacity" {
  description = "Desired number of EC2 instances"
  type        = number
  default     = 1
}
