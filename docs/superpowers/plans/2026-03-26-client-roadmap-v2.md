# Client-Side Roadmap V2 — Corrected & Complete

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete all remaining client-side (haier_agent/ + web/) implementation, optimization, and polish work across 5 sprints.

**Architecture:** haier_agent is a FastAPI + Claude Agent SDK backend with SQLite/ChromaDB; web is a React 19 + Vite + Tailwind frontend. Local-first reasoning, cloud metadata sync. Two API layers: local agent (`/agent/*`) and cloud proxy (`/api/proxy/*`).

**Tech Stack:** Python 3.11+ / FastAPI / SQLite / ChromaDB / Claude Agent SDK; React 19 / TypeScript 5.8 / Vite 6 / Tailwind CSS 4 / ECharts / Mermaid

---

## Reference: Key Source Files

| Area | Path | Notes |
|------|------|-------|
| Agent engine | `haier_agent/engine/agent.py` | Per-request AgentEngine, ClaudeSDKClient lifecycle |
| SSE streaming | `haier_agent/api/chat.py` + `haier_agent/utils/streaming.py` | `sse_comment()` defined but unused |
| Skills executor | `haier_agent/skills/executor.py` | Imports `call_external_skill`, `_run_external` wired |
| Embedding | `haier_agent/engine/embedding.py` | Startup-time config decision (Voyage vs BGE) |
| Memory sync | `haier_agent/memory/sync.py` + `engine/agent.py:155` | Code triggers at stream end; 架构文档 02 says Phase 4 |
| DB migrations | `haier_agent/db/migrations/001_init.sql` | 3 tables: messages, sync_queue, sessions |
| Chat UI | `web/src/modules/Workspace/MiddlePane.tsx` | IME fix already done (line 223) |
| useAgent hook | `web/src/hooks/useAgent.ts` | No reconnection, basic error handling |
| Proxy + JWT | `haier_agent/api/proxy.py` | Has `_try_refresh_jwt` for cloud JWT |
| Dead code | `web/src/constants/skills.ts` | BUSINESS_SKILLS/AGENT_TEAMS — zero imports |
| Shared schemas | `shared/schemas/` | 7 JSON/YAML contracts, no runtime validation |
| Architecture | `架构文档/01-04` + `海尔搜索基金-系统架构设计-终版.md` | 终版 is merged from V1.4+V2.0 |

---

## Sprint 1: Foundation — Testing & Code Hygiene

> Scope: Build test infrastructure, clean dead code, align error formats.
> Estimated tasks: 7 | Parallelizable: Yes (tasks 1-3 independent)

---

### Task 1.1: Set Up Vitest for Frontend

**Files:**
- Create: `web/vitest.config.ts`
- Modify: `web/package.json` (add vitest + @testing-library/react + jsdom)
- Modify: `web/tsconfig.json` (add vitest types)
- Create: `web/src/test-setup.ts`
- Create: `web/src/hooks/__tests__/useAgent.test.ts`

Currently web/ has zero tests and no test framework.

- [ ] **Step 1: Install vitest and testing-library**

```bash
cd web && npm install -D vitest @testing-library/react @testing-library/jest-dom jsdom @testing-library/user-event
```

- [ ] **Step 2: Create vitest config**

Create `web/vitest.config.ts`:

```typescript
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/test-setup.ts',
    include: ['src/**/__tests__/**/*.test.{ts,tsx}'],
  },
  resolve: {
    alias: { '@': '.' },
  },
});
```

- [ ] **Step 3: Create test setup file**

Create `web/src/test-setup.ts`:

```typescript
import '@testing-library/jest-dom/vitest';
```

- [ ] **Step 4: Add test script to package.json**

In `web/package.json`, add to "scripts":

```json
"test": "vitest run",
"test:watch": "vitest"
```

- [ ] **Step 5: Write first smoke test for useAgent reducer**

Create `web/src/hooks/__tests__/useAgent.test.ts`:

```typescript
import { describe, it, expect } from 'vitest';

// Import the reducer and types - we'll need to export them first
// For now, test the public interface via a minimal integration test
describe('useAgent reducer logic', () => {
  it('placeholder - framework works', () => {
    expect(1 + 1).toBe(2);
  });
});
```

- [ ] **Step 6: Run tests to verify framework works**

```bash
cd web && npm test
```

Expected: 1 test passes.

- [ ] **Step 7: Commit**

```bash
git add web/vitest.config.ts web/src/test-setup.ts web/package.json web/package-lock.json web/tsconfig.json web/src/hooks/__tests__/useAgent.test.ts
git commit -m "chore: set up vitest testing framework for frontend"
```

---

### Task 1.2: Add Backend Test Coverage for API Endpoints

**Files:**
- Create: `tests/test_api_health.py`
- Create: `tests/test_api_files.py`
- Create: `tests/test_api_memory.py`
- Create: `tests/conftest.py`

Currently only 38 tests covering chunker, events, session. API endpoints, memory, and skills have zero tests.

- [ ] **Step 1: Create shared test fixtures**

Create `tests/conftest.py`:

```python
import os
import tempfile
import pytest
from unittest.mock import patch

@pytest.fixture
def tmp_data_dir(tmp_path):
    """Provide a temporary data directory for tests."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "projects").mkdir()
    (data_dir / "uploads").mkdir()
    return data_dir

@pytest.fixture
def mock_settings(tmp_data_dir):
    """Provide test-safe AppSettings."""
    from haier_agent.config import AppSettings
    return AppSettings(
        db_path=str(tmp_data_dir / "test.db"),
        chroma_path=str(tmp_data_dir / "chroma"),
        skills_dir=str(tmp_data_dir / "skills"),
        sdk_cwd=str(tmp_data_dir),
        dev=True,
    )
```

- [ ] **Step 2: Write health endpoint test**

Create `tests/test_api_health.py`:

```python
import pytest
from httpx import AsyncClient, ASGITransport
from haier_agent.server.app import create_app

@pytest.mark.asyncio
async def test_health_returns_ok():
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
```

- [ ] **Step 3: Run health test**

```bash
cd haier_agent/.. && python -m pytest tests/test_api_health.py -v
```

Expected: PASS

- [ ] **Step 4: Write file API tests**

Create `tests/test_api_files.py`:

```python
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch
from haier_agent.server.app import create_app

@pytest.fixture
def app(mock_settings):
    with patch("haier_agent.config.get_settings", return_value=mock_settings):
        return create_app()

@pytest.mark.asyncio
async def test_list_files_empty(app, mock_settings):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/agent/files",
            params={"project_id": "test-proj"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["data"] == []

@pytest.mark.asyncio
async def test_list_files_rejects_path_traversal(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/agent/files",
            params={"project_id": "../../../etc"},
        )
    assert resp.status_code in (400, 403)
```

- [ ] **Step 5: Write memory API tests**

Create `tests/test_api_memory.py`:

```python
import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch
from haier_agent.server.app import create_app

@pytest.fixture
def app(mock_settings):
    with patch("haier_agent.config.get_settings", return_value=mock_settings):
        return create_app()

@pytest.mark.asyncio
async def test_get_memory_empty(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/agent/memory")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data["data"], list)

@pytest.mark.asyncio
async def test_put_memory_and_retrieve(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        put_resp = await client.put(
            "/agent/memory",
            json={"key": "test_entity", "value": "test_fact", "category": "general"},
        )
        assert put_resp.status_code == 200

        get_resp = await client.get("/agent/memory")
        items = get_resp.json()["data"]
        assert any(m["key"] == "test_entity" for m in items)
```

- [ ] **Step 6: Run all new tests**

```bash
python -m pytest tests/test_api_health.py tests/test_api_files.py tests/test_api_memory.py -v
```

Expected: All pass.

- [ ] **Step 7: Commit**

```bash
git add tests/conftest.py tests/test_api_health.py tests/test_api_files.py tests/test_api_memory.py
git commit -m "test: add API endpoint tests for health, files, memory"
```

---

### Task 1.3: Remove Dead Code

**Files:**
- Delete: `web/src/constants/skills.ts`
- Delete: `web/src/types/skills.ts` (if only used by constants/skills.ts)
- Modify: any files importing from these (verify none exist)

`BUSINESS_SKILLS` and `AGENT_TEAMS` are defined in `web/src/constants/skills.ts` but imported by zero files.

- [ ] **Step 1: Verify no imports exist**

```bash
cd web && grep -r "constants/skills" src/ && grep -r "types/skills" src/
```

Expected for constants/skills: no matches.
For types/skills: check if SkillsHub or RightPane imports `Skill` or `AgentTeam` types — if so, keep types/skills.ts.

- [ ] **Step 2: Delete dead file(s)**

```bash
rm web/src/constants/skills.ts
# Only delete types/skills.ts if no other file imports from it
```

- [ ] **Step 3: Verify build succeeds**

```bash
cd web && npm run lint
```

Expected: No errors.

- [ ] **Step 4: Commit**

```bash
git add -u web/src/constants/ web/src/types/
git commit -m "chore: remove unused BUSINESS_SKILLS constants (dead code)"
```

---

### Task 1.4: Align Error Responses with Shared Convention

**Files:**
- Modify: `haier_agent/api/chat.py`
- Modify: `haier_agent/api/files.py`
- Modify: `haier_agent/api/memory.py`
- Modify: `haier_agent/api/skills.py`
- Reference: `shared/schemas/error_codes.json`

The shared contract defines error format as `{"code": "AUTH_REQUIRED", "message": "中文消息", "detail": {}}`. Current API routes return inconsistent error formats (some use FastAPI's default HTTPException JSON, some return ad-hoc shapes).

- [ ] **Step 1: Create error response helper**

Create or modify `haier_agent/api/__init__.py` to add:

```python
from fastapi.responses import JSONResponse

def error_response(status: int, code: str, message: str, detail: dict | None = None) -> JSONResponse:
    """Return error in shared convention format (see shared/schemas/error_codes.json)."""
    body = {"code": code, "message": message}
    if detail:
        body["detail"] = detail
    return JSONResponse(status_code=status, content=body)
```

- [ ] **Step 2: Update files.py to use convention errors**

Replace `HTTPException(404, ...)` calls with `error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")` etc. Apply to all error paths in files.py.

- [ ] **Step 3: Update memory.py, skills.py similarly**

Apply the same pattern to all API routers.

- [ ] **Step 4: Update SSE error events in chat.py**

In `chat.py`, the SSE error event already has `{"type": "error", "message": ..., "code": ...}`. Ensure the `code` field uses error codes from `error_codes.json` (e.g., `AGENT_ERROR`, `SESSION_NOT_FOUND`).

- [ ] **Step 5: Run existing tests to verify no regression**

```bash
python -m pytest tests/ -v
```

- [ ] **Step 6: Commit**

```bash
git add haier_agent/api/
git commit -m "fix: align API error responses with shared/schemas/error_codes.json convention"
```

---

### Task 1.5: Enable TypeScript Strict Mode

**Files:**
- Modify: `web/tsconfig.json`
- Modify: various .tsx/.ts files (fix type errors)

Current tsconfig has no `strict: true`, allowing implicit `any` and null-unsafety.

- [ ] **Step 1: Enable strict mode**

In `web/tsconfig.json`, add to `compilerOptions`:

```json
"strict": true
```

- [ ] **Step 2: Run type checker and count errors**

```bash
cd web && npx tsc --noEmit 2>&1 | head -50
```

- [ ] **Step 3: Fix type errors iteratively**

Common fixes:
- Add explicit types where `any` is inferred
- Add null checks for optional values
- Type event handler parameters

- [ ] **Step 4: Verify clean build**

```bash
cd web && npm run lint
```

Expected: 0 errors.

- [ ] **Step 5: Commit**

```bash
git add web/tsconfig.json web/src/
git commit -m "chore: enable TypeScript strict mode and fix type errors"
```

---

### Task 1.6: Resolve Architecture Document Version Conflict

**Files:**
- Modify: `架构文档/` directory — add README or deprecation notices

Three versions exist with different tech stacks:
- `海尔搜索基金-系统架构设计-终版.md` — merged V1.4+V2.0 (the canonical one)
- `01-04` split docs — extracted from 终版 for easier navigation
- Potential older PDFs referencing Electron/MySQL/Milvus/NestJS

The 01-04 docs are consistent with 终版 (same tech stack: pure Python + PG + pgvector). The risk is someone finding an older PDF version.

- [ ] **Step 1: Add a README to 架构文档/**

Create `架构文档/README.md`:

```markdown
# 架构文档说明

## 当前版本
- **权威来源**: `01-整体架构与设计原则.md` ~ `05-后台接口与管理系统实现方案.md`
- 这些文档从 `海尔搜索基金-系统架构设计-终版.md` 拆分而来，内容一致

## 技术栈（终版）
- 客户端: 纯 Python FastAPI + React（无 Electron）
- 服务端: Python FastAPI + PostgreSQL + pgvector
- 推理引擎: Claude Agent SDK

## ⚠️ 已废弃版本
以下技术栈在早期版本中出现过，**已全部废弃**：
- ❌ Electron 壳 + Python sidecar
- ❌ MySQL + Milvus + Redis + MinIO（初期）
- ❌ NestJS 服务端
- ❌ V1.1 PDF 版本

如有疑问，以 `01-05` 系列 .md 文件为准。
```

- [ ] **Step 2: Commit**

```bash
git add 架构文档/README.md
git commit -m "docs: add architecture version clarification to prevent confusion"
```

---

### Task 1.7: Fix MemorySync Trigger vs Architecture Doc Mismatch

**Files:**
- Modify: `haier_agent/engine/agent.py:152-155`
- Reference: `架构文档/02-客户端与推理引擎.md:1034`

**Issue:** Code triggers `_schedule_memory_sync` at stream end (line 155), but architecture doc 02 line 1034 explicitly says "不再在流结束时触发 MemorySyncClient（Phase 4 接入）". This is a spec/code divergence that needs a deliberate decision.

- [ ] **Step 1: Decide with team**

Two options:
- **A) Keep current code**: Memory sync at stream end is useful and working. Update architecture doc to reflect reality.
- **B) Disable and defer**: Comment out the trigger, align with doc's Phase 4 plan.

- [ ] **Step 2: If Option A — update architecture doc**

In `架构文档/02-客户端与推理引擎.md`, line 1034, change:

```markdown
# OLD:
- 不再在流结束时触发 `MemorySyncClient`（Phase 4 接入）

# NEW:
- 流结束时触发 `MemorySyncClient` 进行后台记忆提取与同步（已提前实现，原计划 Phase 4）
```

- [ ] **Step 3: If Option B — disable trigger**

In `haier_agent/engine/agent.py`, comment out lines 152-155:

```python
# Memory sync deferred to Phase 4 per architecture doc
# if self.project_id and self.project_id != "default":
#     full_text = "".join(response_parts)
#     self._schedule_memory_sync(user_message, full_text, self.project_id)
```

- [ ] **Step 4: Commit whichever option**

```bash
git add haier_agent/engine/agent.py 架构文档/02-客户端与推理引擎.md
git commit -m "fix: resolve memory sync trigger mismatch with architecture doc"
```

---

## Sprint 2: Core Resilience — SSE, API Layer, Schema Validation

> Scope: Streaming reliability, unified API handling, shared schema enforcement.
> Estimated tasks: 5 | Dependency: Sprint 1 complete

---

### Task 2.1: Add SSE Heartbeat Keep-Alive

**Files:**
- Modify: `haier_agent/api/chat.py`
- Reference: `haier_agent/utils/streaming.py:36` (`sse_comment` already exists)

`sse_comment()` is implemented but never called. Long inference runs risk SSE connection timeout with no heartbeat.

- [ ] **Step 1: Write test for heartbeat presence**

Create `tests/test_sse_heartbeat.py`:

```python
import pytest
from haier_agent.utils.streaming import sse_comment

def test_sse_comment_format():
    result = sse_comment("keepalive")
    assert result == ": keepalive\n\n"
```

- [ ] **Step 2: Run test**

```bash
python -m pytest tests/test_sse_heartbeat.py -v
```

Expected: PASS

- [ ] **Step 3: Add heartbeat to chat stream**

In `haier_agent/api/chat.py`, modify the `event_stream()` generator to emit periodic heartbeats:

```python
import asyncio
from ..utils.streaming import sse_encode, sse_comment

async def event_stream():
    engine = AgentEngine(settings=settings, ...)
    heartbeat_interval = 15  # seconds

    async def heartbeat_gen():
        while True:
            await asyncio.sleep(heartbeat_interval)
            yield sse_comment("keepalive")

    try:
        async for event in engine.run(user_message=body.message, ...):
            yield sse_encode(event)
        yield sse_encode({"type": "done"})
    except Exception as exc:
        yield sse_encode({"type": "error", "message": str(exc), "code": "AGENT_ERROR"})
```

Note: The exact implementation depends on whether you want interleaved heartbeats (requires `asyncio.Queue` merging two generators) or simpler post-event heartbeats. The simpler approach: track last-event time and inject comment if gap > 15s.

- [ ] **Step 4: Commit**

```bash
git add haier_agent/api/chat.py tests/test_sse_heartbeat.py
git commit -m "feat: add SSE keepalive heartbeat using existing sse_comment utility"
```

---

### Task 2.2: SSE Reconnection in useAgent

**Files:**
- Modify: `web/src/hooks/useAgent.ts`

Currently `useAgent.ts` has no retry logic — a failed SSE stream simply sets error state and stops.

- [ ] **Step 1: Add reconnection logic to send()**

In `useAgent.ts`, wrap the fetch call with retry logic:

```typescript
const MAX_RETRIES = 2;
const RETRY_DELAY_MS = 1000;

// Inside send():
let attempt = 0;
while (attempt <= MAX_RETRIES) {
  try {
    const resp = await postChat(text, opts, abortRef.current.signal);
    if (!resp.ok) {
      if (resp.status >= 500 && attempt < MAX_RETRIES) {
        attempt++;
        await new Promise(r => setTimeout(r, RETRY_DELAY_MS * attempt));
        continue;
      }
      throw new Error(`HTTP ${resp.status}`);
    }
    // ... existing stream processing ...
    break; // success, exit retry loop
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    if (attempt >= MAX_RETRIES) throw err;
    attempt++;
    await new Promise(r => setTimeout(r, RETRY_DELAY_MS * attempt));
  }
}
```

- [ ] **Step 2: Add connection status indicator**

Add to the reducer state:

```typescript
interface AgentState {
  // ... existing fields
  connectionStatus: 'connected' | 'reconnecting' | 'disconnected';
}
```

Dispatch `RECONNECTING` action before retry, `CONNECTED` on success.

- [ ] **Step 3: Verify build**

```bash
cd web && npm run lint
```

- [ ] **Step 4: Commit**

```bash
git add web/src/hooks/useAgent.ts
git commit -m "feat: add SSE retry logic with exponential backoff in useAgent"
```

---

### Task 2.3: Unified API Interceptor for Frontend

**Files:**
- Create: `web/src/lib/fetch-client.ts`
- Modify: `web/src/lib/api.ts`
- Modify: `web/src/lib/cloud-api.ts`

Currently each fetch call has independent try/catch. No unified 401 handling, no timeout, no request deduplication.

- [ ] **Step 1: Create fetch client wrapper**

Create `web/src/lib/fetch-client.ts`:

```typescript
const DEFAULT_TIMEOUT_MS = 30_000;

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

export async function apiFetch(
  input: RequestInfo,
  init?: RequestInit & { timeoutMs?: number },
): Promise<Response> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, ...fetchInit } = init ?? {};

  const controller = new AbortController();
  const existingSignal = fetchInit.signal;

  // Combine caller abort + timeout
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  if (existingSignal) {
    existingSignal.addEventListener('abort', () => controller.abort());
  }

  try {
    const resp = await fetch(input, { ...fetchInit, signal: controller.signal });

    if (resp.status === 401) {
      // Emit auth-expired event for AuthContext to handle
      window.dispatchEvent(new CustomEvent('auth:expired'));
    }

    return resp;
  } finally {
    clearTimeout(timeoutId);
  }
}
```

- [ ] **Step 2: Migrate api.ts to use apiFetch**

Replace raw `fetch()` calls in `web/src/lib/api.ts` with `apiFetch()`. Exception: `postChat` keeps its own AbortController for streaming.

- [ ] **Step 3: Migrate cloud-api.ts to use apiFetch**

Replace raw `fetch()` calls in `web/src/lib/cloud-api.ts` with `apiFetch()`.

- [ ] **Step 4: Listen for auth:expired in AuthContext**

In `web/src/contexts/AuthContext.tsx`, add:

```typescript
useEffect(() => {
  const handler = () => logout();
  window.addEventListener('auth:expired', handler);
  return () => window.removeEventListener('auth:expired', handler);
}, [logout]);
```

- [ ] **Step 5: Verify build + existing functionality**

```bash
cd web && npm run lint
```

- [ ] **Step 6: Commit**

```bash
git add web/src/lib/fetch-client.ts web/src/lib/api.ts web/src/lib/cloud-api.ts web/src/contexts/AuthContext.tsx
git commit -m "feat: add unified API fetch client with timeout and 401 handling"
```

---

### Task 2.4: Shared Schema Runtime Validation

**Files:**
- Create: `haier_agent/utils/schema_validator.py`
- Create: `tests/test_schema_validator.py`
- Reference: `shared/schemas/agent_event.schema.json`
- Reference: `shared/schemas/error_codes.json`

The shared/ directory defines JSON schemas but neither Python nor TypeScript validate against them at runtime. Schema drift is undetected.

- [ ] **Step 1: Create validation utility**

Create `haier_agent/utils/schema_validator.py`:

```python
"""Validate outgoing events against shared JSON schemas (dev mode only)."""
import json
from pathlib import Path
from functools import lru_cache

_SCHEMAS_DIR = Path(__file__).resolve().parents[2] / "shared" / "schemas"

@lru_cache(maxsize=8)
def _load_schema(name: str) -> dict:
    path = _SCHEMAS_DIR / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))

def validate_sse_event(event: dict) -> list[str]:
    """Quick structural check against agent_event.schema.json.
    Returns list of error strings. Empty = valid.
    Only runs in dev mode for performance."""
    errors = []
    schema = _load_schema("agent_event.schema.json")
    if not schema:
        return errors

    event_type = event.get("type")
    valid_types = {d["const"] for d in schema.get("oneOf", []) if "properties" in d for d in [d["properties"].get("type", {})] if "const" in d}

    # Fallback: just check type field exists
    if not event_type:
        errors.append("Missing 'type' field in SSE event")

    return errors
```

- [ ] **Step 2: Wire validation in dev mode**

In `haier_agent/api/chat.py`, add dev-mode validation:

```python
if settings.dev:
    from ..utils.schema_validator import validate_sse_event
    errors = validate_sse_event(event)
    if errors:
        logger.warning("sse_schema_violation", errors=errors, event_type=event.get("type"))
```

- [ ] **Step 3: Write test**

Create `tests/test_schema_validator.py`:

```python
from haier_agent.utils.schema_validator import validate_sse_event

def test_valid_text_event():
    errors = validate_sse_event({"type": "text", "text": "hello"})
    assert errors == []

def test_missing_type():
    errors = validate_sse_event({"content": "no type"})
    assert len(errors) > 0
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_schema_validator.py -v
```

- [ ] **Step 5: Commit**

```bash
git add haier_agent/utils/schema_validator.py haier_agent/api/chat.py tests/test_schema_validator.py
git commit -m "feat: add dev-mode SSE event schema validation against shared contracts"
```

---

### Task 2.5: Local Token Security Improvement

**Files:**
- Modify: `haier_agent/server/security.py`

Local Bearer token is generated once at startup and never rotates. Distinguished from cloud JWT which already has `_try_refresh_jwt` in proxy.py.

- [ ] **Step 1: Add token TTL and rotation**

In `haier_agent/server/security.py`, add token expiration:

```python
import time
import secrets

_TOKEN_TTL = 3600 * 24  # 24 hours
_token: str = ""
_token_created: float = 0.0

def generate_local_token() -> str:
    global _token, _token_created
    _token = secrets.token_urlsafe(32)
    _token_created = time.time()
    return _token

def verify_local_token(token: str) -> bool:
    if time.time() - _token_created > _TOKEN_TTL:
        return False
    return secrets.compare_digest(token, _token)
```

- [ ] **Step 2: Add token refresh endpoint**

Add to `haier_agent/api/auth.py` or a new route:

```python
@router.post("/agent/token/refresh")
async def refresh_local_token():
    new_token = generate_local_token()
    return {"token": new_token}
```

Note: This requires the frontend to detect 401 and request a new token. The `apiFetch` wrapper from Task 2.3 handles this.

- [ ] **Step 3: Commit**

```bash
git add haier_agent/server/security.py haier_agent/api/auth.py
git commit -m "feat: add local token TTL rotation (24h expiry)"
```

---

## Sprint 3: Feature Completion

> Scope: Wire up mock modules to real backends, complete external skills, packaging.
> Estimated tasks: 6 | Dependency: Sprint 2 complete

---

### Task 3.1: External Skill Registration & Discovery

**Files:**
- Modify: `haier_agent/skills/registry.py`
- Modify: `haier_agent/skills/executor.py` (already wired to `call_external_skill`)
- Create: `haier_agent/skills/external_config.py`
- Create: `tests/test_external_skills.py`

The code path is wired (`executor.py:11` imports `call_external_skill`, `_run_external` calls it), but no external skills can be registered because there's no configuration mechanism.

- [ ] **Step 1: Add external skill config**

Create `haier_agent/skills/external_config.py`:

```python
"""Configuration for external (HTTP) skill endpoints."""
from pathlib import Path
import json

def load_external_skills(skills_dir: Path) -> list[dict]:
    """Load external skill manifests from skills_dir/external/*.json"""
    ext_dir = skills_dir / "external"
    if not ext_dir.exists():
        return []
    manifests = []
    for f in ext_dir.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            if data.get("type") == "external" and data.get("url"):
                manifests.append(data)
        except (json.JSONDecodeError, KeyError):
            continue
    return manifests
```

- [ ] **Step 2: Wire into SkillRegistry.scan()**

In `haier_agent/skills/registry.py`, add loading of external skills during `scan()`:

```python
from .external_config import load_external_skills

# In scan():
for manifest in load_external_skills(self._skills_dir):
    self._skills[manifest["name"]] = manifest
```

- [ ] **Step 3: Write test**

Create `tests/test_external_skills.py`:

```python
import json
import pytest
from pathlib import Path
from haier_agent.skills.external_config import load_external_skills

def test_loads_external_skill(tmp_path):
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()
    manifest = {
        "name": "test_api_skill",
        "version": "1.0.0",
        "type": "external",
        "description": "Test HTTP skill",
        "url": "https://example.com/api/skill",
        "input_schema": {"type": "object"},
    }
    (ext_dir / "test.json").write_text(json.dumps(manifest))
    skills = load_external_skills(tmp_path)
    assert len(skills) == 1
    assert skills[0]["name"] == "test_api_skill"

def test_ignores_non_external(tmp_path):
    ext_dir = tmp_path / "external"
    ext_dir.mkdir()
    manifest = {"name": "internal_skill", "type": "internal", "version": "1.0.0"}
    (ext_dir / "test.json").write_text(json.dumps(manifest))
    skills = load_external_skills(tmp_path)
    assert len(skills) == 0
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_external_skills.py -v
```

- [ ] **Step 5: Commit**

```bash
git add haier_agent/skills/external_config.py haier_agent/skills/registry.py tests/test_external_skills.py
git commit -m "feat: add external skill registration via JSON config files"
```

---

### Task 3.2: Mermaid Diagram Generation Tool

**Files:**
- Modify: `haier_agent/engine/tools.py`
- Create: `tests/test_mermaid_tool.py`

`events.py` already parses mermaid artifacts, but no tool generates them. Add a `generate_diagram` tool alongside `generate_chart`.

- [ ] **Step 1: Add generate_diagram tool**

In `haier_agent/engine/tools.py`, add a new tool function:

```python
@server.tool()
async def generate_diagram(diagram_type: str, definition: str, title: str = "") -> str:
    """生成 Mermaid 图表。

    Args:
        diagram_type: 图表类型 (flowchart, sequenceDiagram, classDiagram, stateDiagram, erDiagram, gantt, pie, mindmap)
        definition: Mermaid DSL 定义内容
        title: 图表标题（可选）
    """
    return json.dumps({
        "__artifact__": True,
        "artifact_type": "mermaid",
        "data": {
            "definition": definition,
            "title": title,
            "diagram_type": diagram_type,
        },
    })
```

- [ ] **Step 2: Write test**

Create `tests/test_mermaid_tool.py`:

```python
import json
import pytest

@pytest.mark.asyncio
async def test_generate_diagram():
    from haier_agent.engine.tools import generate_diagram
    result = await generate_diagram(
        diagram_type="flowchart",
        definition="graph TD; A-->B; B-->C;",
        title="Test Flow",
    )
    data = json.loads(result)
    assert data["__artifact__"] is True
    assert data["artifact_type"] == "mermaid"
    assert data["data"]["diagram_type"] == "flowchart"
```

- [ ] **Step 3: Run test**

```bash
python -m pytest tests/test_mermaid_tool.py -v
```

- [ ] **Step 4: Commit**

```bash
git add haier_agent/engine/tools.py tests/test_mermaid_tool.py
git commit -m "feat: add generate_diagram tool for Mermaid artifact creation"
```

---

### Task 3.3: SkillsHub Builder — Wire Step 1 Form State

**Files:**
- Modify: `web/src/modules/SkillsHub/SkillsHub.tsx`

BuilderView Step 1 has form inputs but no value/onChange bindings — data doesn't flow anywhere.

- [ ] **Step 1: Add form state to BuilderView**

In SkillsHub.tsx, add state management to the BuilderView component:

```typescript
const [builderForm, setBuilderForm] = useState({
  name: '',
  version: '1.0.0',
  description: '',
  type: 'internal' as 'internal' | 'external',
  category: 'utility',
  timeout: 30,
  memory: 256,
});

const updateField = (field: string, value: string | number) => {
  setBuilderForm(prev => ({ ...prev, [field]: value }));
};
```

Wire each Input/Select/Textarea with `value={builderForm.fieldName}` and `onChange`.

- [ ] **Step 2: Validate against skill.schema.json patterns**

Add client-side validation for the name field pattern `^[a-z][a-z0-9_]{1,63}$` and version semver format.

- [ ] **Step 3: Verify build**

```bash
cd web && npm run lint
```

- [ ] **Step 4: Commit**

```bash
git add web/src/modules/SkillsHub/SkillsHub.tsx
git commit -m "feat: wire SkillsHub builder form state and validation"
```

---

### Task 3.4: PyInstaller Packaging Script

**Files:**
- Create: `haier_agent/packaging/build.py`
- Create: `haier_agent/packaging/haier-agent.spec`
- Modify: `pyproject.toml` (add PyInstaller to optional deps)

Architecture doc specifies < 300MB target for packaged executable.

- [ ] **Step 1: Add PyInstaller optional dependency**

In `pyproject.toml`, add to optional dependencies:

```toml
[project.optional-dependencies]
packaging = ["pyinstaller>=6.0"]
```

- [ ] **Step 2: Create spec file**

Create `haier_agent/packaging/haier-agent.spec`:

```python
# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

block_cipher = None
root = Path(SPECPATH).parent.parent

a = Analysis(
    [str(root / 'haier_agent' / 'main.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / 'shared'), 'shared'),
        (str(root / 'haier_agent' / 'db' / 'migrations'), 'haier_agent/db/migrations'),
    ],
    hiddenimports=[
        'haier_agent',
        'uvicorn.logging',
        'uvicorn.protocols.http.auto',
        'chromadb',
        'sentence_transformers',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'scipy'],
    cipher=block_cipher,
)

pyz = PYZ(a.pure, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='haier-agent',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
)
```

- [ ] **Step 3: Create build script**

Create `haier_agent/packaging/build.py`:

```python
"""Build script for PyInstaller packaging."""
import subprocess
import sys
from pathlib import Path

def main():
    spec = Path(__file__).parent / "haier-agent.spec"
    cmd = [sys.executable, "-m", "PyInstaller", str(spec), "--clean", "--noconfirm"]
    print(f"Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Commit**

```bash
git add haier_agent/packaging/ pyproject.toml
git commit -m "feat: add PyInstaller packaging configuration (target < 300MB)"
```

---

### Task 3.5: AgentEngine Connection Pooling Prep

**Files:**
- Modify: `haier_agent/engine/agent.py`

Currently `run()` creates a new `ClaudeSDKClient` + `connect()`/`disconnect()` per request. Architecture doc 02 plans per-session long connections in Phase 2. This task prepares the groundwork.

- [ ] **Step 1: Extract client lifecycle to a factory**

Create `haier_agent/engine/client_pool.py`:

```python
"""ClaudeSDKClient lifecycle management.

Phase 1: per-request create/destroy (current behavior, extracted).
Phase 2: per-session pool with TTL and reuse.
"""
from contextlib import asynccontextmanager
from claude_code_sdk import ClaudeSDKClient, ClaudeCodeOptions

@asynccontextmanager
async def get_client(options: ClaudeCodeOptions):
    """Acquire a ClaudeSDKClient. Currently creates fresh per request."""
    client = ClaudeSDKClient(options=options)
    try:
        await client.connect()
        yield client
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass
```

- [ ] **Step 2: Refactor agent.py to use the factory**

Replace the inline `client = ClaudeSDKClient(...)` + try/finally in `agent.py` with:

```python
from .client_pool import get_client

async with get_client(options) as client:
    _active_clients[correlation_id] = client
    # ... existing stream processing ...
```

- [ ] **Step 3: Run existing tests**

```bash
python -m pytest tests/ -v
```

- [ ] **Step 4: Commit**

```bash
git add haier_agent/engine/client_pool.py haier_agent/engine/agent.py
git commit -m "refactor: extract ClaudeSDKClient lifecycle to client_pool module (Phase 2 prep)"
```

---

### Task 3.6: Database Migration Strategy

**Files:**
- Create: `haier_agent/db/migrator.py`
- Modify: `haier_agent/db/sqlite.py`

Only `001_init.sql` exists. As features evolve, need a proper migration runner that tracks applied migrations and runs new ones.

- [ ] **Step 1: Verify current migration logic**

Read `haier_agent/db/sqlite.py` to see how migrations are currently applied.

- [ ] **Step 2: Ensure migration runner supports sequential numbering**

The current runner should already scan `migrations/` and run `.sql` files in order, tracking applied ones in `_migrations` table. Verify this works for `002_*.sql` and beyond.

- [ ] **Step 3: Create a second migration as proof**

Create `haier_agent/db/migrations/002_add_session_model.sql`:

```sql
-- Add model column to sessions for tracking which model was used
ALTER TABLE sessions ADD COLUMN model TEXT DEFAULT '';
```

- [ ] **Step 4: Test migration runs**

```bash
python -c "
from haier_agent.db.sqlite import SQLiteDB
from haier_agent.config import get_settings
db = SQLiteDB(get_settings().db_path)
db.run_migrations()
print('Migrations OK')
"
```

- [ ] **Step 5: Commit**

```bash
git add haier_agent/db/migrations/002_add_session_model.sql
git commit -m "chore: add session model column migration and verify migration runner"
```

---

## Sprint 4: UX Polish & Accessibility

> Scope: Responsive layout, keyboard shortcuts, accessibility, remaining UX bugs.
> Estimated tasks: 6 | Dependency: Sprint 1-2 complete

---

### Task 4.1: Responsive Workspace Layout

**Files:**
- Modify: `web/src/modules/Workspace/Workspace.tsx`
- Modify: `web/src/modules/Workspace/LeftPane.tsx`
- Modify: `web/src/modules/Workspace/RightPane.tsx`

Workspace uses fixed `w-80`/`w-96` panels. SkillsHub/Workflow have some `md:`/`lg:` breakpoints, but the main three-pane layout is completely unresponsive.

- [ ] **Step 1: Make side panels collapsible on small screens**

In `Workspace.tsx`, change panel wrappers:

```tsx
{/* Left pane: hidden on small screens, shown on lg+ */}
{showLeft && (
  <div className="hidden lg:block w-80 border-r border-zinc-800 shrink-0">
    <LeftPane ... />
  </div>
)}

{/* Right pane: hidden on small screens, shown on xl+ */}
{showRight && (
  <div className="hidden xl:block w-96 border-l border-zinc-800 shrink-0">
    <RightPane ... />
  </div>
)}
```

- [ ] **Step 2: Add mobile toggle buttons**

Add toggle buttons visible only on small screens:

```tsx
<div className="lg:hidden flex items-center gap-2 p-2 border-b border-zinc-800">
  <button onClick={() => setShowLeft(!showLeft)} className="p-2 rounded-lg hover:bg-zinc-800">
    <PanelLeftOpen className="w-4 h-4" />
  </button>
  <button onClick={() => setShowRight(!showRight)} className="p-2 rounded-lg hover:bg-zinc-800">
    <PanelRightOpen className="w-4 h-4" />
  </button>
</div>
```

- [ ] **Step 3: Mobile overlay for side panels**

On small screens, show panels as overlays instead of fixed-width columns:

```tsx
{/* Mobile overlay */}
{showLeft && (
  <div className="lg:hidden fixed inset-0 z-40">
    <div className="absolute inset-0 bg-black/50" onClick={() => setShowLeft(false)} />
    <div className="absolute left-0 top-0 bottom-0 w-80 bg-zinc-950 border-r border-zinc-800">
      <LeftPane ... />
    </div>
  </div>
)}
```

- [ ] **Step 4: Verify build**

```bash
cd web && npm run lint
```

- [ ] **Step 5: Commit**

```bash
git add web/src/modules/Workspace/Workspace.tsx
git commit -m "feat: add responsive layout with mobile panel overlays"
```

---

### Task 4.2: Global Keyboard Shortcuts

**Files:**
- Create: `web/src/hooks/useKeyboardShortcuts.ts`
- Modify: `web/src/modules/Workspace/Workspace.tsx`

Currently only Enter to send, Escape to close dropdown, and IME handling exist. Missing: Ctrl+N (new chat), Ctrl+/ (toggle left panel), Ctrl+. (toggle right panel).

- [ ] **Step 1: Create keyboard shortcut hook**

Create `web/src/hooks/useKeyboardShortcuts.ts`:

```typescript
import { useEffect } from 'react';

interface ShortcutMap {
  [key: string]: () => void;
}

export function useKeyboardShortcuts(shortcuts: ShortcutMap) {
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      // Build key combo string
      const parts: string[] = [];
      if (e.ctrlKey || e.metaKey) parts.push('ctrl');
      if (e.shiftKey) parts.push('shift');
      if (e.altKey) parts.push('alt');
      parts.push(e.key.toLowerCase());
      const combo = parts.join('+');

      const action = shortcuts[combo];
      if (action) {
        e.preventDefault();
        action();
      }
    };

    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [shortcuts]);
}
```

- [ ] **Step 2: Wire shortcuts in Workspace**

In `Workspace.tsx`:

```typescript
import { useKeyboardShortcuts } from '../../hooks/useKeyboardShortcuts';

// Inside Workspace component:
const shortcuts = useMemo(() => ({
  'ctrl+n': () => { agent.clear(); },
  'ctrl+/': () => setShowLeft(prev => !prev),
  'ctrl+.': () => setShowRight(prev => !prev),
}), [agent]);

useKeyboardShortcuts(shortcuts);
```

- [ ] **Step 3: Commit**

```bash
git add web/src/hooks/useKeyboardShortcuts.ts web/src/modules/Workspace/Workspace.tsx
git commit -m "feat: add global keyboard shortcuts (Ctrl+N, Ctrl+/, Ctrl+.)"
```

---

### Task 4.3: Business-Layer Accessibility

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx`
- Modify: `web/src/modules/Workspace/LeftPane.tsx`
- Modify: `web/src/components/Sidebar.tsx`

shadcn/ui components already have ARIA attributes. Business-layer components (chat bubbles, file list, sidebar nav) need ARIA labels and roles.

- [ ] **Step 1: Add ARIA to chat interface**

In `MiddlePane.tsx`:

```tsx
// Message list
<div role="log" aria-label="对话消息" aria-live="polite">
  {messages.map(...)}
</div>

// Input area
<textarea
  aria-label="输入消息"
  placeholder="输入消息..."
  ...
/>

// Send button
<button aria-label="发送消息" ...>
```

- [ ] **Step 2: Add ARIA to file list**

In `LeftPane.tsx`:

```tsx
<div role="list" aria-label="文件列表">
  {filtered.map(f => (
    <div role="listitem" key={f.path} ...>
```

- [ ] **Step 3: Add ARIA to sidebar navigation**

In `Sidebar.tsx`:

```tsx
<nav aria-label="主导航">
  {navItems.map(item => (
    <button
      aria-current={active === item.id ? 'page' : undefined}
      aria-label={item.label}
      ...
    >
```

- [ ] **Step 4: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx web/src/modules/Workspace/LeftPane.tsx web/src/components/Sidebar.tsx
git commit -m "feat: add ARIA labels and roles to business-layer components"
```

---

### Task 4.4: File Upload Progress

**Files:**
- Modify: `web/src/lib/api.ts`
- Modify: `web/src/modules/Workspace/LeftPane.tsx`

Large file uploads (up to 100MB) show no progress. Replace fetch with XMLHttpRequest for upload progress tracking.

- [ ] **Step 1: Add upload with progress to api.ts**

```typescript
export function uploadFileWithProgress(
  projectId: string,
  file: File,
  onProgress: (pct: number) => void,
): Promise<{ name: string; path: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${baseUrl()}/agent/files/upload`);
    xhr.setRequestHeader('Authorization', `Bearer ${getToken()}`);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText).data);
      } else {
        reject(new Error(`Upload failed: ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error('Upload failed'));

    const form = new FormData();
    form.append('file', file);
    form.append('project_id', projectId);
    xhr.send(form);
  });
}
```

- [ ] **Step 2: Add progress bar in LeftPane**

In `LeftPane.tsx`, add upload progress state and display:

```tsx
const [uploadProgress, setUploadProgress] = useState<number | null>(null);

// In upload handler:
setUploadProgress(0);
await uploadFileWithProgress(projectId, file, (pct) => setUploadProgress(pct));
setUploadProgress(null);

// In JSX:
{uploadProgress !== null && (
  <div className="px-4 py-2">
    <div className="h-1.5 rounded-full bg-zinc-800 overflow-hidden">
      <div className="h-full bg-indigo-500 transition-all duration-300" style={{ width: `${uploadProgress}%` }} />
    </div>
    <span className="text-xs text-zinc-500 mt-1">{uploadProgress}%</span>
  </div>
)}
```

- [ ] **Step 3: Commit**

```bash
git add web/src/lib/api.ts web/src/modules/Workspace/LeftPane.tsx
git commit -m "feat: add file upload progress bar"
```

---

### Task 4.5: Offline / Network Status Indicator

**Files:**
- Create: `web/src/hooks/useNetworkStatus.ts`
- Modify: `web/src/modules/Workspace/MiddlePane.tsx`

No feedback when cloud API is unreachable or network is down.

- [ ] **Step 1: Create network status hook**

Create `web/src/hooks/useNetworkStatus.ts`:

```typescript
import { useState, useEffect } from 'react';

export function useNetworkStatus() {
  const [online, setOnline] = useState(navigator.onLine);

  useEffect(() => {
    const handleOnline = () => setOnline(true);
    const handleOffline = () => setOnline(false);
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  return online;
}
```

- [ ] **Step 2: Show offline banner in MiddlePane**

```tsx
const online = useNetworkStatus();

// Above the chat area:
{!online && (
  <div className="px-4 py-2 bg-amber-500/10 border-b border-amber-500/20 text-amber-400 text-xs flex items-center gap-2">
    <WifiOff className="w-3.5 h-3.5" />
    网络连接断开 — 部分功能不可用
  </div>
)}
```

- [ ] **Step 3: Commit**

```bash
git add web/src/hooks/useNetworkStatus.ts web/src/modules/Workspace/MiddlePane.tsx
git commit -m "feat: add offline network status indicator"
```

---

### Task 4.6: Light Theme Contrast Audit

**Files:**
- Modify: `web/src/index.css`

4 dark themes + 1 light theme exist. The light theme needs contrast verification.

- [ ] **Step 1: Review light theme CSS variables**

In `web/src/index.css`, find the `[data-theme="light"]` block and verify:
- Text on background: ratio ≥ 4.5:1 (WCAG AA)
- Interactive elements: ratio ≥ 3:1
- Borders visible against backgrounds

- [ ] **Step 2: Fix insufficient contrast**

Common fixes:
- Darken text colors (zinc-600 → zinc-700)
- Increase border opacity
- Darken placeholder text

- [ ] **Step 3: Commit**

```bash
git add web/src/index.css
git commit -m "fix: improve light theme contrast ratios for WCAG AA compliance"
```

---

## Sprint 5: Module Completion & Long-Term Prep

> Scope: Wire Workflow/DataVFS/Console to real data, WebSocket prep, sandbox evolution.
> Estimated tasks: 5 | Dependency: Sprint 1-3 complete

---

### Task 5.1: Workflow Module — Define Backend API Contract

**Files:**
- Create: `web/src/modules/Workflow/types.ts`
- Modify: `web/src/modules/Workflow/Workflow.tsx`

Currently 100% mock. Before wiring to a backend, define the TypeScript interfaces and replace fake data with API calls that gracefully fall back to empty states.

- [ ] **Step 1: Define workflow types**

Create `web/src/modules/Workflow/types.ts`:

```typescript
export interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  category: string;
  steps: WorkflowStep[];
  created_at: string;
}

export interface WorkflowStep {
  id: string;
  name: string;
  type: 'agent' | 'tool' | 'human_review';
  config: Record<string, unknown>;
}

export interface WorkflowExecution {
  id: string;
  workflow_id: string;
  status: 'running' | 'completed' | 'failed' | 'paused';
  current_step: string;
  started_at: string;
  results: Record<string, unknown>[];
}
```

- [ ] **Step 2: Replace hardcoded data with API-ready pattern**

In Workflow.tsx, replace hardcoded workflow array with:

```typescript
const [workflows, setWorkflows] = useState<WorkflowDefinition[]>([]);
const [loading, setLoading] = useState(true);

useEffect(() => {
  // TODO: Replace with actual API call when backend is ready
  // For now, show empty state
  setLoading(false);
}, []);
```

- [ ] **Step 3: Add empty state**

```tsx
{!loading && workflows.length === 0 && (
  <div className="text-center py-16 text-zinc-500">
    <Workflow className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
    <p className="text-lg">工作流功能开发中</p>
    <p className="text-sm mt-1">敬请期待</p>
  </div>
)}
```

- [ ] **Step 4: Commit**

```bash
git add web/src/modules/Workflow/
git commit -m "refactor: replace Workflow mock data with typed API-ready pattern"
```

---

### Task 5.2: Console Module — Health API Integration

**Files:**
- Modify: `web/src/modules/Console/Console.tsx`
- Modify: `web/src/lib/api.ts`

Console shows fake KPIs. Wire it to the real `/health` endpoint and expose useful local metrics.

- [ ] **Step 1: Extend health endpoint with metrics**

In `haier_agent/api/health.py`, enrich the response:

```python
import psutil
import time

_start_time = time.time()

@router.get("/health")
async def health():
    return {
        "status": "ok",
        "uptime_seconds": int(time.time() - _start_time),
        "memory_mb": round(psutil.Process().memory_info().rss / 1024 / 1024, 1),
        "cpu_percent": psutil.cpu_percent(interval=0.1),
    }
```

- [ ] **Step 2: Add health API to frontend**

In `web/src/lib/api.ts`:

```typescript
export async function getHealth(): Promise<{
  status: string;
  uptime_seconds: number;
  memory_mb: number;
  cpu_percent: number;
}> {
  const resp = await apiFetch(`${baseUrl()}/health`);
  return resp.json();
}
```

- [ ] **Step 3: Wire Console to real health data**

In Console.tsx, replace mock KPI values with polling from `/health`:

```typescript
const [health, setHealth] = useState<HealthData | null>(null);

useEffect(() => {
  const poll = async () => {
    try {
      const data = await getHealth();
      setHealth(data);
    } catch { /* ignore */ }
  };
  poll();
  const interval = setInterval(poll, 10_000);
  return () => clearInterval(interval);
}, []);
```

- [ ] **Step 4: Commit**

```bash
git add haier_agent/api/health.py web/src/lib/api.ts web/src/modules/Console/Console.tsx
git commit -m "feat: wire Console to real health metrics from agent"
```

---

### Task 5.3: DataVFS — Wire Memory Tab to Real Vector Store

**Files:**
- Modify: `web/src/modules/DataVFS/DataVFS.tsx`

The Cortex tab shows a static SVG graph. Wire it to the real memory API to show actual stored memories.

- [ ] **Step 1: Replace static graph with memory list**

In the CortexTab component, replace SVG hardcoded nodes with:

```typescript
const [memories, setMemories] = useState<MemoryItem[]>([]);

useEffect(() => {
  getMemory()
    .then(data => setMemories(data))
    .catch(() => setMemories([]));
}, []);
```

Render as a searchable list/grid of entity-fact cards instead of a fake graph:

```tsx
{memories.map(m => (
  <div key={m.key} className="p-3 rounded-lg bg-zinc-900 border border-zinc-800">
    <span className="text-indigo-400 font-medium">{m.key}</span>
    <p className="text-zinc-400 text-sm mt-1">{m.value}</p>
    <span className="text-xs text-zinc-600">{m.category}</span>
  </div>
))}
```

- [ ] **Step 2: Wire Wiki tab create button**

Add a form dialog for creating new wiki/memory entries using the `putMemory` API.

- [ ] **Step 3: Commit**

```bash
git add web/src/modules/DataVFS/DataVFS.tsx
git commit -m "feat: wire DataVFS Cortex and Wiki tabs to real memory API"
```

---

### Task 5.4: Placeholder HTML for Production

**Files:**
- Modify: `haier_agent/server/app.py`

When React build is missing (static/ empty), the fallback HTML is minimal and confusing in production.

- [ ] **Step 1: Improve fallback HTML**

In `app.py`, update the fallback response:

```python
FALLBACK_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><title>Haier Agent</title>
<style>body{font-family:system-ui;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#09090b;color:#a1a1aa;margin:0}
.box{text-align:center;padding:2rem}.status{color:#22c55e;font-size:0.875rem;margin-top:1rem}</style></head>
<body><div class="box"><h1 style="color:#e4e4e7">Haier Agent</h1>
<p>API 服务运行中，前端尚未构建。</p>
<p class="status">✓ /health OK · /docs API 文档</p>
<p style="font-size:0.75rem;margin-top:2rem">运行 <code style="background:#27272a;padding:2px 6px;border-radius:4px">cd web && npm run build</code> 构建前端</p>
</div></body></html>"""
```

- [ ] **Step 2: Commit**

```bash
git add haier_agent/server/app.py
git commit -m "fix: improve fallback HTML when frontend is not built"
```

---

### Task 5.5: WebSocket Push Channel Prep (Phase 2)

**Files:**
- Create: `haier_agent/server/ws.py`
- Modify: `haier_agent/api/router.py`

Architecture doc 01 plans Phase 2 WebSocket channel for announcements/force-logout (replacing config polling). This task creates the skeleton.

- [ ] **Step 1: Create WebSocket endpoint skeleton**

Create `haier_agent/server/ws.py`:

```python
"""WebSocket push channel for real-time notifications.

Phase 1: Stub endpoint that accepts connections and sends heartbeats.
Phase 2: Integrate with Redis Pub/Sub for announcements, force-logout, skill-update events.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import json

router = APIRouter()

_connections: set[WebSocket] = set()

@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _connections.add(ws)
    try:
        while True:
            # Heartbeat every 30s
            await asyncio.sleep(30)
            await ws.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        pass
    finally:
        _connections.discard(ws)

async def broadcast(event: dict):
    """Broadcast event to all connected clients."""
    text = json.dumps(event)
    for ws in list(_connections):
        try:
            await ws.send_text(text)
        except Exception:
            _connections.discard(ws)
```

- [ ] **Step 2: Register in router**

In `haier_agent/api/router.py`:

```python
from ..server.ws import router as ws_router
# Add: app.include_router(ws_router)
```

- [ ] **Step 3: Commit**

```bash
git add haier_agent/server/ws.py haier_agent/api/router.py
git commit -m "feat: add WebSocket push channel skeleton (Phase 2 prep)"
```

---

## Sprint Summary

| Sprint | Focus | Tasks | Key Deliverables |
|--------|-------|-------|-----------------|
| **1** | Foundation | 7 | Vitest setup, backend tests, dead code cleanup, error alignment, strict TS, arch doc fix, memory sync decision |
| **2** | Resilience | 5 | SSE heartbeat, SSE reconnect, unified API client, schema validation, token rotation |
| **3** | Features | 6 | External skills, mermaid tool, builder form, PyInstaller, connection pool prep, migration strategy |
| **4** | UX Polish | 6 | Responsive layout, keyboard shortcuts, ARIA, upload progress, offline indicator, light theme |
| **5** | Module Completion | 5 | Workflow types, Console health, DataVFS wiring, fallback HTML, WebSocket prep |

**Total: 29 tasks across 5 sprints**

### Parallelization Notes

- **Sprint 1**: Tasks 1.1, 1.2, 1.3 are fully independent (run in parallel)
- **Sprint 1**: Tasks 1.4, 1.5 are independent of each other
- **Sprint 2**: Tasks 2.1, 2.2, 2.4 can run in parallel
- **Sprint 3**: Tasks 3.1, 3.2, 3.3 are independent
- **Sprint 4**: All 6 tasks are independent (max parallelism)
- **Sprint 5**: All 5 tasks are independent (max parallelism)

### Decision Points

| Decision | Task | Options | Impact |
|----------|------|---------|--------|
| Memory sync timing | 1.7 | Keep code (update doc) vs disable (match doc) | Affects user experience and cloud sync behavior |
| Connection pooling | 3.5 | Phase 2 full pool vs Phase 1 factory extract | Affects inference latency at scale |
| Workflow backend | 5.1 | Wait for 乙 API vs build local stub | Determines when Workflow module becomes real |

---

Plan complete and saved to `docs/superpowers/plans/2026-03-26-client-roadmap-v2.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach? Also, which sprint do you want to start with?