"""
Todoism 压测脚本 — 自适应认证版
基于 locust_todoism_working.py 结构，支持全部 6 个部署方案

认证策略（自动检测）：
  /register 返回 200 → API v1 Bearer token（Serverless: Lambda + Cloud Run）
  /register 返回 500 → Session + CSRF（VM/Container: EC2/GCE + ECS/GKE）

任务权重、wait_time、user weight 与原版 locust_todoism_working.py 完全一致
"""

from locust import HttpUser, task, between, SequentialTaskSet
import random
import json
import re


TODO_BODIES = [
    "Complete project report",
    "Review pull request #123",
    "Update documentation",
    "Fix authentication bug",
    "Optimize database queries",
    "Deploy to staging",
    "Write unit tests",
    "Refactor legacy code",
    "Security audit review",
    "Update dependencies",
]


class TodoismWorkingUserBehavior(SequentialTaskSet):

    def on_start(self):
        self.token = None        # Bearer token (API v1)
        self.csrf_token = None   # CSRF token (session 模式)
        self.item_ids = []
        self.use_api = False     # True = API v1, False = session

        self._setup_session()

    
    def _setup_session(self):
        """尝试 API v1 认证，失败则回退到 session 认证"""

        # 先试 /register（仅 DynamoDB 部署支持）
        r = self.client.get("/register", name="00-Register")
        if r.status_code == 200:
            try:
                data = r.json()
                username = data["username"]
                password = data["password"]
                # 获取 Bearer token
                t = self.client.post(
                    "/api/v1/oauth/token",
                    data={"grant_type": "password", "username": username, "password": password},
                    name="00-Get-Token",
                )
                if t.status_code == 200:
                    self.token = t.json().get("access_token")
                    self.use_api = True
                    self._load_items_api()
                    return
            except Exception:
                pass

        # 回退：session + CSRF（PostgreSQL 部署）
        self._setup_session_csrf()

    def _setup_session_csrf(self):
        """Session 模式：获取 CSRF token，直接访问 /app"""
        r = self.client.get("/", name="00-Get-CSRF")
        if r.status_code == 200:
            match = re.search(r'csrf_token\s*=\s*["\']([^"\']+)["\']', r.text)
            if match:
                self.csrf_token = match.group(1)

        r = self.client.get("/app", name="01-View-App")
        if r.status_code == 200:
            ids = re.findall(r'data-id="([^"]+)"', r.text)
            if ids:
                self.item_ids = ids

    def _load_items_api(self):
        r = self.client.get("/api/v1/user/items", headers=self._auth(), name="01-View-App")
        if r.status_code == 200:
            try:
                self.item_ids = [item["id"] for item in r.json().get("items", [])]
            except Exception:
                pass

    
    def _auth(self, with_json=False):
        if self.use_api:
            h = {"Authorization": f"Bearer {self.token}"}
        else:
            h = {}
            if self.csrf_token:
                h["X-CSRFToken"] = self.csrf_token
        if with_json:
            h["Content-Type"] = "application/json;charset=UTF-8"
        return h

    def _pick_id(self):
        return random.choice(self.item_ids) if self.item_ids else None

    
    @task(10)
    def view_app_page(self):
        """查看 Todo 列表 - 最高频"""
        if self.use_api:
            r = self.client.get("/api/v1/user/items", headers=self._auth(), name="View-App-Page")
            if r.status_code == 200:
                try:
                    items = r.json().get("items", [])
                    if items:
                        self.item_ids = [item["id"] for item in items]
                except Exception:
                    pass
        else:
            r = self.client.get("/app", name="View-App-Page")
            if r.status_code == 200:
                ids = re.findall(r'data-id="([^"]+)"', r.text)
                if ids:
                    self.item_ids = ids

    @task(6)
    def create_new_item(self):
        """创建新 Todo - 高频操作"""
        body = random.choice(TODO_BODIES)
        if self.use_api:
            r = self.client.post(
                "/api/v1/user/items",
                data=json.dumps({"body": body}),
                headers=self._auth(with_json=True),
                name="Create-Item",
            )
            if r.status_code in (200, 201):
                try:
                    new_id = r.json().get("id")
                    if new_id and new_id not in self.item_ids:
                        self.item_ids.append(new_id)
                except Exception:
                    pass
        else:
            r = self.client.post(
                "/items/new",
                data=json.dumps({"body": body}),
                headers=self._auth(with_json=True),
                name="Create-Item",
            )
            if r.status_code == 200:
                match = re.search(r'data-id="([^"]+)"', r.text)
                if match and match.group(1) not in self.item_ids:
                    self.item_ids.append(match.group(1))

    @task(8)
    def toggle_item_status(self):
        """切换 Todo 完成状态 - 高频操作"""
        item_id = self._pick_id()
        if not item_id:
            return
        if self.use_api:
            self.client.patch(
                f"/api/v1/user/items/{item_id}",
                headers=self._auth(),
                name="Toggle-Item",
            )
        else:
            self.client.patch(
                f"/item/{item_id}/toggle",
                headers=self._auth(),
                name="Toggle-Item",
            )

    @task(4)
    def edit_item(self):
        """编辑 Todo - 中频操作"""
        item_id = self._pick_id()
        if not item_id:
            return
        body = json.dumps({"body": f"Updated: Task #{random.randint(1000, 9999)}"})
        if self.use_api:
            self.client.put(
                f"/api/v1/user/items/{item_id}",
                data=body,
                headers=self._auth(with_json=True),
                name="Edit-Item",
            )
        else:
            self.client.put(
                f"/item/{item_id}/edit",
                data=body,
                headers=self._auth(with_json=True),
                name="Edit-Item",
            )

    @task(2)
    def delete_item(self):
        """删除 Todo - 低频操作"""
        if self.item_ids and len(self.item_ids) > 5:
            item_id = self.item_ids.pop(random.randrange(len(self.item_ids)))
        else:
            item_id = self._pick_id()
        if not item_id:
            return
        if self.use_api:
            self.client.delete(
                f"/api/v1/user/items/{item_id}",
                headers=self._auth(),
                name="Delete-Item",
            )
        else:
            self.client.delete(
                f"/item/{item_id}/delete",
                headers=self._auth(),
                name="Delete-Item",
            )

    @task(1)
    def clear_completed(self):
        """清除已完成的 Todo - 最低频"""
        if self.use_api:
            self.client.delete(
                "/api/v1/user/items/completed",
                headers=self._auth(),
                name="Clear-Completed",
            )
        else:
            self.client.delete(
                "/item/clear",
                headers=self._auth(),
                name="Clear-Completed",
            )

    @task(3)
    def load_intro(self):
        """加载介绍页"""
        self.client.get("/intro", name="Load-Intro")


class AuthenticatedUser(HttpUser):
    """模拟已认证用户"""
    tasks = [TodoismWorkingUserBehavior]
    wait_time = between(1, 3)
    weight = 7


class SimpleVisitor(HttpUser):
    """简单访客 - 只访问公开页面（与原版完全一致）"""
    wait_time = between(2, 5)
    weight = 3

    @task(10)
    def view_home(self):
        self.client.get("/", name="Visitor-Home")

    @task(5)
    def view_intro(self):
        self.client.get("/intro", name="Visitor-Intro")

    @task(4)
    def load_css(self):
        self.client.get("/static/css/style.css", name="CSS")

    @task(4)
    def load_js(self):
        self.client.get("/static/js/script.js", name="JS")

    @task(2)
    def view_app_redirect(self):
        self.client.get("/app", name="Try-App")


"""
【低压测 — 验证用，各部署通用】
locust -f locust_crud_test.py \
       --host=<deployment-url> \
       --users 1 --spawn-rate 1 --run-time 2m --headless \
       --html report_low.html --csv results_low

【各部署 host 参考】
AWS Lambda:    https://sen130skjk.execute-api.eu-north-1.amazonaws.com
GCP Cloud Run: https://<cloud-run-url>
GCP VM:        http://34.41.115.105
AWS EC2:       http://<alb-url>
GKE:           http://<gke-lb-url>
ECS Fargate:   http://<ecs-alb-url>

【认证模式自动检测】
/register → 200  ：使用 API v1 Bearer token（DynamoDB 部署）
/register → 500  ：使用 Session + CSRF（PostgreSQL 部署）
"""
