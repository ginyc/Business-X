output "load_balancer_ip" {
  description = "Load balancer external IP address"
  value       = google_compute_global_forwarding_rule.app.ip_address
}

output "application_url" {
  description = "Application URL"
  value       = "http://${google_compute_global_forwarding_rule.app.ip_address}"
}

output "cloud_sql_instance" {
  description = "Cloud SQL instance name"
  value       = google_sql_database_instance.postgres.name
}

output "cloud_sql_private_ip" {
  description = "Cloud SQL private IP"
  value       = google_sql_database_instance.postgres.private_ip_address
}

output "instance_group_manager" {
  description = "Instance group manager name"
  value       = google_compute_region_instance_group_manager.app.name
}

output "machine_type" {
  description = "VM machine type"
  value       = var.machine_type
}

output "current_instance_count" {
  description = "Current number of instances"
  value       = var.instance_count
}

output "ssh_command" {
  description = "SSH command to connect to instances"
  value       = "gcloud compute ssh <INSTANCE_NAME> --zone=${var.gcp_region}-a"
}

output "list_instances_command" {
  description = "Command to list all instances"
  value       = "gcloud compute instances list --filter='name~todoism-vm'"
}

output "cost_estimate" {
  description = "Estimated monthly cost breakdown"
  value = {
    vm_ondemand        = "e2-micro: ~$6/month per instance (free tier eligible)"
    vm_preemptible     = "e2-micro: ~$1.80/month per instance (70% savings)"
    vm_committed_1y    = "e2-micro: ~$3.90/month per instance (35% savings)"
    vm_committed_3y    = "e2-micro: ~$2.70/month per instance (55% savings)"
    cloudsql_ondemand  = "db-f1-micro: ~$7.67/month"
    cloudsql_committed = "Committed use not available for db-f1-micro"
    load_balancer      = "~$18/month + data transfer"
    total_ondemand     = "~$20-25/month (1 instance)"
    total_preemptible  = "~$8-12/month (1 instance, 70% savings)"
    total_committed_1y = "~$15-18/month (1 instance, 35% savings)"
  }
}

output "free_tier_info" {
  description = "Google Cloud Free Tier eligibility"
  value = {
    vm_free_tier      = "1 e2-micro instance in us-west1, us-central1, or us-east1 regions"
    note              = "If using free tier, VM cost = $0/month for 1 instance"
    total_with_free   = "~$7.67/month (just Cloud SQL) if VM is in free tier"
  }
}
