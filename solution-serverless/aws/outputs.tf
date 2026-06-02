output "lambda_function_url" {
  description = "Lambda Function URL"
  value       = aws_lambda_function_url.app_url.function_url
}

output "api_gateway_url" {
  description = "API Gateway URL"
  value       = aws_apigatewayv2_api.lambda.api_endpoint
}

output "dynamodb_todos_table" {
  description = "DynamoDB todos table name"
  value       = aws_dynamodb_table.todos.name
}

output "dynamodb_users_table" {
  description = "DynamoDB users table name"
  value       = aws_dynamodb_table.users.name
}

output "ecr_repository_url" {
  description = "ECR repository URL"
  value       = aws_ecr_repository.lambda_repo.repository_url
}

output "s3_bucket_name" {
  description = "S3 bucket name for static assets"
  value       = aws_s3_bucket.static_assets.bucket
}

output "s3_website_endpoint" {
  description = "S3 website endpoint"
  value       = aws_s3_bucket_website_configuration.static_assets.website_endpoint
}

output "cloudfront_domain" {
  description = "CloudFront domain name (if enabled)"
  value       = var.enable_cloudfront ? aws_cloudfront_distribution.s3_distribution[0].domain_name : "CloudFront not enabled"
}

output "application_url" {
  description = "Primary application URL (Lambda Function URL)"
  value       = aws_lambda_function_url.app_url.function_url
}
