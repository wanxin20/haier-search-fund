# 客户端-服务端联通 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 haier_agent（本地 Python 客户端）和 web（React 前端）与已就绪的云端服务（localhost:8000）联通，实现认证、项目管理、记忆同步、技能商店四条核心通路。

**Architecture:** 浏览器 ↔ haier_agent(8765) ↔ 服务端(8000) 三层架构。浏览器通过 haier_agent 的 `/api/proxy/**` 反向代理访问服务端 API（已实现），haier_agent 的 `CloudClient` 处理 auth headers。本计划分 5 个阶段：认证登录 → 项目管理 → 记忆同步 → 技能商店 → 配置轮询。

**Tech Stack:** Python FastAPI (haier_agent), React 19 + TypeScript (web), httpx (cloud client), shadcn/ui, Tailwind CSS 4

---

## 现状分析

### 已实现 ✅
- 推理流：浏览器 → haier_agent SSE 聊天（完整可用）
- 本地功能：文件管理、RAG、记忆、技能执行（完整可用）
- 云端代理：`haier_agent/api/proxy.py` 反向代理 `/api/proxy/**`（代码就绪）
- 云端客户端：`haier_agent/sync/cloud_client.py` HTTP 封装（代码就绪）
- 认证存储：`haier_agent/sync/auth.py` keyring 管理（代码就绪）
- 记忆同步：`haier_agent/memory/sync.py` MemorySyncClient（代码就绪）
- 服务端全部 75 个 API 端点（已部署运行）

### 需要联通 🔌
1. **认证登录**：web 无登录页 → haier_agent 无登录 API → 服务端 `/api/auth/*`
2. **项目管理**：web 用硬编码 `project_id="default"` → 需要从服务端获取真实项目
3. **记忆同步**：MemorySyncClient 从未被调用 → 需要在 chat 结束后触发
4. **技能商店**：SkillsHub 用 mock 数据 → 需要从服务端 `/api/skills/*` 获取
5. **配置轮询**：未实现 → 需要定期 GET `/api/config` 获取公告/强制下线

### 文件结构规划

```
haier_agent/
├── api/
│   ├── auth.py              ← 新建：POST /agent/auth/login, /logout, /me
│   ├── proxy.py             ← 修改：Auth Header 翻译（本地token→云端JWT）
│   └── router.py            ← 修改：注册 auth 路由
├── sync/
│   └── auth.py              ← 已有：keyring token 存取
├── engine/
│   └── agent.py             ← 修改：chat 结束后触发记忆同步 + response text 积累
└── memory/
    └── sync.py              ← 已有：确认可用

web/src/
├── lib/
│   ├── api.ts               ← 修改：增加 cloud API 代理调用函数
│   └── cloud-api.ts         ← 新建：服务端 API 调用层（经 /api/proxy）
├── contexts/
│   ├── AuthContext.tsx       ← 新建：认证状态 Context
│   └── ProjectContext.tsx   ← 新建：项目状态 Context
├── hooks/
│   ├── useAuth.ts           ← 新建：认证状态管理
│   └── useProjects.ts       ← 新建：项目列表管理
├── modules/
│   ├── Login/
│   │   └── Login.tsx        ← 新建：登录页
│   ├── Workspace/
│   │   ├── Workspace.tsx    ← 修改：从 Context 读取 project
│   │   └── MiddlePane.tsx   ← 修改：chat context 传递真实项目信息
│   └── SkillsHub/
│       └── SkillsHub.tsx    ← 修改：从服务端获取技能列表
├── components/
│   └── ProjectSelector.tsx  ← 新建：项目选择器
└── App.tsx                  ← 修改：增加 Context Provider + 认证守卫
```

---

## Phase 0: Proxy Auth Header 翻译（前置，不做后面全 401）

### Task 0: 修复 proxy.py — 剥掉本地 token，注入云端 JWT

**Files:**
- Modify: `haier_agent/api/proxy.py`

**问题**：当前 proxy 原封不动转发浏览器请求头，浏览器发的是 `Authorization: Bearer <本地随机token>`，而云端服务器期望 `Authorization: Bearer <JWT>`。所有通过 `/api/proxy/**` 的调用都会被云端返回 401。

- [ ] **Step 1: 修改 proxy.py 增加 auth header 翻译**

```python
"""Reverse-proxy to the cloud API — /api/proxy/**."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
import httpx

from ..server.security import verify_local_token
from ..sync.auth import get_api_token, get_refresh_token, store_api_token
from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


async def _try_refresh_token(settings) -> str | None:
    """Attempt to refresh the cloud JWT using the stored refresh token."""
    refresh = get_refresh_token()
    if not refresh:
        return None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{settings.server_url.rstrip('/')}/api/auth/refresh",
                json={"refresh_token": refresh},
            )
            resp.raise_for_status()
            data = resp.json()
            new_token = data.get("access_token", "")
            if new_token:
                store_api_token(new_token)
                return new_token
    except Exception as exc:
        logger.warning("token_refresh_failed", error=str(exc))
    return None


def create_proxy_router() -> APIRouter:
    router = APIRouter()

    @router.api_route(
        "/{path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    )
    async def proxy(
        path: str,
        request: Request,
        _=Depends(verify_local_token),
    ):
        settings = get_settings()
        target_url = f"{settings.server_url.rstrip('/')}/{path}"

        # Forward query params
        if request.url.query:
            target_url += f"?{request.url.query}"

        # Forward headers — strip browser's local auth, inject cloud JWT
        skip = {"host", "connection", "transfer-encoding", "authorization"}
        headers = {
            k: v
            for k, v in request.headers.items()
            if k.lower() not in skip
        }

        cloud_token = get_api_token()
        if cloud_token:
            headers["authorization"] = f"Bearer {cloud_token}"

        body = await request.body()

        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                resp = await client.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    content=body,
                )
            except httpx.RequestError as exc:
                logger.error("proxy_error", url=target_url, error=str(exc))
                return Response(
                    content=f'{{"error": "{exc}"}}',
                    status_code=502,
                    media_type="application/json",
                )

            # Auto-refresh on 401 and retry once
            if resp.status_code == 401:
                new_token = await _try_refresh_token(settings)
                if new_token:
                    headers["authorization"] = f"Bearer {new_token}"
                    try:
                        resp = await client.request(
                            method=request.method,
                            url=target_url,
                            headers=headers,
                            content=body,
                        )
                    except httpx.RequestError as exc:
                        logger.error("proxy_retry_error", error=str(exc))
                        return Response(
                            content=f'{{"error": "{exc}"}}',
                            status_code=502,
                            media_type="application/json",
                        )

        return Response(
            content=resp.content,
            status_code=resp.status_code,
            headers=dict(resp.headers),
            media_type=resp.headers.get("content-type"),
        )

    return router
```

- [ ] **Step 2: 验证 proxy auth 翻译**

```bash
# 先登录拿到 JWT（需要先完成 Task 1，或手动 store token）
# 然后通过 proxy 调用需要认证的服务端 API
curl http://localhost:8765/api/proxy/api/auth/me \
  -H "Authorization: Bearer <本地token>"

# 预期：返回当前用户信息（而非 401）
```

- [ ] **Step 3: Commit**

```bash
git add haier_agent/api/proxy.py
git commit -m "fix(proxy): translate local auth token to cloud JWT with auto-refresh"
```

---

## Phase 1: 认证登录

### Task 1: haier_agent 登录 API

**Files:**
- Create: `haier_agent/api/auth.py`
- Modify: `haier_agent/api/router.py`
- Modify: `haier_agent/sync/auth.py`

- [ ] **Step 1: 创建 haier_agent/api/auth.py**

```python
"""Authentication endpoints — login, logout, me."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..sync.cloud_client import CloudClient
from ..sync.auth import (
    store_api_token,
    store_refresh_token,
    delete_api_token,
    get_api_token,
)
from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/agent/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    ok: bool
    user: dict | None = None
    error: str | None = None


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest, _=Depends(verify_local_token)):
    """Login to the cloud server and store tokens locally."""
    settings = get_settings()
    client = CloudClient(settings)
    try:
        data = await client.post(
            "/api/auth/login",
            {"username": req.username, "password": req.password},
        )
        token = data.get("access_token", "")
        refresh = data.get("refresh_token", "")
        if not token:
            return LoginResponse(ok=False, error="No token in response")

        store_api_token(token)
        if refresh:
            store_refresh_token(refresh)

        # TokenResponse already includes user object — no extra /me call needed
        user_data = data.get("user")
        if not user_data:
            # Fallback: fetch user info if not in login response
            user_data = await client.get("/api/auth/me")
        return LoginResponse(ok=True, user=user_data)
    except Exception as exc:
        logger.warning("login_failed", error=str(exc))
        return LoginResponse(ok=False, error=str(exc))
    finally:
        await client.close()


@router.post("/logout")
async def logout(_=Depends(verify_local_token)):
    """Clear stored cloud tokens."""
    delete_api_token()
    return {"ok": True}


@router.get("/me")
async def me(_=Depends(verify_local_token)):
    """Get current user info from cloud server."""
    token = get_api_token()
    if not token:
        raise HTTPException(status_code=401, detail="Not logged in to cloud")

    settings = get_settings()
    client = CloudClient(settings)
    try:
        user_data = await client.get("/api/auth/me")
        return {"ok": True, "user": user_data}
    except Exception as exc:
        logger.warning("me_failed", error=str(exc))
        raise HTTPException(status_code=401, detail=str(exc))
    finally:
        await client.close()


@router.get("/status")
async def auth_status(_=Depends(verify_local_token)):
    """Check if cloud auth token exists (without validating it)."""
    token = get_api_token()
    return {"authenticated": token is not None}
```

- [ ] **Step 2: 注册 auth 路由到 router.py**

在 `haier_agent/api/router.py` 的 `register_routes()` 中增加：

```python
from .auth import router as auth_router
# 在 register_routes 函数中：
app.include_router(auth_router)
```

- [ ] **Step 3: 验证 login API**

```bash
# 启动 haier_agent 后测试
curl -X POST http://localhost:8765/agent/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"test"}'

# 预期：返回 {"ok": true, "user": {...}} 或 {"ok": false, "error": "..."}
```

- [ ] **Step 4: Commit**

```bash
git add haier_agent/api/auth.py haier_agent/api/router.py
git commit -m "feat(agent): add auth login/logout/me API endpoints"
```

---

### Task 2: web 登录页

**Files:**
- Create: `web/src/modules/Login/Login.tsx`
- Create: `web/src/hooks/useAuth.ts`
- Create: `web/src/lib/cloud-api.ts`
- Modify: `web/src/App.tsx`

- [ ] **Step 1: 创建 cloud-api.ts — 服务端 API 调用层**

```typescript
// web/src/lib/cloud-api.ts
/**
 * Cloud API calls via haier_agent proxy.
 *
 * 两种路径：
 * 1. /agent/auth/* — haier_agent 自身处理的认证端点
 * 2. /api/proxy/* — haier_agent 透传到服务端的代理端点
 */

import { authHeaders } from './api';

async function jsonPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonGet<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: authHeaders() });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonPut<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, {
    method: 'PUT',
    headers: authHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function jsonDelete<T>(path: string): Promise<T> {
  const res = await fetch(path, {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

// ── Auth (via haier_agent directly) ──

export interface CloudUser {
  id: string;
  username: string;
  email: string;
  display_name: string | null;
  role: string;
  status: string;
}

export async function cloudLogin(
  username: string,
  password: string,
): Promise<{ ok: boolean; user?: CloudUser; error?: string }> {
  return jsonPost('/agent/auth/login', { username, password });
}

export async function cloudLogout(): Promise<void> {
  await jsonPost('/agent/auth/logout', {});
}

export async function cloudMe(): Promise<{ ok: boolean; user: CloudUser }> {
  return jsonGet('/agent/auth/me');
}

export async function cloudAuthStatus(): Promise<{ authenticated: boolean }> {
  return jsonGet('/agent/auth/status');
}

// ── Projects (via proxy) ──

export interface Project {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  stage: string;
  settings: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  owner_id: string | null;
}

export async function getProjects(): Promise<Project[]> {
  return jsonGet('/api/proxy/api/projects');
}

export async function getProject(id: string): Promise<Project> {
  return jsonGet(`/api/proxy/api/projects/${id}`);
}

export async function createProject(data: {
  workspace_id: string;
  name: string;
  description?: string;
}): Promise<Project> {
  return jsonPost('/api/proxy/api/projects', data);
}

export async function updateProjectStage(
  id: string,
  stage: string,
): Promise<Project> {
  return jsonPut(`/api/proxy/api/projects/${id}/stage`, { stage });
}

// ── Workspaces (via proxy) ──

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
  owner_id: string;
  created_at: string;
}

export async function getWorkspaces(): Promise<Workspace[]> {
  return jsonGet('/api/proxy/api/workspaces');
}

export async function createWorkspace(data: {
  name: string;
  description?: string;
}): Promise<Workspace> {
  return jsonPost('/api/proxy/api/workspaces', data);
}

// ── Cloud Skills (via proxy) ──

export interface CloudSkill {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  version: string;
  author_id: string;
  status: string;
  downloads: number;
  is_public: boolean;
}

export async function getCloudSkills(): Promise<CloudSkill[]> {
  return jsonGet('/api/proxy/api/skills');
}

export async function getSkillDetail(id: string): Promise<CloudSkill> {
  return jsonGet(`/api/proxy/api/skills/${id}`);
}

export async function installSkill(skillId: string, projectId: string): Promise<unknown> {
  return jsonPost(`/api/proxy/api/skills/${skillId}/install`, { project_id: projectId });
}

// ── Client Config (via proxy) ──

export interface ClientConfig {
  announcements: Array<{ id: string; title: string; content: string }>;
  force_logout: boolean;
  skill_updates: Record<string, string>;
}

export async function getClientConfig(): Promise<ClientConfig> {
  return jsonGet('/api/proxy/api/config');
}

// ── Memory Sync (via proxy) ──

export interface CloudMemory {
  id: string;
  project_id: string;
  category: string;
  key: string;
  content: string;
  version: number;
}

export async function getCloudMemories(projectId: string): Promise<CloudMemory[]> {
  return jsonGet(`/api/proxy/api/memory/${projectId}`);
}
```

- [ ] **Step 2: 创建 useAuth hook**

```typescript
// web/src/hooks/useAuth.ts
import { useState, useEffect, useCallback } from 'react';
import { cloudLogin, cloudLogout, cloudMe, cloudAuthStatus, type CloudUser } from '../lib/cloud-api';

interface AuthState {
  loading: boolean;
  authenticated: boolean;
  user: CloudUser | null;
  error: string | null;
}

export function useAuth() {
  const [state, setState] = useState<AuthState>({
    loading: true,
    authenticated: false,
    user: null,
    error: null,
  });

  // Check auth status on mount
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { authenticated } = await cloudAuthStatus();
        if (!authenticated || cancelled) {
          setState({ loading: false, authenticated: false, user: null, error: null });
          return;
        }
        const { user } = await cloudMe();
        if (!cancelled) {
          setState({ loading: false, authenticated: true, user, error: null });
        }
      } catch {
        if (!cancelled) {
          setState({ loading: false, authenticated: false, user: null, error: null });
        }
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    setState(s => ({ ...s, loading: true, error: null }));
    try {
      const result = await cloudLogin(username, password);
      if (result.ok && result.user) {
        setState({ loading: false, authenticated: true, user: result.user, error: null });
        return true;
      }
      setState(s => ({ ...s, loading: false, error: result.error ?? 'Login failed' }));
      return false;
    } catch (e) {
      setState(s => ({ ...s, loading: false, error: String(e) }));
      return false;
    }
  }, []);

  const logout = useCallback(async () => {
    await cloudLogout();
    setState({ loading: false, authenticated: false, user: null, error: null });
  }, []);

  return { ...state, login, logout };
}
```

- [ ] **Step 3: 创建 Login 页面组件**

```tsx
// web/src/modules/Login/Login.tsx
import { useState } from 'react';
import { Button } from '../../components/ui/button';
import { Input } from '../../components/ui/input';

interface LoginProps {
  onLogin: (username: string, password: string) => Promise<boolean>;
  loading: boolean;
  error: string | null;
}

export default function Login({ onLogin, loading, error }: LoginProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username || !password) return;
    await onLogin(username, password);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background">
      <div className="w-full max-w-sm space-y-6 rounded-lg border p-8 shadow-sm">
        <div className="text-center">
          <h1 className="text-2xl font-bold tracking-tight">海尔·搜索基金</h1>
          <p className="mt-2 text-sm text-muted-foreground">登录以继续</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="username" className="text-sm font-medium">
              用户名
            </label>
            <Input
              id="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="请输入用户名"
              autoComplete="username"
              disabled={loading}
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="password" className="text-sm font-medium">
              密码
            </label>
            <Input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="请输入密码"
              autoComplete="current-password"
              disabled={loading}
            />
          </div>

          {error && (
            <p className="text-sm text-destructive">{error}</p>
          )}

          <Button type="submit" className="w-full" disabled={loading || !username || !password}>
            {loading ? '登录中...' : '登录'}
          </Button>
        </form>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: 创建 AuthContext — 全局共享认证状态**

因为 App.tsx 用 `modules.map(([key, Module]) => <Module />)` 渲染模块，无法传 props。
用 React Context 让所有子模块自行获取 auth/project 状态。

```tsx
// web/src/contexts/AuthContext.tsx
import { createContext, useContext, type ReactNode } from 'react';
import { useAuth } from '../hooks/useAuth';
import type { CloudUser } from '../lib/cloud-api';

interface AuthContextValue {
  loading: boolean;
  authenticated: boolean;
  user: CloudUser | null;
  error: string | null;
  login: (username: string, password: string) => Promise<boolean>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const auth = useAuth();
  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}

export function useAuthContext(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuthContext must be inside AuthProvider');
  return ctx;
}
```

- [ ] **Step 5: 修改 App.tsx — AuthProvider + 认证守卫**

```tsx
// web/src/App.tsx
import { useState, type ComponentType } from 'react';
import { Sidebar } from './components/Sidebar';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Workspace } from './modules/Workspace/Workspace';
import { SkillsHub } from './modules/SkillsHub/SkillsHub';
import { Workflow } from './modules/Workflow/Workflow';
import { DataVFS } from './modules/DataVFS/DataVFS';
import { Console } from './modules/Console/Console';
import { TooltipProvider } from './components/ui/tooltip';
import { ConfirmDialogProvider } from './components/ConfirmDialog';
import { AuthProvider, useAuthContext } from './contexts/AuthContext';
import Login from './modules/Login/Login';

export type ModuleType = 'workspace' | 'skills' | 'workflow' | 'data' | 'console';

const modules: [ModuleType, ComponentType][] = [
  ['workspace', Workspace],
  ['skills', SkillsHub],
  ['workflow', Workflow],
  ['data', DataVFS],
  ['console', Console],
];

function AuthGuard({ children }: { children: React.ReactNode }) {
  const { loading, authenticated, login, error } = useAuthContext();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-950 text-zinc-50">
        <p className="text-zinc-400">正在检查登录状态...</p>
      </div>
    );
  }

  if (!authenticated) {
    return <Login onLogin={login} loading={loading} error={error} />;
  }

  return <>{children}</>;
}

export default function App() {
  const [activeModule, setActiveModule] = useState<ModuleType>('workspace');

  return (
    <AuthProvider>
      <TooltipProvider>
        <ConfirmDialogProvider>
          <AuthGuard>
            <div className="flex h-screen w-full bg-zinc-950 text-zinc-50 overflow-hidden font-sans">
              <Sidebar activeModule={activeModule} setActiveModule={setActiveModule} />
              <ErrorBoundary>
                <main className="flex-1 flex flex-col overflow-hidden relative">
                  {modules.map(([key, Module]) => (
                    <div key={key} className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === key ? 'flex' : 'none' }}>
                      <Module />
                    </div>
                  ))}
                </main>
              </ErrorBoundary>
            </div>
          </AuthGuard>
        </ConfirmDialogProvider>
      </TooltipProvider>
    </AuthProvider>
  );
}
```

关键点：`<Module />` 不需要 props —— 子模块通过 `useAuthContext()` 自取认证状态。

- [ ] **Step 5: 验证登录流程**

```
1. 启动服务端 (localhost:8000)
2. 启动 haier_agent (localhost:8765)
3. 启动 web dev server (localhost:5173)
4. 打开浏览器 → 应显示登录页
5. 输入服务端用户凭据 → 登录成功后跳转主界面
6. 刷新页面 → 应自动恢复登录状态（keyring 存储的 token）
```

- [ ] **Step 6: Commit**

```bash
git add web/src/lib/cloud-api.ts web/src/hooks/useAuth.ts web/src/modules/Login/Login.tsx web/src/App.tsx haier_agent/api/auth.py haier_agent/api/router.py
git commit -m "feat: add cloud auth login flow (agent + web)"
```

---

## Phase 2: 项目管理

### Task 3: 项目选择器与上下文传递

**Files:**
- Create: `web/src/hooks/useProjects.ts`
- Create: `web/src/contexts/ProjectContext.tsx`
- Create: `web/src/components/ProjectSelector.tsx`
- Modify: `web/src/App.tsx` — 增加 ProjectProvider
- Modify: `web/src/modules/Workspace/MiddlePane.tsx` — 从 Context 读取 project

- [ ] **Step 1: 创建 useProjects hook**

```typescript
// web/src/hooks/useProjects.ts
import { useState, useEffect, useCallback } from 'react';
import { getProjects, getWorkspaces, createProject, type Project, type Workspace } from '../lib/cloud-api';

interface ProjectsState {
  loading: boolean;
  workspaces: Workspace[];
  projects: Project[];
  activeProject: Project | null;
  error: string | null;
}

export function useProjects() {
  const [state, setState] = useState<ProjectsState>({
    loading: true,
    workspaces: [],
    projects: [],
    activeProject: null,
    error: null,
  });

  const refresh = useCallback(async () => {
    setState(s => ({ ...s, loading: true }));
    try {
      const [workspaces, projects] = await Promise.all([
        getWorkspaces(),
        getProjects(),
      ]);
      setState(s => ({
        ...s,
        loading: false,
        workspaces,
        projects,
        // Preserve active selection, or pick first
        activeProject: s.activeProject
          ? projects.find(p => p.id === s.activeProject!.id) ?? projects[0] ?? null
          : projects[0] ?? null,
        error: null,
      }));
    } catch (e) {
      setState(s => ({ ...s, loading: false, error: String(e) }));
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const selectProject = useCallback((project: Project) => {
    setState(s => ({ ...s, activeProject: project }));
  }, []);

  const addProject = useCallback(async (workspaceId: string, name: string, description?: string) => {
    const project = await createProject({ workspace_id: workspaceId, name, description });
    await refresh();
    setState(s => ({ ...s, activeProject: project }));
    return project;
  }, [refresh]);

  return { ...state, refresh, selectProject, addProject };
}
```

- [ ] **Step 2: 创建 ProjectSelector 组件**

```tsx
// web/src/components/ProjectSelector.tsx
import { ChevronDown, Plus, FolderOpen } from 'lucide-react';
import { useState } from 'react';
import { Button } from './ui/button';
import type { Project, Workspace } from '../lib/cloud-api';

interface Props {
  projects: Project[];
  workspaces: Workspace[];
  activeProject: Project | null;
  onSelect: (project: Project) => void;
  onAdd: (workspaceId: string, name: string) => Promise<unknown>;
}

export default function ProjectSelector({ projects, workspaces, activeProject, onSelect, onAdd }: Props) {
  const [open, setOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [newName, setNewName] = useState('');

  const handleAdd = async () => {
    if (!newName.trim() || workspaces.length === 0) return;
    await onAdd(workspaces[0].id, newName.trim());
    setNewName('');
    setAdding(false);
  };

  // 按阶段分组显示
  const stageLabels: Record<string, string> = {
    draft: '草稿',
    research: '立项调研',
    screening: '初筛通过',
    due_diligence: '深度尽调',
    investment_review: '投决会审',
    signing: '签约交割',
    post_investment: '投后管理',
  };

  return (
    <div className="relative">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => setOpen(!open)}
        className="flex items-center gap-2 max-w-[220px]"
      >
        <FolderOpen className="h-4 w-4 shrink-0" />
        <span className="truncate">{activeProject?.name ?? '选择项目'}</span>
        {activeProject?.stage && (
          <span className="text-xs text-muted-foreground">
            {stageLabels[activeProject.stage] ?? activeProject.stage}
          </span>
        )}
        <ChevronDown className="h-3 w-3 shrink-0" />
      </Button>

      {open && (
        <div className="absolute top-full left-0 z-50 mt-1 w-72 rounded-md border bg-popover p-2 shadow-md">
          <div className="max-h-64 overflow-y-auto space-y-1">
            {projects.map(p => (
              <button
                key={p.id}
                onClick={() => { onSelect(p); setOpen(false); }}
                className={`w-full text-left px-3 py-2 rounded-sm text-sm hover:bg-accent flex items-center justify-between ${
                  p.id === activeProject?.id ? 'bg-accent' : ''
                }`}
              >
                <span className="truncate">{p.name}</span>
                <span className="text-xs text-muted-foreground ml-2 shrink-0">
                  {stageLabels[p.stage] ?? p.stage}
                </span>
              </button>
            ))}
          </div>

          <div className="border-t mt-2 pt-2">
            {adding ? (
              <div className="flex gap-2">
                <input
                  className="flex-1 rounded border px-2 py-1 text-sm bg-background"
                  placeholder="项目名称"
                  value={newName}
                  onChange={e => setNewName(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && handleAdd()}
                  autoFocus
                />
                <Button size="sm" onClick={handleAdd}>创建</Button>
              </div>
            ) : (
              <button
                onClick={() => setAdding(true)}
                className="w-full text-left px-3 py-2 rounded-sm text-sm hover:bg-accent flex items-center gap-2 text-muted-foreground"
              >
                <Plus className="h-3 w-3" /> 新建项目
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: 创建 ProjectContext**

```tsx
// web/src/contexts/ProjectContext.tsx
import { createContext, useContext, type ReactNode } from 'react';
import { useProjects } from '../hooks/useProjects';
import type { Project, Workspace } from '../lib/cloud-api';

interface ProjectContextValue {
  loading: boolean;
  workspaces: Workspace[];
  projects: Project[];
  activeProject: Project | null;
  error: string | null;
  selectProject: (project: Project) => void;
  addProject: (workspaceId: string, name: string, description?: string) => Promise<Project>;
  refresh: () => Promise<void>;
}

const ProjectContext = createContext<ProjectContextValue | null>(null);

export function ProjectProvider({ children }: { children: ReactNode }) {
  const projects = useProjects();
  return <ProjectContext.Provider value={projects}>{children}</ProjectContext.Provider>;
}

export function useProjectContext(): ProjectContextValue {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error('useProjectContext must be inside ProjectProvider');
  return ctx;
}
```

- [ ] **Step 4: 修改 App.tsx — 增加 ProjectProvider**

在 `AuthGuard` 内层包裹 `ProjectProvider`，并在 Sidebar 旁加入 ProjectSelector：

```tsx
// App.tsx 的 AuthGuard children 部分改为：
<AuthGuard>
  <ProjectProvider>
    <div className="flex h-screen w-full bg-zinc-950 text-zinc-50 overflow-hidden font-sans">
      <Sidebar activeModule={activeModule} setActiveModule={setActiveModule} />
      {/* ... modules ... */}
    </div>
  </ProjectProvider>
</AuthGuard>
```

ProjectSelector 放在 Sidebar 底部或顶栏中，用 `useProjectContext()` 自取数据。

- [ ] **Step 5: 修改 MiddlePane — 从 Context 读取项目**

在 `MiddlePane.tsx` 中，不需要接收 props，直接使用 Context：

```typescript
import { useProjectContext } from '../../contexts/ProjectContext';

// 在 MiddlePane 组件内：
const { activeProject } = useProjectContext();

// postChat 调用改为：
postChat(message, {
  projectId: activeProject?.id ?? 'default',
  sessionId,
  context: {
    project_name: activeProject?.name,
    project_stage: activeProject?.stage,
    project_industry: (activeProject?.settings as Record<string, unknown>)?.industry,
  },
})
```

这样 Workspace.tsx 完全不需要修改 —— MiddlePane 自己从 Context 获取项目信息。

- [ ] **Step 5: 验证项目切换**

```
1. 登录后应自动加载项目列表
2. 选择不同项目 → chat 的 project_id 跟随切换
3. 新建项目 → 调用服务端 API 创建 → 自动选中
4. 项目阶段标签正确显示
```

- [ ] **Step 6: Commit**

```bash
git add web/src/hooks/useProjects.ts web/src/components/ProjectSelector.tsx web/src/App.tsx web/src/modules/Workspace/Workspace.tsx web/src/modules/Workspace/MiddlePane.tsx
git commit -m "feat: add project selector with cloud project management"
```

---

## Phase 3: 记忆同步

### Task 4: 在 chat 结束后触发记忆同步

**Files:**
- Modify: `haier_agent/engine/agent.py`
- Modify: `haier_agent/api/chat.py`

- [ ] **Step 1: 在 agent.py 的 run() 中积累 response text 并触发记忆同步**

在 `AgentEngine.run()` 方法中做两处改动：

**改动 A**：在 `try` 块的 `async for` 循环前初始化累加器，在循环内收集文本：

```python
        # agent.py run() 方法的 try 块内，async for 之前新增：
        response_parts: list[str] = []

        async for message in client.receive_response():
            sse_events = message_to_sse_events(message)
            for event in sse_events:
                # 积累 assistant 文本用于后续记忆抽取
                if event.get("type") == "text":
                    response_parts.append(event.get("content", ""))
                yield event

            if isinstance(message, ResultMessage):
                # ... 保持原有的 session 注册和 usage yield 不变 ...

                # 在 yield usage 之后，触发后台记忆同步
                if self.project_id and self.project_id != "default":
                    full_response_text = "".join(response_parts)
                    self._schedule_memory_sync(
                        user_message, full_response_text, self.project_id
                    )
```

**改动 B**：在 `AgentEngine` 类中新增 `_schedule_memory_sync` 方法：

```python
    def _schedule_memory_sync(
        self, user_message: str, assistant_text: str, project_id: str
    ) -> None:
        """Fire-and-forget background task to extract and push memory."""
        import anthropic
        from ..memory.sync import MemorySyncClient

        settings = self.settings

        async def _sync():
            try:
                sync_client = MemorySyncClient(
                    settings,
                    anthropic_client=anthropic.AsyncAnthropic(
                        api_key=settings.anthropic_api_key,
                        base_url=settings.anthropic_base_url or None,
                    ),
                )
                messages = [
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": assistant_text},
                ]
                await sync_client.extract_and_push(project_id, messages)
                await sync_client.close()
            except Exception as exc:
                logger.warning("background_memory_sync_failed", error=str(exc))

        asyncio.create_task(_sync())
```

关键点：`response_parts` 在 async generator 的 try 块内，生命周期覆盖整个 stream。`_schedule_memory_sync` 用 `asyncio.create_task` 不阻塞 SSE 响应。

- [ ] **Step 3: 验证记忆同步**

```
1. 选择一个真实项目（非 default）
2. 进行一段对话
3. 对话结束后检查服务端 /api/memory/{project_id} 是否有新记忆
4. 检查日志中是否有 memory_synced 或 memory_sync_failed_queued
```

- [ ] **Step 4: Commit**

```bash
git add haier_agent/engine/agent.py
git commit -m "feat(agent): trigger memory sync after chat completion"
```

---

## Phase 4: 技能商店联通

### Task 5: SkillsHub 从服务端获取技能

**Files:**
- Modify: `web/src/modules/SkillsHub/SkillsHub.tsx`

- [ ] **Step 1: 替换 mock 数据为真实 API 调用**

在 `SkillsHub.tsx` 中：

```typescript
import { useState, useEffect } from 'react';
import { getCloudSkills, type CloudSkill, installSkill } from '../../lib/cloud-api';
import { getSkills, type SkillInfo } from '../../lib/api';

// 在 SkillsHub 组件中：
const [cloudSkills, setCloudSkills] = useState<CloudSkill[]>([]);
const [localSkills, setLocalSkills] = useState<SkillInfo[]>([]);
const [loading, setLoading] = useState(true);

useEffect(() => {
  Promise.all([
    getCloudSkills().catch(() => []),
    getSkills().catch(() => []),
  ]).then(([cloud, local]) => {
    setCloudSkills(cloud);
    setLocalSkills(local);
    setLoading(false);
  });
}, []);

// 安装按钮调用：
const handleInstall = async (skillId: string, projectId: string) => {
  await installSkill(skillId, projectId);
  // 刷新本地技能列表
  const local = await getSkills();
  setLocalSkills(local);
};
```

Replace the existing hardcoded `SKILL_CATEGORIES` and mock skill data with the fetched `cloudSkills` array. Map `CloudSkill` fields to the existing UI card structure.

- [ ] **Step 2: 验证**

```
1. 进入 SkillsHub 页面
2. 应显示从服务端获取的技能列表
3. 点击安装 → 调用服务端 install API
4. 本地技能列表刷新
```

- [ ] **Step 3: Commit**

```bash
git add web/src/modules/SkillsHub/SkillsHub.tsx
git commit -m "feat(web): connect SkillsHub to cloud skills API"
```

---

## Phase 5: 配置轮询与公告

### Task 6: 客户端配置轮询

**Files:**
- Create: `web/src/hooks/useClientConfig.ts`
- Modify: `web/src/App.tsx`

- [ ] **Step 1: 创建 useClientConfig hook**

```typescript
// web/src/hooks/useClientConfig.ts
import { useState, useEffect, useRef } from 'react';
import { getClientConfig, type ClientConfig } from '../lib/cloud-api';

const POLL_INTERVAL = 5 * 60 * 1000; // 5 minutes

export function useClientConfig(onForceLogout: () => void) {
  const [announcements, setAnnouncements] = useState<ClientConfig['announcements']>([]);
  const timerRef = useRef<ReturnType<typeof setInterval>>();

  useEffect(() => {
    const poll = async () => {
      try {
        const config = await getClientConfig();
        if (config.force_logout) {
          onForceLogout();
          return;
        }
        setAnnouncements(config.announcements ?? []);
      } catch {
        // Silent fail — config polling is best-effort
      }
    };

    poll(); // Initial fetch
    timerRef.current = setInterval(poll, POLL_INTERVAL);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [onForceLogout]);

  return { announcements };
}
```

- [ ] **Step 2: 在 App.tsx 中使用**

```tsx
import { useClientConfig } from './hooks/useClientConfig';

// 在 App 组件内，authenticated 之后：
const { announcements } = useClientConfig(logout);

// 在主界面顶部显示公告（如有）
{announcements.length > 0 && (
  <div className="bg-blue-50 dark:bg-blue-950 border-b px-4 py-2 text-sm">
    {announcements[0].title}: {announcements[0].content}
  </div>
)}
```

- [ ] **Step 3: 验证**

```
1. 启动后 5 分钟内不轮询第二次（首次立即拉取）
2. 在服务端管理后台发布公告 → 下次轮询后前端显示
3. 服务端设置 force_logout → 客户端自动退出登录
```

- [ ] **Step 4: Commit**

```bash
git add web/src/hooks/useClientConfig.ts web/src/App.tsx
git commit -m "feat(web): add client config polling with announcements and force-logout"
```

---

## 执行顺序与依赖关系

```
Task 0 (proxy auth 翻译) ← 前置，不做后面全 401
  └── Task 1 (agent auth API)
        └── Task 2 (web login + AuthContext)  ← 依赖 Task 1
              └── Task 3 (project selector + ProjectContext) ← 依赖 Task 2
                    ├── Task 4 (memory sync) ← 依赖 Task 3（需 project_id）
                    ├── Task 5 (skills hub) ← 可并行
                    └── Task 6 (config poll) ← 可并行
```

**严格顺序**：Task 0 → 1 → 2 → 3（每一步是下一步的前提）
**可并行组**：Task 4 + Task 5 + Task 6 互相独立，可同时执行。

---

## 验收标准

1. **Proxy 翻译**：通过 `/api/proxy/api/auth/me` 能拿到用户信息（非 401）
2. **认证**：打开浏览器 → 显示登录页 → 输入凭据 → 登录成功 → 刷新页面保持登录
3. **JWT 自动续期**：云端 JWT 过期后，proxy 自动 refresh 重试（无需用户重新登录）
4. **项目管理**：登录后显示项目列表 → 可切换项目 → 可新建项目 → chat 使用真实 project_id
5. **Context 架构**：子模块通过 `useAuthContext()` / `useProjectContext()` 获取状态，无 prop drilling
6. **记忆同步**：对话结束后 → 服务端 memories 表有新记录 → 离线时入队、恢复后重试
7. **技能商店**：SkillsHub 显示服务端技能 → 可安装技能到本地
8. **配置轮询**：启动后拉取配置 → 公告显示 → force_logout 生效
