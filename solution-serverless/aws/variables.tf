variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "lambda_image_uri" {
  description = "Lambda container image URI (leave empty to use ECR repo)"
  type        = string
  default     = ""
}

variable "lambda_memory" {
  description = "Lambda function memory in MB"
  type        = number
  default     = 512
}

variable "enable_provisioned_concurrency" {
  description = "Enable Lambda provisioned concurrency to reduce cold starts"
  type        = bool
  default     = false
}

variable "provisioned_concurrency_count" {
  description = "Number of provisioned concurrent executions"
  type        = number
  default     = 1
}

variable "enable_cloudfront" {
  description = "Enable CloudFront CDN for static assets"
  type        = bool
  default     = false
}
