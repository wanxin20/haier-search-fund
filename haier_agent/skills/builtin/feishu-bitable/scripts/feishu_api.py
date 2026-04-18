"""飞书多维表格 (Bitable) 通用 API 工具库。

重要：在 Windows MSYS/Git Bash 环境下，必须使用本库（Python urllib）
操作飞书 API，禁止使用 bash curl 发送含中文的请求体。
原因见 MEMORY.md「MSYS Bash 编码陷阱」。

用法示例：
    from feishu_api import FeishuBitableAPI

    api = FeishuBitableAPI()
    api.create_field(app_token, table_id, {"field_name": "点赞数", "type": 2})
    api.batch_create_records(app_token, table_id, [{"fields": {"点赞数": 100}}])
"""

import json
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

APP_ID = "cli_a87b462b16b9900e"
APP_SECRET = "AIqF5p6RxjiQO7WU8T6hJhn0BGZGHlw2"


class FeishuBitableAPI:
    def __init__(self, app_id: str = APP_ID, app_secret: str = APP_SECRET):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token = None

    @property
    def token(self) -> str:
        if not self._token:
            self._token = self._get_token()
        return self._token

    def refresh_token(self):
        """强制刷新 token。"""
        self._token = self._get_token()
        return self._token

    # ─── 内部方法 ───

    def _get_token(self) -> str:
        data = self._request("POST",
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal/",
            body={"app_id": self.app_id, "app_secret": self.app_secret},
            auth=False)
        return data["tenant_access_token"]

    def _request(self, method: str, url: str, body: dict | None = None, auth: bool = True) -> dict:
        """发送请求，返回解析后的 JSON。始终使用 Python urllib 保证 UTF-8 编码正确。"""
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"

        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")

        req = Request(url, data=data, headers=headers, method=method)
        try:
            resp = urlopen(req)
            result = json.loads(resp.read())
        except HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {e.code}: {error_body[:500]}")

        if result.get("code") != 0:
            raise RuntimeError(f"API error {result.get('code')}: {result.get('msg')} | {result.get('error', {}).get('message', '')}")
        return result

    def _base_url(self, app_token: str, table_id: str) -> str:
        return f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}"

    # ─── 字段操作 ───

    def list_fields(self, app_token: str, table_id: str) -> list[dict]:
        """列出表格所有字段。"""
        url = f"{self._base_url(app_token, table_id)}/fields?page_size=100"
        result = self._request("GET", url)
        return result["data"]["items"]

    def create_field(self, app_token: str, table_id: str, field: dict) -> dict:
        """创建字段。field 示例: {"field_name": "xxx", "type": 1}"""
        url = f"{self._base_url(app_token, table_id)}/fields"
        return self._request("POST", url, body=field)

    def update_field(self, app_token: str, table_id: str, field_id: str, field: dict) -> dict:
        """更新字段（改名/改类型）。"""
        url = f"{self._base_url(app_token, table_id)}/fields/{field_id}"
        return self._request("PUT", url, body=field)

    def delete_field(self, app_token: str, table_id: str, field_id: str) -> dict:
        """删除字段。"""
        url = f"{self._base_url(app_token, table_id)}/fields/{field_id}"
        return self._request("DELETE", url)

    def setup_fields(self, app_token: str, table_id: str, fields: list[dict],
                     rename_primary: str | None = None):
        """批量创建字段，可选重命名主键。跳过已存在的字段名。

        Args:
            fields: [{"field_name": "xxx", "type": 1, "property": {...}}, ...]
            rename_primary: 主键字段要改成的名字
        """
        existing = self.list_fields(app_token, table_id)
        existing_names = {f["field_name"] for f in existing}

        # 重命名主键
        if rename_primary:
            primary = next((f for f in existing if f["is_primary"]), None)
            if primary and primary["field_name"] != rename_primary:
                self.update_field(app_token, table_id, primary["field_id"],
                                  {"field_name": rename_primary, "type": primary["type"]})
                print(f"  主键改名: {primary['field_name']} → {rename_primary}")
                existing_names.add(rename_primary)

        # 创建新字段
        for f in fields:
            name = f["field_name"]
            if name in existing_names:
                print(f"  跳过已存在: {name}")
                continue
            self.create_field(app_token, table_id, f)
            print(f"  创建字段: {name}")
            time.sleep(0.2)

    # ─── 记录操作 ───

    def list_records(self, app_token: str, table_id: str, page_size: int = 100) -> list[dict]:
        """列出记录。"""
        url = f"{self._base_url(app_token, table_id)}/records?page_size={page_size}"
        result = self._request("GET", url)
        return result.get("data", {}).get("items", [])

    def batch_create_records(self, app_token: str, table_id: str,
                             records: list[dict], batch_size: int = 100) -> int:
        """批量创建记录，自动分批。返回成功数量。

        Args:
            records: [{"fields": {"字段名": 值, ...}}, ...]
        """
        url = f"{self._base_url(app_token, table_id)}/records/batch_create"
        success_count = 0

        for i in range(0, len(records), batch_size):
            batch = records[i:i + batch_size]
            result = self._request("POST", url, body={"records": batch})
            created = len(result.get("data", {}).get("records", []))
            success_count += created
            print(f"  批次 {i // batch_size + 1}: 写入 {created} 条")
            if i + batch_size < len(records):
                time.sleep(0.5)

        return success_count

    def batch_delete_records(self, app_token: str, table_id: str, record_ids: list[str]) -> dict:
        """批量删除记录。"""
        url = f"{self._base_url(app_token, table_id)}/records/batch_delete"
        return self._request("POST", url, body={"records": record_ids})

    def clear_all_records(self, app_token: str, table_id: str):
        """清空表格所有记录。"""
        records = self.list_records(app_token, table_id, page_size=500)
        if not records:
            print("  表格已为空")
            return
        ids = [r["record_id"] for r in records]
        self.batch_delete_records(app_token, table_id, ids)
        print(f"  已删除 {len(ids)} 条记录")

    # ─── 表操作 ───

    def list_tables(self, app_token: str) -> list[dict]:
        """列出多维表格中的所有数据表。"""
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables"
        result = self._request("GET", url)
        return result["data"]["items"]
