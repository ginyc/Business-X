output "cloud_run_url" {
  description = "Cloud Run service URL"
  value       = google_cloud_run_v2_service.app.uri
}

output "firestore_database" {
  description = "Firestore database name"
  value       = google_firestore_database.database.name
}

output "static_bucket_name" {
  description = "Static assets bucket name"
  value       = google_storage_bucket.static_assets.name
}

output "static_bucket_url" {
  description = "Static assets bucket URL"
  value       = "https://storage.googleapis.com/${google_storage_bucket.static_assets.name}"
}

output "cdn_ip_address" {
  description = "CDN IP address (if enabled)"
  value       = var.enable_cdn ? google_compute_global_forwarding_rule.cdn[0].ip_address : "CDN not enabled"
}

output "application_url" {
  description = "Application URL"
  value       = google_cloud_run_v2_service.app.uri
}

output "service_account_email" {
  description = "Cloud Run service account email"
  value       = google_service_account.cloudrun_sa.email
}
