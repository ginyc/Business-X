
AWS_PRICING = {
    # ── Compute ──
    "ec2_t3_micro_hourly":          0.0104,     # $/hr
    "fargate_vcpu_hourly":          0.04048,    # $/vCPU-hr
    "fargate_mem_gb_hourly":        0.004445,   # $/GB-hr
    "lambda_per_gb_s":              0.0000166667,
    "lambda_per_request":           0.0000002,

    # ── Database ──
    "rds_db_t3_micro_hourly":       0.018,      # $/hr (single-AZ, PostgreSQL)
    "rds_storage_gb_month":         0.08,       # $/GB-month (gp3, confirmed in Terraform)
    "rds_storage_gb":               20,         # 默认 20GB
    "dynamodb_write_per_million":   1.25,       # $/million WCU
    "dynamodb_read_per_million":    0.25,       # $/million RCU
    "dynamodb_storage_gb_month":    0.25,       # $/GB-month (大概不到 1GB)

    # ── Network ──
    "alb_hourly":                   0.0225,     # $/hr (fixed)
    "alb_lcu_hourly":               0.008,      # $/LCU-hr (低流量约 0.5-1 LCU)
    "apigateway_per_million":       1.00,       # $/million requests (HTTP API)
}

#  AWS VM (EC2 + RDS + ALB) 
aws_vm_compute  = AWS_PRICING["ec2_t3_micro_hourly"] * 730         # $7.59
aws_vm_database = (AWS_PRICING["rds_db_t3_micro_hourly"] * 730 +   # $13.14
                   AWS_PRICING["rds_storage_gb_month"] * AWS_PRICING["rds_storage_gb"])  # $1.60 (gp3)
aws_vm_network  = (AWS_PRICING["alb_hourly"] * 730 +               # $16.43
                   AWS_PRICING["alb_lcu_hourly"] * 0.5 * 730)      # ~$2.92 (估 0.5 LCU)
aws_vm_total    = aws_vm_compute + aws_vm_database + aws_vm_network

# AWS Container 
fargate_vcpu_cost = AWS_PRICING["fargate_vcpu_hourly"] * 0.25      # 0.25 vCPU
fargate_mem_cost  = AWS_PRICING["fargate_mem_gb_hourly"] * 0.5     # 512MB = 0.5GB
aws_ct_compute  = (fargate_vcpu_cost + fargate_mem_cost) * 730     # $9.01
aws_ct_database = aws_vm_database                                   # 同规格 RDS
aws_ct_network  = aws_vm_network                                    # 同规格 ALB
aws_ct_total    = aws_ct_compute + aws_ct_database + aws_ct_network

# AWS Serverless (Lambda + DynamoDB + API Gateway)
# 变动成本: 按每月 100 万次请求估算
aws_sl_reqs = 1_000_000
aws_sl_lambda_duration_s = 0.7
aws_sl_lambda_mem_gb = 512 / 1024
aws_sl_compute = (aws_sl_reqs * aws_sl_lambda_mem_gb * aws_sl_lambda_duration_s *
                  AWS_PRICING["lambda_per_gb_s"] +
                  aws_sl_reqs * AWS_PRICING["lambda_per_request"])
aws_sl_network = aws_sl_reqs * AWS_PRICING["apigateway_per_million"] / 1_000_000
aws_sl_writes = aws_sl_reqs * 0.62
aws_sl_reads  = aws_sl_reqs * 0.38
aws_sl_database = (aws_sl_writes * AWS_PRICING["dynamodb_write_per_million"] / 1_000_000 +
                   aws_sl_reads * AWS_PRICING["dynamodb_read_per_million"] / 1_000_000 +
                   AWS_PRICING["dynamodb_storage_gb_month"] * 1)
aws_sl_total = aws_sl_compute + aws_sl_database + aws_sl_network


GCP_PRICING = {
    # ── Compute ──
    "gce_e2_micro_hourly":          0.0084,     # $/hr
    "gke_e2_small_hourly":          0.0168,     # $/hr per node
    "gke_management_hourly":        0.10,       # $/hr (regional cluster)
    "cloudrun_vcpu_per_s":          0.00002400, # $/vCPU-second
    "cloudrun_mem_gib_per_s":       0.00000250, # $/GiB-second
    "cloudrun_per_million":         0.40,       # $/million requests

    # ── Database ──
    "cloudsql_f1_micro_hourly":     0.0150,     # $/hr (shared core, includes some storage)
    "cloudsql_g1_small_hourly":     0.0350,     # $/hr
    "cloudsql_storage_gb_month":    0.170,      # $/GB-month (SSD)
    "cloudsql_storage_gb":          10,
    "firestore_write_per_100k":     0.18,       # $/100K writes
    "firestore_read_per_100k":      0.06,       # $/100K reads
    "firestore_delete_per_100k":    0.02,       # $/100K deletes
    "firestore_storage_gb_month":   0.18,       # $/GB-month

    # ── Network ──
    "lb_forwarding_rule_hourly":    0.025,      # $/hr (GKE Ingress backend LB)
    "egress_internet_per_gb":       0.12,       # $/GB (outbound to internet, first 1TB)
    "static_ip_hourly":             0.004,      # $/hr (未使用时)
}

# ── GCP VM (GCE + Cloud SQL db-f1-micro, direct IP) ────────────────────────
gcp_vm_compute  = GCP_PRICING["gce_e2_micro_hourly"] * 730            # $6.13
gcp_vm_database = (GCP_PRICING["cloudsql_f1_micro_hourly"] * 730 +    # $10.95
                   GCP_PRICING["cloudsql_storage_gb_month"] * GCP_PRICING["cloudsql_storage_gb"])  # $1.70
gcp_vm_network  = 0  # 直接用外部 IP, 无 LB
gcp_vm_total    = gcp_vm_compute + gcp_vm_database + gcp_vm_network

# ── GCP Container (GKE + Cloud SQL db-g1-small) ────────────────────────────
# GKE: regional cluster management + e2-small nodes
# 节点数: 假设 autoscaler 保持 3 节点 (匹配 3 pod)
gke_num_nodes = 3
gcp_ct_compute  = (GCP_PRICING["gke_management_hourly"] * 730 +       # $73.00 (集群管理)
                   GCP_PRICING["gke_e2_small_hourly"] * gke_num_nodes * 730)  # $36.79
gcp_ct_database = (GCP_PRICING["cloudsql_g1_small_hourly"] * 730 +    # $25.55
                   GCP_PRICING["cloudsql_storage_gb_month"] * GCP_PRICING["cloudsql_storage_gb"])  # $1.70
gcp_ct_network  = GCP_PRICING["lb_forwarding_rule_hourly"] * 730    # $18.25 (GKE Ingress LB)
gcp_ct_total    = gcp_ct_compute + gcp_ct_database + gcp_ct_network

# ── GCP Serverless (Cloud Run + Firestore) ──────────────────────────────────
# 变动成本: 按每月 100 万次请求估算
gcp_sl_reqs = 1_000_000
gcp_sl_duration_s = 0.7
gcp_sl_vcpu = 1
gcp_sl_mem_gib = 0.5  # 512MB
gcp_sl_compute = (gcp_sl_reqs * gcp_sl_vcpu * gcp_sl_duration_s * GCP_PRICING["cloudrun_vcpu_per_s"] +
                  gcp_sl_reqs * gcp_sl_mem_gib * gcp_sl_duration_s * GCP_PRICING["cloudrun_mem_gib_per_s"] +
                  gcp_sl_reqs * GCP_PRICING["cloudrun_per_million"] / 1_000_000)
gcp_sl_writes = gcp_sl_reqs * 0.50   # writes (create + edit + toggle)
gcp_sl_reads  = gcp_sl_reqs * 0.38   # reads (view, list)
gcp_sl_deletes = gcp_sl_reqs * 0.12  # deletes (delete item + clear completed)
gcp_sl_database = (gcp_sl_writes / 100_000 * GCP_PRICING["firestore_write_per_100k"] +
                   gcp_sl_reads / 100_000 * GCP_PRICING["firestore_read_per_100k"] +
                   gcp_sl_deletes / 100_000 * GCP_PRICING["firestore_delete_per_100k"] +
                   GCP_PRICING["firestore_storage_gb_month"] * 1)
gcp_sl_network = 0  # Cloud Run 内置 HTTPS
gcp_sl_total = gcp_sl_compute + gcp_sl_database + gcp_sl_network


print(INFRASTRUCTURE)
print("=" * 80)
print("  Monthly Cost Breakdown (USD)")
print("=" * 80)

fmt = "  {:<28s}  {:>10s}  {:>10s}  {:>10s}  {:>10s}"
print(fmt.format("Environment", "Compute", "Database", "Network", "TOTAL"))
print("  " + "-" * 76)

results = [
    ("AWS VM (EC2)",             aws_vm_compute,  aws_vm_database,  aws_vm_network,  aws_vm_total),
    ("AWS Container (EKS)",      aws_ct_compute,  aws_ct_database,  aws_ct_network,  aws_ct_total),
    ("AWS Serverless (Lambda)*", aws_sl_compute,  aws_sl_database,  aws_sl_network,  aws_sl_total),
    ("GCP VM (GCE)",             gcp_vm_compute,  gcp_vm_database,  gcp_vm_network,  gcp_vm_total),
    ("GCP Container (GKE)",      gcp_ct_compute,  gcp_ct_database,  gcp_ct_network,  gcp_ct_total),
    ("GCP Serverless (CR)*",     gcp_sl_compute,  gcp_sl_database,  gcp_sl_network,  gcp_sl_total),
]

for name, comp, db, net, total in results:
    print(fmt.format(name, f"${comp:.2f}", f"${db:.2f}", f"${net:.2f}", f"${total:.2f}"))

print()
print("  * Serverless costs estimated at 1M requests/month (0.7s avg duration)")
print("    Actual cost scales linearly with traffic — $0 when idle")
print()

# ── 每 1K 请求成本 (for generate_thesis_data.py) ──
print("=" * 80)
print("  Cost per 1K Requests (at 1M requests/month)")
print("=" * 80)

for name, comp, db, net, total in results:
    if "Serverless" in name:
        cost_per_1k = total / 1_000_000 * 1000
        print(f"  {name:<28s}  ${cost_per_1k:.6f} / 1K requests")
    else:
        # 固定成本: 需要 RPS 来算, 假设中等负载 ~50 RPS
        assumed_rps = 50
        reqs_per_month = assumed_rps * 3600 * 24 * 30
        cost_per_1k = total / reqs_per_month * 1000
        print(f"  {name:<28s}  ${cost_per_1k:.6f} / 1K requests (at {assumed_rps} RPS)")

print()
print("=" * 80)
print("  MONTHLY_COSTS dict for generate_thesis_data.py")
print("=" * 80)
print()

py_results = [
    ("aws-vm",         aws_vm_compute,  aws_vm_database,  aws_vm_network),
    ("aws-container",  aws_ct_compute,  aws_ct_database,  aws_ct_network),
    ("aws-serverless", 0, 0, 0),  # 动态计算
    ("gcp-vm",         gcp_vm_compute,  gcp_vm_database,  gcp_vm_network),
    ("gcp-container",  gcp_ct_compute,  gcp_ct_database,  gcp_ct_network),
    ("gcp-serverless", 0, 0, 0),  # 动态计算
]

print("MONTHLY_COSTS = {")
for key, comp, db, net in py_results:
    print(f'    "{key}": {{')
    print(f'        "compute":  {comp:.2f},')
    print(f'        "database": {db:.2f},')
    print(f'        "network":  {net:.2f},')
    print(f'        "other":    0,')
    print(f'    }},')
print("}")
