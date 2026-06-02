import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.rcParams['font.size'] = 11
matplotlib.rcParams['figure.dpi'] = 150

RESULTS_DIR = "results"

LEVELS = {
    "L1-low-10u":    {"label": "Low (10)",    "users": 10},
    "L2-med-50u":    {"label": "Medium (50)",  "users": 50},
    "L3-high-100u":  {"label": "High (100)",   "users": 100},
}

ENVIRONMENTS = {
    "aws-vm":         {"label": "AWS VM (EC2)",           "cloud": "AWS", "type": "VM"},
    "aws-container":  {"label": "AWS Container (EKS)",    "cloud": "AWS", "type": "Container"},
    "aws-serverless": {"label": "AWS Serverless (Lambda)", "cloud": "AWS", "type": "Serverless"},
    "gcp-vm":         {"label": "GCP VM (GCE)",           "cloud": "GCP", "type": "VM"},
    "gcp-container":  {"label": "GCP Container (GKE)",    "cloud": "GCP", "type": "Container"},
    "gcp-serverless": {"label": "GCP Serverless (Cloud Run)", "cloud": "GCP", "type": "Serverless"},
}

# ── 月度固定成本 (基于实际资源规格 + 官方定价, 单位: USD/月) ─────────────────
# AWS (eu-north-1): EC2 t3.micro, Fargate 0.25vCPU/512MB, RDS db.t3.micro, ALB
# GCP (us-central1): GCE e2-micro, GKE e2-small×3, Cloud SQL f1-micro/g1-small
# Serverless 填 0, 由 SERVERLESS_PRICING 动态计算
MONTHLY_COSTS = {
    "aws-vm": {
        "compute":  7.59,   # EC2 t3.micro ($0.0104/hr × 730hr)
        "database": 14.74,  # RDS db.t3.micro ($0.018/hr × 730=$13.14) + 20GB gp3 ($0.08×20=$1.60)
        "network":  19.34,  # ALB fixed ($16.43) + ~0.5 LCU ($2.92)
        "other":    0,
    },
    "aws-container": {
        "compute":  9.01,   # Fargate 0.25vCPU ($7.39) + 512MB ($1.62), no NAT (public subnet)
        "database": 14.74,  # RDS db.t3.micro ($13.14) + 20GB gp3 ($1.60)
        "network":  19.34,  # ALB fixed ($16.43) + ~0.5 LCU ($2.92)
        "other":    0,
    },
    "aws-serverless": {
        "compute":  0,      # Lambda: 动态计算
        "database": 0,      # DynamoDB: 动态计算
        "network":  0,      # API Gateway: 动态计算
        "other":    0,
    },
    "gcp-vm": {
        "compute":  6.13,   # GCE e2-micro ($0.0084/hr × 730)
        "database": 12.65,  # Cloud SQL db-f1-micro ($10.95) + 10GB SSD ($1.70)
        "network":  0,      # Direct external IP, no LB
        "other":    0,
    },
    "gcp-container": {
        "compute":  109.79, # GKE management ($73.00) + 3× e2-small ($36.79)
        "database": 27.25,  # Cloud SQL db-g1-small ($25.55) + 10GB SSD ($1.70)
        "network":  18.25,  # GKE Ingress LB ($0.025/hr × 730)
        "other":    0,
    },
    "gcp-serverless": {
        "compute":  0,      # Cloud Run: 动态计算
        "database": 0,      # Firestore: 动态计算
        "network":  0,      # Built-in HTTPS
        "other":    0,
    },
}

# ── Serverless 单价 (用于动态成本计算) ────────────────────────────────────────
SERVERLESS_PRICING = {
    "aws-serverless": {
        "lambda_per_gb_s":       0.0000166667,  # $/GB-s
        "lambda_per_request":    0.0000002,     # $/request
        "lambda_memory_mb":      512,
        "lambda_avg_duration_ms": 700,          # 从测试结果更新
        "apigateway_per_request": 0.000001,     # $1/million
        "dynamodb_write_per_unit": 0.00000125,  # $1.25/million WCU
        "dynamodb_read_per_unit":  0.00000025,  # $0.25/million RCU
    },
    "gcp-serverless": {
        "cloudrun_vcpu_per_s":   0.00002400,    # $/vCPU-s
        "cloudrun_mem_per_gib_s": 0.00000250,   # $/GiB-s
        "cloudrun_per_request":   0.0000004,    # $/request
        "cloudrun_vcpu":          1,
        "cloudrun_mem_gib":       0.5,          # 512MB
        "cloudrun_avg_duration_s": 0.7,         # 从测试结果更新
        "firestore_write_per_op": 0.00000018,   # $0.18/100K
        "firestore_read_per_op":  0.00000006,   # $0.06/100K
    },
}

COLORS = {
    "aws-vm":         "#FF9900",   # AWS orange
    "aws-container":  "#FF6600",   # AWS dark orange
    "aws-serverless": "#CC3300",   # AWS red
    "gcp-vm":         "#4285F4",   # GCP blue
    "gcp-container":  "#34A853",   # GCP green
    "gcp-serverless": "#0F9D58",   # GCP dark green
}

LINE_STYLES = {
    "aws-vm":         "-o",
    "aws-container":  "-s",
    "aws-serverless": "-^",
    "gcp-vm":         "--o",
    "gcp-container":  "--s",
    "gcp-serverless": "--^",
}

OUTPUT_DIR = "thesis_output"


def read_locust_stats(filepath):
    """读取 Locust _stats.csv, 返回 Aggregated 行的关键指标"""
    try:
        df = pd.read_csv(filepath)
        agg = df[df["Name"] == "Aggregated"].iloc[0]
        return {
            "total_requests":  int(agg["Request Count"]),
            "failures":        int(agg["Failure Count"]),
            "error_rate":      round(agg["Failure Count"] / agg["Request Count"] * 100, 2) if agg["Request Count"] > 0 else 0,
            "avg_ms":          round(agg["Average Response Time"], 1),
            "median_ms":       round(agg["50%"], 1),
            "p95_ms":          round(agg["95%"], 1),
            "p99_ms":          round(agg["99%"], 1),
            "min_ms":          round(agg["Min Response Time"], 1),
            "max_ms":          round(agg["Max Response Time"], 1),
            "rps":             round(agg["Requests/s"], 2),
        }
    except Exception as e:
        print(f"  ⚠ Error reading {filepath}: {e}")
        return None


def load_all_results():
    """加载所有测试结果, 返回 {level: {env: metrics_dict}}"""
    results = {}
    for level_dir, level_info in LEVELS.items():
        results[level_dir] = {}
        level_path = os.path.join(RESULTS_DIR, level_dir)
        if not os.path.exists(level_path):
            print(f"⚠ Directory not found: {level_path}")
            continue
        for env_key in ENVIRONMENTS:
            csv_path = os.path.join(level_path, f"{env_key}_stats.csv")
            if os.path.exists(csv_path):
                metrics = read_locust_stats(csv_path)
                if metrics:
                    results[level_dir][env_key] = metrics
                    print(f"  ✓ {level_dir}/{env_key}: {metrics['rps']} RPS, {metrics['error_rate']}% errors")
            else:
                print(f"  ⚠ File not found: {csv_path}")
    return results


def generate_performance_table(results):
    """Table 1: 性能汇总表 (18行 = 6 env × 3 levels)"""
    rows = []
    for level_dir, level_info in LEVELS.items():
        for env_key, env_info in ENVIRONMENTS.items():
            m = results.get(level_dir, {}).get(env_key)
            if m:
                rows.append({
                    "Environment":   env_info["label"],
                    "Cloud":         env_info["cloud"],
                    "Type":          env_info["type"],
                    "Level":         level_info["label"],
                    "Users":         level_info["users"],
                    "Total Reqs":    m["total_requests"],
                    "RPS":           m["rps"],
                    "Avg (ms)":      m["avg_ms"],
                    "Median (ms)":   m["median_ms"],
                    "P95 (ms)":      m["p95_ms"],
                    "P99 (ms)":      m["p99_ms"],
                    "Max (ms)":      m["max_ms"],
                    "Error Rate (%)": m["error_rate"],
                })
    return pd.DataFrame(rows)


def generate_config_table():
    """Table 2: 基础设施配置表"""
    configs = [
        {"Environment": "AWS VM (EC2)", "Compute": "EC2 t3.micro (2vCPU, 1GB)", "Database": "RDS db.t3.micro (PostgreSQL 15)",
         "Network": "ALB", "Replicas": "1 instance", "Region": "eu-north-1", "Auto-scaling": "ASG (min 1, max 5)"},
        {"Environment": "AWS Container (EKS)", "Compute": "Fargate 0.25vCPU / 512MB x 1 task", "Database": "RDS db.t3.micro (PostgreSQL 15)",
         "Network": "ALB", "Replicas": "1 task", "Region": "eu-north-1", "Auto-scaling": "ECS Auto Scaling"},
        {"Environment": "AWS Serverless (Lambda)", "Compute": "Lambda 512MB, 30s timeout", "Database": "DynamoDB (on-demand)",
         "Network": "API Gateway (HTTP)", "Replicas": "Auto", "Region": "eu-north-1", "Auto-scaling": "Concurrent limit: 1000"},
        {"Environment": "GCP VM (GCE)", "Compute": "GCE e2-micro (0.25vCPU, 1GB)", "Database": "Cloud SQL db-f1-micro (PostgreSQL 15)",
         "Network": "Direct external IP", "Replicas": "1 instance", "Region": "us-central1", "Auto-scaling": "None"},
        {"Environment": "GCP Container (GKE)", "Compute": "GKE e2-small (0.5vCPU, 2GB) x 3 nodes", "Database": "Cloud SQL db-g1-small (PostgreSQL 15)",
         "Network": "GKE Ingress", "Replicas": "3 pods (HPA max 3)", "Region": "us-central1", "Auto-scaling": "HPA (CPU 70%, Mem 80%)"},
        {"Environment": "GCP Serverless (Cloud Run)", "Compute": "Cloud Run 1vCPU / 512MB", "Database": "Firestore (native mode)",
         "Network": "Built-in HTTPS", "Replicas": "Auto (min 0)", "Region": "us-central1", "Auto-scaling": "Request-based"},
    ]
    return pd.DataFrame(configs)


def calculate_serverless_cost(env_key, total_requests, write_ratio=0.62):
    """计算 serverless 环境的变动成本"""
    if env_key == "aws-serverless":
        p = SERVERLESS_PRICING["aws-serverless"]
        gb_s = (p["lambda_memory_mb"] / 1024) * (p["lambda_avg_duration_ms"] / 1000) * total_requests
        lambda_cost = gb_s * p["lambda_per_gb_s"] + total_requests * p["lambda_per_request"]
        apigw_cost = total_requests * p["apigateway_per_request"]
        writes = total_requests * write_ratio
        reads = total_requests * (1 - write_ratio)
        db_cost = writes * p["dynamodb_write_per_unit"] + reads * p["dynamodb_read_per_unit"]
        return {"compute": lambda_cost, "network": apigw_cost, "database": db_cost, "other": 0, "total": lambda_cost + apigw_cost + db_cost}

    elif env_key == "gcp-serverless":
        p = SERVERLESS_PRICING["gcp-serverless"]
        vcpu_cost = p["cloudrun_vcpu"] * p["cloudrun_avg_duration_s"] * total_requests * p["cloudrun_vcpu_per_s"]
        mem_cost = p["cloudrun_mem_gib"] * p["cloudrun_avg_duration_s"] * total_requests * p["cloudrun_mem_per_gib_s"]
        req_cost = total_requests * p["cloudrun_per_request"]
        compute_cost = vcpu_cost + mem_cost + req_cost
        writes = total_requests * write_ratio
        reads = total_requests * (1 - write_ratio)
        db_cost = writes * p["firestore_write_per_op"] + reads * p["firestore_read_per_op"]
        return {"compute": compute_cost, "network": 0, "database": db_cost, "other": 0, "total": compute_cost + db_cost}

    return None


def generate_cost_table(results):
    """Table 3: 成本汇总表"""
    rows = []
    for env_key, env_info in ENVIRONMENTS.items():
        monthly = MONTHLY_COSTS[env_key]
        monthly_total = sum(monthly.values())

        # 取 L2 (medium) 的 RPS 作为代表性负载
        l2_data = results.get("L2-med-50u", {}).get(env_key)
        rps = l2_data["rps"] if l2_data else 0
        total_reqs_l2 = l2_data["total_requests"] if l2_data else 0

        if env_info["type"] == "Serverless" and total_reqs_l2 > 0:
            # 动态成本: 按实际请求量计算
            sc = calculate_serverless_cost(env_key, total_reqs_l2)
            test_cost = sc["total"] if sc else 0
            cost_per_1k = (test_cost / total_reqs_l2 * 1000) if total_reqs_l2 > 0 else 0
            # 推算月度: 假设持续运行同样 RPS
            monthly_projected = cost_per_1k / 1000 * rps * 3600 * 24 * 30 if rps > 0 else 0
            rows.append({
                "Environment": env_info["label"],
                "Type": env_info["type"],
                "Monthly Fixed Cost ($)": 0,
                "Test Cost ($)": round(test_cost, 4),
                "Cost/1K Requests ($)": round(cost_per_1k, 6),
                "Projected Monthly ($)": round(monthly_projected, 2),
                "RPS (L2)": rps,
            })
        else:
            # 固定成本: 按月费算 cost/1K req
            reqs_per_month = rps * 3600 * 24 * 30 if rps > 0 else 1
            cost_per_1k = (monthly_total / reqs_per_month * 1000) if reqs_per_month > 0 else 0
            rows.append({
                "Environment": env_info["label"],
                "Type": env_info["type"],
                "Monthly Fixed Cost ($)": round(monthly_total, 2),
                "Test Cost ($)": round(monthly_total / 730 * 0.33, 4),  # ~20min of hourly cost
                "Cost/1K Requests ($)": round(cost_per_1k, 6),
                "Projected Monthly ($)": round(monthly_total, 2),
                "RPS (L2)": rps,
            })
    return pd.DataFrame(rows)



def plot_rps_comparison(results):
    """Chart 1: RPS vs Concurrency Level"""
    fig, ax = plt.subplots(figsize=(10, 6))
    x_labels = [LEVELS[l]["label"] for l in LEVELS]
    x_pos = range(len(x_labels))

    for env_key, env_info in ENVIRONMENTS.items():
        y = []
        for level_dir in LEVELS:
            m = results.get(level_dir, {}).get(env_key)
            y.append(m["rps"] if m else None)
        ax.plot(x_pos, y, LINE_STYLES[env_key], color=COLORS[env_key],
                label=env_info["label"], markersize=8, linewidth=2)

    ax.set_xlabel("Concurrency Level")
    ax.set_ylabel("Requests per Second (RPS)")
    ax.set_title("Throughput Comparison Across Deployment Environments")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(x_labels)
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "chart1_rps_comparison.png"))
    plt.close()
    print("  ✓ chart1_rps_comparison.png")


def plot_p95_comparison(results):
    """Chart 2: P95 Latency vs Concurrency Level"""
    fig, ax = plt.subplots(figsize=(10, 6))
    x_labels = [LEVELS[l]["label"] for l in LEVELS]
    x_pos = range(len(x_labels))

    for env_key, env_info in ENVIRONMENTS.items():
        y = []
        for level_dir in LEVELS:
            m = results.get(level_dir, {}).get(env_key)
            y.append(m["p95_ms"] if m else None)
        ax.plot(x_pos, y, LINE_STYLES[env_key], color=COLORS[env_key],
                label=env_info["label"], markersize=8, linewidth=2)

    ax.set_xlabel("Concurrency Level")
    ax.set_ylabel("P95 Response Time (ms)")
    ax.set_title("P95 Latency Comparison Across Deployment Environments")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(x_labels)
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "chart2_p95_latency.png"))
    plt.close()
    print("  ✓ chart2_p95_latency.png")


def plot_error_rate(results):
    """Chart 3: Error Rate vs Concurrency Level"""
    fig, ax = plt.subplots(figsize=(12, 6))
    x_labels = [LEVELS[l]["label"] for l in LEVELS]
    n_envs = len(ENVIRONMENTS)
    bar_width = 0.12
    x_base = range(len(x_labels))

    for i, (env_key, env_info) in enumerate(ENVIRONMENTS.items()):
        y = []
        for level_dir in LEVELS:
            m = results.get(level_dir, {}).get(env_key)
            y.append(m["error_rate"] if m else 0)
        x_offset = [x + bar_width * (i - n_envs / 2 + 0.5) for x in x_base]
        ax.bar(x_offset, y, bar_width, color=COLORS[env_key], label=env_info["label"])

    ax.set_xlabel("Concurrency Level")
    ax.set_ylabel("Error Rate (%)")
    ax.set_title("Error Rate Comparison Across Deployment Environments")
    ax.set_xticks(x_base)
    ax.set_xticklabels(x_labels)
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "chart3_error_rate.png"))
    plt.close()
    print("  ✓ chart3_error_rate.png")


def plot_cost_per_1k(results):
    """Chart 4: Cost per 1K Requests (bar chart at L2)"""
    cost_df = generate_cost_table(results)
    if cost_df.empty:
        print("  ⚠ No cost data to plot")
        return

    fig, ax = plt.subplots(figsize=(12, 6))
    envs = cost_df["Environment"]
    costs = cost_df["Cost/1K Requests ($)"]
    colors = [COLORS[k] for k in ENVIRONMENTS]

    bars = ax.bar(range(len(envs)), costs, color=colors[:len(envs)])
    ax.set_xlabel("Deployment Environment")
    ax.set_ylabel("Cost per 1K Requests (USD)")
    ax.set_title("Cost Efficiency: Cost per 1,000 Requests (at Medium Load)")
    ax.set_xticks(range(len(envs)))
    ax.set_xticklabels(envs, rotation=30, ha='right', fontsize=9)

    for bar, cost in zip(bars, costs):
        if cost > 0:
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                    f'${cost:.4f}', ha='center', va='bottom', fontsize=8)

    ax.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "chart4_cost_per_1k.png"))
    plt.close()
    print("  ✓ chart4_cost_per_1k.png")


def plot_cost_breakdown(results):
    """Chart 5: Cost Breakdown (stacked bar at L2)"""
    fig, ax = plt.subplots(figsize=(12, 6))
    env_labels = [ENVIRONMENTS[k]["label"] for k in ENVIRONMENTS]
    compute_costs = []
    db_costs = []
    network_costs = []
    other_costs = []

    for env_key in ENVIRONMENTS:
        if ENVIRONMENTS[env_key]["type"] == "Serverless":
            l2_data = results.get("L2-med-50u", {}).get(env_key)
            total_reqs = l2_data["total_requests"] if l2_data else 10000
            sc = calculate_serverless_cost(env_key, total_reqs)
            if sc:
                # 归一化到月度以便与固定成本对比
                rps = l2_data["rps"] if l2_data else 1
                scale = rps * 3600 * 24 * 30 / total_reqs if total_reqs > 0 else 1
                compute_costs.append(sc["compute"] * scale)
                db_costs.append(sc["database"] * scale)
                network_costs.append(sc["network"] * scale)
                other_costs.append(sc["other"] * scale)
            else:
                compute_costs.append(0)
                db_costs.append(0)
                network_costs.append(0)
                other_costs.append(0)
        else:
            mc = MONTHLY_COSTS[env_key]
            compute_costs.append(mc["compute"])
            db_costs.append(mc["database"])
            network_costs.append(mc["network"])
            other_costs.append(mc["other"])

    x = range(len(env_labels))
    ax.bar(x, compute_costs, label="Compute", color="#4285F4")
    ax.bar(x, db_costs, bottom=compute_costs, label="Database", color="#34A853")
    bottoms2 = [c + d for c, d in zip(compute_costs, db_costs)]
    ax.bar(x, network_costs, bottom=bottoms2, label="Network", color="#FBBC04")
    bottoms3 = [b + n for b, n in zip(bottoms2, network_costs)]
    ax.bar(x, other_costs, bottom=bottoms3, label="Other", color="#EA4335")

    ax.set_xlabel("Deployment Environment")
    ax.set_ylabel("Estimated Monthly Cost (USD)")
    ax.set_title("Cost Breakdown by Component (Projected Monthly at Medium Load)")
    ax.set_xticks(x)
    ax.set_xticklabels(env_labels, rotation=30, ha='right', fontsize=9)
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "chart5_cost_breakdown.png"))
    plt.close()
    print("  ✓ chart5_cost_breakdown.png")


def plot_cost_vs_rps(results):
    """Chart 6: Cost-Performance Scatter (x=RPS, y=Monthly Cost)"""
    fig, ax = plt.subplots(figsize=(10, 6))

    for env_key, env_info in ENVIRONMENTS.items():
        l2_data = results.get("L2-med-50u", {}).get(env_key)
        if not l2_data:
            continue
        rps = l2_data["rps"]

        if env_info["type"] == "Serverless":
            sc = calculate_serverless_cost(env_key, l2_data["total_requests"])
            if sc and l2_data["total_requests"] > 0:
                scale = rps * 3600 * 24 * 30 / l2_data["total_requests"]
                monthly = sc["total"] * scale
            else:
                monthly = 0
        else:
            monthly = sum(MONTHLY_COSTS[env_key].values())

        ax.scatter(rps, monthly, color=COLORS[env_key], s=150, zorder=5)
        ax.annotate(env_info["label"], (rps, monthly),
                    textcoords="offset points", xytext=(8, 8), fontsize=8)

    ax.set_xlabel("Throughput (RPS) at Medium Load")
    ax.set_ylabel("Estimated Monthly Cost (USD)")
    ax.set_title("Cost vs Performance: Identifying the Efficiency Frontier")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "chart6_cost_vs_rps.png"))
    plt.close()
    print("  ✓ chart6_cost_vs_rps.png")


# ============================================================================
# 4. 导出 Excel
# ============================================================================

def export_excel(results):
    """导出所有数据表到一个 Excel 文件"""
    filepath = os.path.join(OUTPUT_DIR, "thesis_data.xlsx")

    perf_df = generate_performance_table(results)
    config_df = generate_config_table()
    cost_df = generate_cost_table(results)

    with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
        perf_df.to_excel(writer, sheet_name='Performance Summary', index=False)
        config_df.to_excel(writer, sheet_name='Infrastructure Config', index=False)
        cost_df.to_excel(writer, sheet_name='Cost Analysis', index=False)

        # 按环境分别输出详细数据
        for env_key, env_info in ENVIRONMENTS.items():
            rows = []
            for level_dir, level_info in LEVELS.items():
                m = results.get(level_dir, {}).get(env_key)
                if m:
                    row = {"Level": level_info["label"], "Users": level_info["users"]}
                    row.update(m)
                    rows.append(row)
            if rows:
                env_df = pd.DataFrame(rows)
                sheet_name = env_key[:31]  # Excel sheet name max 31 chars
                env_df.to_excel(writer, sheet_name=sheet_name, index=False)

    print(f"  ✓ {filepath}")
    return filepath


# Main

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("=" * 60)
    print("  Todoism Thesis Data Generator")
    print("=" * 60)

    # 1. 读取数据
    print("\n[1/4] Loading Locust results...")
    results = load_all_results()

    found = sum(len(envs) for envs in results.values())
    print(f"\n  Loaded {found}/18 test results")

    if found == 0:
        print("\n⚠ No data found. Make sure results/ directory exists with CSV files.")
        print("  Expected structure: results/L1-low-10u/aws-vm_stats.csv etc.")
        return

    # 2. 生成表格
    print("\n[2/4] Generating data tables...")
    perf_df = generate_performance_table(results)
    print(f"  ✓ Performance table: {len(perf_df)} rows")

    cost_df = generate_cost_table(results)
    print(f"  ✓ Cost table: {len(cost_df)} rows")

    # 3. 生成图表
    print("\n[3/4] Generating charts...")
    plot_rps_comparison(results)
    plot_p95_comparison(results)
    plot_error_rate(results)
    plot_cost_per_1k(results)
    plot_cost_breakdown(results)
    plot_cost_vs_rps(results)

    # 4. 导出 Excel
    print("\n[4/4] Exporting Excel...")
    export_excel(results)

    # 打印汇总表预览
    print("\n" + "=" * 60)
    print("  Performance Summary Preview")
    print("=" * 60)
    print(perf_df[["Environment", "Level", "RPS", "Avg (ms)", "P95 (ms)", "Error Rate (%)"]].to_string(index=False))

    print(f"\n✅ All outputs saved to {OUTPUT_DIR}/")
    print(f"   - thesis_data.xlsx (3 sheets + per-env details)")
    print(f"   - chart1-6 PNG files")


if __name__ == "__main__":
    main()
