output "alb_dns_name" {
  description = "DNS name of the load balancer"
  value       = aws_lb.main.dns_name
}

output "application_url" {
  description = "Application URL"
  value       = "http://${aws_lb.main.dns_name}"
}

output "rds_endpoint" {
  description = "RDS instance endpoint"
  value       = aws_db_instance.postgres.endpoint
}

output "autoscaling_group_name" {
  description = "Auto Scaling Group name"
  value       = aws_autoscaling_group.app.name
}

output "instance_type" {
  description = "EC2 instance type"
  value       = var.instance_type
}

output "current_instance_count" {
  description = "Current number of instances"
  value       = var.asg_desired_capacity
}

output "ssh_command" {
  description = "SSH command to connect to instances (requires key pair)"
  value       = "aws ec2-instance-connect ssh --instance-id <INSTANCE_ID>"
}

output "cost_estimate" {
  description = "Estimated monthly cost breakdown"
  value = {
    ec2_ondemand    = "t3.micro: ~$7.50/month per instance"
    ec2_reserved_1y = "t3.micro: ~$4.80/month per instance (36% savings)"
    ec2_spot        = "t3.micro: ~$2.25/month per instance (70% savings)"
    rds_ondemand    = "db.t3.micro: ~$13/month"
    rds_reserved_1y = "db.t3.micro: ~$8.40/month (35% savings)"
    alb             = "~$16/month + data transfer"
    total_min       = "~$25-30/month (1 instance on-demand)"
    total_reserved  = "~$15-20/month (1 instance reserved)"
  }
}
