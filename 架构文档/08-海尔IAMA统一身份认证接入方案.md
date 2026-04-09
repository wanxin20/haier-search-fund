# 海尔 IAMA 统一身份认证接入方案

> 文档版本：1.0 | 日期：2026-04-08

## 一、概述

### 1.1 目标

接入海尔集团统一身份认证系统（IAMA），实现：

- **Admin 管理后台**：管理员通过 IAMA SSO 登录，无需单独注册账号
- **客户端 Web 应用**：第三方 Web 应用通过我们的 API 对接 IAMA，实现统一登录
- **保留本地登录**：SSO 登录与本地用户名/密码登录并存

### 1.2 认证协议

采用 **OAuth2 授权码模式**（Authorization Code），前端浏览器跳转方式。

### 1.3 IAMA 凭证

| 配置项 | 值 |
|--------|-----|
| appCode | `S00683` |
| client_id | `bff061da31270ee2f81c4d237c1bf268` |
| client_secret | `34aebccd28dde23d3f6f8fd288616f3e` |

### 1.4 环境域名

| 环境 | 登录页域名 | API 基地址 |
|------|-----------|-----------|
| 测试 | `https://iam-test.haier.net` | `https://iam-test.haier.net/api` |
| 生产 | `https://iama.haier.net` | `https://iama.haier.net/api` |

---

## 二、IAMA API 接口

### 2.1 授权码换 Token + 用户信息（核心接口）

```
POST {auth_host}/oauth/code/get/v2
Content-Type: application/json

{
  "client_id": "bff061da31270ee2f81c4d237c1bf268",
  "client_secret": "34aebccd28dde23d3f6f8fd288616f3e",
  "code": "授权码"
}
```

**返回**：

```json
{
  "result": "SUCCESS",
  "resultCode": "0",
  "resultMsg": "success",
  "data": {
    "access_token": "eyJhbGci...",
    "account": {
      "id": "1271984178532514913",
      "userName": "A0045896",
      "nickName": "孙立杰",
      "account": "210414311",
      "phone": "15264286132",
      "email": "15264286132@163.com",
      "status": 1,
      "domain": "IDM"
    }
  }
}
```

### 2.2 校验 Token 有效性

```
GET {auth_host}/oauth/token/check?client_id={client_id}
Headers:
  Application-Key: {client_id}
  Access-Token: {iama_access_token}
```

**返回**：`{ "data": true }` 或 `{ "data": false }`

### 2.3 前端跳转授权（登录页 URL 格式）

```
{login_host}?responseType=code&client_id={clientId}&redirect_uri={encodedRedirectUri}&state={state}
```

---

## 三、整体架构

### 3.1 流程图

```
浏览器(Admin/客户端Web)          我们的 Server (FastAPI)          IAMA 认证中心
        │                              │                              │
        │ ① GET /api/sso/authorize     │                              │
        │   ?redirect_uri=xxx          │                              │
        │─────────────────────────────→│                              │
        │                              │                              │
        │ ② 返回 IAMA 登录页 URL       │                              │
        │←─────────────────────────────│                              │
        │                              │                              │
        │ ③ 浏览器跳转到 IAMA 登录页   │                              │
        │─────────────────────────────────────────────────────────────→│
        │                              │                              │
        │                              │              ④ 用户在 IAMA 登录│
        │                              │                              │
        │ ⑤ IAMA 302 回调:             │                              │
        │   redirect_uri?code=xxx      │                              │
        │←─────────────────────────────────────────────────────────────│
        │                              │                              │
        │ ⑥ 前端从 URL 解析 code       │                              │
        │   POST /api/sso/callback     │                              │
        │   { code }                   │                              │
        │─────────────────────────────→│                              │
        │                              │ ⑦ POST /api/oauth/code/get/v2│
        │                              │ { code, client_id,           │
        │                              │   client_secret }            │
        │                              │─────────────────────────────→│
        │                              │                              │
        │                              │ ⑧ 返回 access_token +        │
        │                              │   account 用户信息            │
        │                              │←─────────────────────────────│
        │                              │                              │
        │                              │ ⑨ 查找/创建本地用户           │
        │                              │   签发本地 JWT               │
        │                              │                              │
        │ ⑩ 返回本地 JWT + 用户信息     │                              │
        │←─────────────────────────────│                              │
```

### 3.2 关键设计决策

| 决策 | 说明 |
|------|------|
| 不使用 IAMA JSSDK | JSSDK 面向 Java 体系，我们用 Python 后端 + HTTP API 直接对接 |
| 前端手动跳转 | `window.location.href` 跳转到 IAMA 登录页（参照官方 Vue 示例） |
| client_secret 不暴露给前端 | code 换 token 在后端完成 |
| 本地 JWT 双层机制 | IAMA token 仅用于换取用户信息 + 定期校验，日常鉴权使用本地 JWT |
| SSO 与本地登录并存 | `auth_source` 字段区分来源，SSO 用户无本地密码 |
| SSO 默认角色 USER | 管理员可在后台调整角色 |

---

## 四、后端改造（apps/server）

### 4.1 配置设计

在 `config.py` 中新增 `iama_env` 字段，通过环境变量 `HAIER_IAMA_ENV` 控制，两套环境配置硬编码：

```python
# config.py 新增字段
iama_env: str = "test"  # "test" | "prod"

# 环境配置映射（硬编码在 config 或 service 中）
IAMA_CONFIG = {
    "test": {
        "login_host": "https://iam-test.haier.net",
        "auth_host": "https://iam-test.haier.net/api",
        "client_id": "bff061da31270ee2f81c4d237c1bf268",
        "client_secret": "34aebccd28dde23d3f6f8fd288616f3e",
        "admin_redirect_uri": "http://139.217.226.70:5200/admin/sso/callback",
    },
    "prod": {
        "login_host": "https://iama.haier.net",
        "auth_host": "https://iama.haier.net/api",
        "client_id": "bff061da31270ee2f81c4d237c1bf268",
        "client_secret": "34aebccd28dde23d3f6f8fd288616f3e",
        "admin_redirect_uri": "",  # 生产域名待定
    },
}
```

### 4.2 数据库迁移

**新文件**：`apps/server/db/migrations/014_iama_sso.sql`

```sql
-- 用户表增加 IAMA 关联字段
ALTER TABLE users ADD COLUMN IF NOT EXISTS iama_user_id VARCHAR(128) UNIQUE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS iama_username VARCHAR(128);
ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_source VARCHAR(32) DEFAULT 'local';
ALTER TABLE users ADD COLUMN IF NOT EXISTS iama_access_token TEXT;

CREATE INDEX IF NOT EXISTS idx_users_iama_user_id
    ON users(iama_user_id) WHERE iama_user_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_users_auth_source
    ON users(auth_source);
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `iama_user_id` | `VARCHAR(128) UNIQUE` | IAMA 的 `account.id`，唯一标识 |
| `iama_username` | `VARCHAR(128)` | IAMA 的 `account.userName`（工号） |
| `auth_source` | `VARCHAR(32)` | 认证来源：`local` / `iama` |
| `iama_access_token` | `TEXT` | IAMA 的 access_token，用于定期校验有效性 |

### 4.3 枚举新增

**文件**：`apps/server/models/enums.py` — 新增：

```python
class AuthSource(StrEnum):
    """用户认证来源"""
    LOCAL = "local"   # 本地注册
    IAMA = "iama"     # 海尔统一身份认证
```

### 4.4 User 模型扩展

**文件**：`apps/server/models/user.py` — 新增 4 个字段：

```python
iama_user_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
iama_username: Mapped[str | None] = mapped_column(String(128), nullable=True)
auth_source: Mapped[str] = mapped_column(String(32), nullable=False, default="local", server_default="local")
iama_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
```

### 4.5 新增 IAMA 服务

**新文件**：`apps/server/services/iama_service.py`

| 方法 | 功能 |
|------|------|
| `get_iama_config()` | 根据 `settings.iama_env` 返回当前环境的 IAMA 配置 |
| `build_login_url(redirect_uri, state)` | 构建 IAMA 登录页跳转 URL |
| `exchange_code(code)` | 调用 `POST /api/oauth/code/get/v2`，code 换 token + 用户信息 |
| `check_token(access_token)` | 调用 `GET /api/oauth/token/check`，校验 IAMA token |
| `find_or_create_user(db, account)` | 根据 IAMA account 对象查找/创建本地用户 |

**用户映射规则**：

| IAMA 字段 | → 本地 User 字段 | 说明 |
|-----------|-----------------|------|
| `account.id` | `iama_user_id` | 唯一标识 |
| `account.userName` | `iama_username` + `username`（首次） | 工号 |
| `account.nickName` | `display_name` | 姓名 |
| `account.email` | `email` | 邮箱 |
| `access_token` | `iama_access_token` | 用于定期校验 |
| 固定 `"iama"` | `auth_source` | 标记来源 |
| 固定 `""` | `password_hash` | SSO 用户无本地密码 |
| 固定 `UserRole.USER` | `role` | 默认角色，管理员可调整 |

**用户匹配优先级**：
1. 按 `iama_user_id` 精确匹配（已关联的 SSO 用户）
2. 按 `username == account.userName` 匹配（本地已有同工号用户，自动关联）
3. 都没有则创建新用户

### 4.6 新增 SSO 路由

**新文件**：`apps/server/routers/sso.py`

| 接口 | 方法 | 路径 | 功能 |
|------|------|------|------|
| 获取登录 URL | GET | `/api/sso/authorize` | 返回 IAMA 登录页跳转 URL |
| SSO 回调 | POST | `/api/sso/callback` | 接收 code，换取 token，签发本地 JWT |

#### GET /api/sso/authorize

**请求参数**：

| 参数 | 必选 | 说明 |
|------|------|------|
| `redirect_uri` | 是 | 登录成功后的前端回调地址 |
| `state` | 否 | 透传状态，防 CSRF |

**返回**：

```json
{
  "authorize_url": "https://iam-test.haier.net?responseType=code&client_id=...&redirect_uri=...&state=...",
  "state": "随机生成的state值"
}
```

#### POST /api/sso/callback

**请求体**：

```json
{
  "code": "IAMA 返回的授权码",
  "state": "之前获取的 state 值"
}
```

**返回**（与 `/api/auth/login` 格式一致）：

```json
{
  "access_token": "本地JWT",
  "refresh_token": "本地refresh_token",
  "token_type": "bearer",
  "user": {
    "id": "uuid",
    "username": "A0045896",
    "display_name": "孙立杰",
    "email": "15264286132@163.com",
    "role": "user",
    "status": "active",
    "auth_source": "iama"
  }
}
```

### 4.7 Auth Schema 扩展

**文件**：`apps/server/schemas/auth.py`

- `UserResponse` 新增 `auth_source: str | None = None` 字段
- 新增 `SSOAuthorizeResponse`、`SSOCallbackRequest` schema

### 4.8 Token 刷新时校验 IAMA Token

**文件**：`apps/server/services/auth_service.py` — 修改 `refresh()` 方法

当用户 `auth_source == "iama"` 时，刷新本地 JWT 前先调用 IAMA `/api/oauth/token/check` 校验 IAMA token 是否仍有效。若失效，拒绝刷新，前端会跳转到登录页重新 SSO 登录。

### 4.9 IAMA Token 定期校验任务

**新文件**：`apps/server/services/iama_token_check.py`

与 `token_cleanup.py` 模式一致的后台定时任务：

- 每小时执行一次
- 查询 `auth_source='iama'` 且 `iama_access_token IS NOT NULL` 的用户
- 批量调用 IAMA token check 接口
- 失效的用户：清空 `iama_access_token`，将其活跃的本地 JWT 加入黑名单

在 `main.py` 的 `lifespan` 中启动/停止此任务。

### 4.10 本地登录拒绝 SSO 用户

**文件**：`apps/server/services/auth_service.py` — 修改 `login()` 方法

当用户 `auth_source == "iama"` 且 `password_hash == ""` 时，返回错误：`"该账号已绑定海尔统一身份认证，请使用 SSO 登录"`

### 4.11 审计日志

SSO 登录事件记录到 `audit_logs` 表：

- `action`: `SSO_LOGIN_SUCCESS` / `SSO_LOGIN_FAILED`
- `resource_type`: `auth`
- `detail`: 包含 IAMA 工号、来源等信息

---

## 五、Admin 前端改造（apps/admin）

### 5.1 新增 SSO 服务

**新文件**：`apps/admin/src/services/sso.ts`

```typescript
// getSSOAuthorizeUrl(redirectUri) → GET /api/sso/authorize
// ssoCallback(code, state)        → POST /api/sso/callback
```

### 5.2 新增 SSO 回调页面

**新文件**：`apps/admin/src/pages/SSOCallback.tsx`

流程：
1. 从 URL query 参数解析 `code` 和 `state`
2. 校验 `state` 与 `sessionStorage` 中保存的值一致
3. 调用 `POST /api/sso/callback` 发送 code
4. 收到本地 JWT 后存入 localStorage
5. 调用 `AuthContext.loginWithToken()` 更新登录状态
6. 跳转到首页
7. 异常时显示错误页面

### 5.3 改造登录页

**文件修改**：`apps/admin/src/pages/Login.tsx`

在现有用户名/密码表单下方添加：
- 分隔线（`<Divider>或</Divider>`）
- "海尔统一身份认证登录" 按钮

点击逻辑：
1. 调用 `getSSOAuthorizeUrl('http://139.217.226.70:5200/admin/sso/callback')`
2. 将返回的 `state` 存入 `sessionStorage`
3. `window.location.href = authorize_url` 跳转到 IAMA

### 5.4 AuthContext 扩展

**文件修改**：`apps/admin/src/contexts/AuthContext.tsx`

新增 `loginWithToken(accessToken, refreshToken, user)` 方法：
- 存 token 到 localStorage
- 设置 user 状态
- 获取权限列表

### 5.5 路由新增

**文件修改**：`apps/admin/src/App.tsx`

```tsx
<Route path="/sso/callback" element={<SSOCallback />} />  {/* 不需要 AuthGuard */}
```

### 5.6 类型扩展

**文件修改**：`apps/admin/src/types/auth.ts`

`UserInfo` 新增 `auth_source?: string` 字段。

---

## 六、客户端 Web 接入方案

### 6.1 接口列表

客户端 Web 应用使用与 Admin 完全相同的后端 API：

| 接口 | 说明 |
|------|------|
| `GET /api/sso/authorize?redirect_uri=xxx` | 获取 IAMA 登录跳转 URL |
| `POST /api/sso/callback` | 用授权码换取本地 JWT |
| 后续所有 API | 携带 `Authorization: Bearer {jwt}` |

### 6.2 接入步骤

```
1. 调用 GET /api/sso/authorize?redirect_uri=https://client-app.com/callback
   → 获取 { authorize_url, state }

2. 保存 state 到 sessionStorage
   window.location.href = authorize_url
   → 用户在 IAMA 登录

3. IAMA 回调到 https://client-app.com/callback?code=xxx
   → 客户端前端从 URL 解析 code

4. 调用 POST /api/sso/callback { code, state }
   → 获取 { access_token, refresh_token, user }

5. 后续请求携带 Authorization: Bearer {access_token}
```

### 6.3 客户端 JavaScript 示例

```javascript
// 1. 发起 SSO 登录
async function startSSOLogin() {
  const resp = await fetch(
    '/api/sso/authorize?redirect_uri=' + encodeURIComponent(window.location.origin + '/callback')
  );
  const { authorize_url, state } = await resp.json();
  sessionStorage.setItem('sso_state', state);
  window.location.href = authorize_url;
}

// 2. 回调页面处理（在 /callback 路由中）
async function handleSSOCallback() {
  const params = new URLSearchParams(window.location.search);
  const code = params.get('code');
  const state = params.get('state');
  const savedState = sessionStorage.getItem('sso_state');

  if (state !== savedState) throw new Error('state 不匹配');

  const resp = await fetch('/api/sso/callback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, state }),
  });
  const { access_token, refresh_token, user } = await resp.json();
  localStorage.setItem('access_token', access_token);
  localStorage.setItem('refresh_token', refresh_token);
}

// 3. 后续 API 调用
async function callAPI(url) {
  return fetch(url, {
    headers: { Authorization: 'Bearer ' + localStorage.getItem('access_token') },
  });
}
```

---

## 七、安全设计

| 风险点 | 对策 |
|--------|------|
| CSRF 攻击 | `state` 参数由后端生成随机值，回调时前端校验 |
| 授权码劫持 | `redirect_uri` 白名单校验 |
| client_secret 泄露 | code 换 token 在后端完成，secret 不暴露给前端 |
| 用户映射冲突 | 以 `iama_user_id` 为唯一标识，不依赖用户名 |
| SSO 用户密码安全 | `password_hash` 为空，`/api/auth/login` 拒绝本地密码登录 |
| IAMA 侧禁用感知 | 刷新 JWT 时校验 IAMA token + 后台每小时批量校验 |
| 审计追溯 | SSO 登录/失败均写入 audit_logs |

---

## 八、文件变更清单

### 后端（apps/server）

| 操作 | 文件 | 说明 |
|------|------|------|
| 新建 | `db/migrations/014_iama_sso.sql` | 用户表增加 IAMA 字段 |
| 修改 | `config.py` | 新增 `iama_env` 配置项 |
| 修改 | `models/enums.py` | 新增 `AuthSource` 枚举 |
| 修改 | `models/user.py` | 新增 4 个 IAMA 关联字段 |
| 修改 | `schemas/auth.py` | `UserResponse` 增加 `auth_source`，新增 SSO schema |
| 新建 | `services/iama_service.py` | IAMA HTTP API 对接服务 |
| 新建 | `routers/sso.py` | SSO 路由（authorize + callback） |
| 修改 | `main.py` | 注册 SSO 路由 + 启动 IAMA token 校验任务 |
| 修改 | `services/auth_service.py` | login 拒绝 SSO 用户 + refresh 校验 IAMA token |
| 新建 | `services/iama_token_check.py` | 定时批量校验 IAMA token 有效性 |

### 前端（apps/admin）

| 操作 | 文件 | 说明 |
|------|------|------|
| 新建 | `src/services/sso.ts` | SSO API 调用 |
| 新建 | `src/pages/SSOCallback.tsx` | SSO 回调页面 |
| 修改 | `src/pages/Login.tsx` | 添加 SSO 登录按钮 |
| 修改 | `src/contexts/AuthContext.tsx` | 新增 `loginWithToken` 方法 |
| 修改 | `src/App.tsx` | 新增 `/sso/callback` 路由 |
| 修改 | `src/types/auth.ts` | `UserInfo` 增加 `auth_source` |

---

## 九、实施步骤

| 阶段 | 步骤 | 前置条件 |
|------|------|---------|
| 1 | 执行数据库迁移 `014_iama_sso.sql` | — |
| 2 | 后端：config → enums → user model → schemas | 阶段 1 |
| 3 | 后端：iama_service → sso router → main.py 注册 | 阶段 2 |
| 4 | 后端：auth_service 修改 + iama_token_check 定时任务 | 阶段 3 |
| 5 | 前端：sso.ts → SSOCallback → Login → AuthContext → App | 阶段 3 |
| 6 | 联调测试（使用测试环境 `iam-test.haier.net`） | 阶段 4+5 |
| 7 | 切换 `HAIER_IAMA_ENV=prod` 部署生产 | 阶段 6 通过 |
