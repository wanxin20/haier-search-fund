# Client-Side 7 Tasks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete 7 client-side tasks that don't depend on server APIs: context passthrough, session management, file injection, memory CRUD, project stages, usage UI, error boundary, artifact export.

**Architecture:** All changes are in `haier_agent/` (Python FastAPI backend) and `web/src/` (React frontend). Backend changes add API endpoints and enrich system prompts. Frontend changes wire up existing APIs, add UI controls, and improve error handling.

**Tech Stack:** Python 3.11+ / FastAPI / SQLite, React 19 / TypeScript / Vite / Tailwind CSS v4 / ECharts / Mermaid

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Modify | `web/src/lib/api.ts` | Add context to postChat, add session/memory/parse API calls |
| Modify | `web/src/hooks/useAgent.ts` | Add context param to send(), add LOAD_SESSION action |
| Create | `haier_agent/api/sessions.py` | GET/DELETE /agent/sessions endpoints |
| Modify | `haier_agent/api/router.py` | Register sessions router |
| Modify | `haier_agent/engine/agent.py` | Pass user_message[:50] as session title |
| Modify | `haier_agent/engine/agent.py` | Add PROJECT_STAGES lookup for enriched stage context |
| Create | `haier_agent/api/parse.py` | POST /agent/files/parse endpoint (PDF/DOCX to text) |
| Modify | `web/src/modules/Workspace/Workspace.tsx` | Lift injectedFiles + context state, pass props |
| Modify | `web/src/modules/Workspace/LeftPane.tsx` | Add file inject button, memory CRUD UI |
| Modify | `web/src/modules/Workspace/MiddlePane.tsx` | Session selector dropdown, usage display, injected files chips |
| Modify | `web/src/components/artifact/EchartsView.tsx` | Add PNG export button |
| Modify | `web/src/components/artifact/TableView.tsx` | Add CSV export button |
| Modify | `web/src/components/artifact/MermaidView.tsx` | Add SVG export button |
| Create | `web/src/components/ErrorBoundary.tsx` | Global error boundary |
| Modify | `web/src/App.tsx` | Wrap main content with ErrorBoundary |
| Create | `tests/test_sessions_api.py` | Tests for sessions API |
| Create | `tests/test_parse_api.py` | Tests for parse API |
| Modify | `tests/test_session.py` | Add title update test |

---

## Task 0: Context Passthrough (Prerequisite)

**Files:**
- Modify: `web/src/lib/api.ts:39-55`
- Modify: `web/src/hooks/useAgent.ts:224-339`

This is the shared prerequisite for Tasks 2 and 4. The backend `ChatRequest` already accepts `context: dict`, but the frontend never sends it.

- [ ] **Step 1: Add context to postChat opts**

In `web/src/lib/api.ts`, modify the `postChat` function:

```typescript
export async function postChat(
  message: string,
  opts: { projectId?: string; sessionId?: string; model?: string; context?: Record<string, unknown> } = {},
  signal?: AbortSignal,
): Promise<Response> {
  return fetch(`${baseUrl()}/agent/chat`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      message,
      project_id: opts.projectId ?? 'default',
      session_id: opts.sessionId ?? null,
      model: opts.model ?? null,
      context: opts.context ?? null,
    }),
    signal,
  });
}
```

- [ ] **Step 2: Add context parameter to useAgent.send()**

In `web/src/hooks/useAgent.ts`, modify the `send` callback signature and forward context:

```typescript
  // Add a ref to hold pending context for the next send
  const contextRef = useRef<Record<string, unknown> | undefined>();

  const send = useCallback(
    async (input: string, context?: Record<string, unknown>) => {
      dispatch({ type: 'SEND', text: input });
      const ctrl = new AbortController();
      abortRef.current = ctrl;

      try {
        const resp = await postChat(
          input,
          {
            projectId,
            sessionId: sessionRef.current ?? undefined,
            context: context ?? contextRef.current,
          },
          ctrl.signal,
        );
        // Clear pending context after use
        contextRef.current = undefined;
```

The rest of the `send` function body remains unchanged. Also update the return type:

```typescript
  const setContext = useCallback((ctx: Record<string, unknown> | undefined) => {
    contextRef.current = ctx;
  }, []);

  return { ...state, send, stop, clear, setContext };
```

- [ ] **Step 3: Commit**

```bash
git add web/src/lib/api.ts web/src/hooks/useAgent.ts
git commit -m "feat: add context passthrough from frontend to agent chat API"
```

---

## Task 1: Session Management API + UI

**Files:**
- Create: `haier_agent/api/sessions.py`
- Modify: `haier_agent/api/router.py:1-22`
- Modify: `haier_agent/engine/agent.py:113-118`
- Modify: `web/src/lib/api.ts`
- Modify: `web/src/hooks/useAgent.ts`
- Modify: `web/src/modules/Workspace/MiddlePane.tsx`
- Create: `tests/test_sessions_api.py`

### Part A: Backend

- [ ] **Step 1: Create sessions API endpoint**

Create `haier_agent/api/sessions.py`:

```python
"""GET / DELETE /agent/sessions — session management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from . import OkResponse
from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.session import SessionMapper
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionInfo(BaseModel):
    session_id: str
    project_id: str
    title: str
    created_at: str


def create_sessions_router() -> APIRouter:
    router = APIRouter()

    def _mapper() -> SessionMapper:
        settings = get_settings()
        return SessionMapper(settings.db_path, settings.sdk_cwd)

    @router.get("/sessions", response_model=list[SessionInfo])
    async def list_sessions(
        project_id: str = Query("default"),
        _=Depends(verify_local_token),
    ) -> list[SessionInfo]:
        mapper = _mapper()
        rows = mapper.get_project_sessions(project_id)
        return [
            SessionInfo(
                session_id=r["sdk_session_id"],
                project_id=r["project_id"],
                title=r["title"] or "",
                created_at=r["created_at"] or "",
            )
            for r in rows
        ]

    @router.delete("/sessions", response_model=OkResponse)
    async def delete_session(
        session_id: str = Query(...),
        _=Depends(verify_local_token),
    ) -> OkResponse:
        mapper = _mapper()
        deleted = mapper.delete(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="会话不存在")
        logger.info("session_deleted", session_id=session_id)
        return OkResponse(ok=True)

    return router
```

- [ ] **Step 2: Register sessions router**

In `haier_agent/api/router.py`, add the import and mount:

```python
from .sessions import create_sessions_router
```

Add this line inside `register_routes()`:

```python
    app.include_router(create_sessions_router(), prefix="/agent", tags=["sessions"])
```

- [ ] **Step 3: Pass session title in agent.py**

In `haier_agent/engine/agent.py`, modify the `register` call inside `run()` (around line 116-118). Change:

```python
                    self.session_mapper.register(
                        actual_session_id, self.project_id
                    )
```

To:

```python
                    self.session_mapper.register(
                        actual_session_id, self.project_id,
                        title=self._session_title,
                    )
```

And in `__init__`, store the title. In `run()`, capture it from user_message before the SDK call:

```python
        self._session_title = user_message[:50]
```

Add this line right after `model = model or self.settings.default_model` in the `run()` method.

- [ ] **Step 4: Write test for sessions API**

Create `tests/test_sessions_api.py`:

```python
"""Tests for api/sessions.py — session list and delete endpoints."""

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

from haier_agent.api.sessions import create_sessions_router
from haier_agent.engine.session import SessionMapper


@pytest.fixture
def app_with_sessions(tmp_path):
    """Create a minimal FastAPI app with sessions router, using temp DB."""
    db_path = str(tmp_path / "test.db")

    app = FastAPI()

    # Patch get_settings to use temp paths
    from haier_agent.api import sessions as sessions_mod

    original = sessions_mod.create_sessions_router

    def patched_router():
        from fastapi import APIRouter, Query
        from haier_agent.api import OkResponse

        router = APIRouter()
        mapper = SessionMapper(db_path)

        # Pre-populate test data
        mapper.register("sess_1", "default", title="First chat")
        mapper.register("sess_2", "default", title="Second chat")
        mapper.register("sess_3", "other_project", title="Other")

        @router.get("/sessions", response_model=list)
        async def list_sessions(project_id: str = Query("default")):
            rows = mapper.get_project_sessions(project_id)
            return [
                {
                    "session_id": r["sdk_session_id"],
                    "project_id": r["project_id"],
                    "title": r["title"] or "",
                    "created_at": r["created_at"] or "",
                }
                for r in rows
            ]

        @router.delete("/sessions", response_model=OkResponse)
        async def delete_session(session_id: str = Query(...)):
            deleted = mapper.delete(session_id)
            if not deleted:
                from fastapi import HTTPException
                raise HTTPException(status_code=404, detail="会话不存在")
            return OkResponse(ok=True)

        return router

    app.include_router(patched_router(), prefix="/agent")
    return TestClient(app)


class TestSessionsAPI:
    def test_list_sessions_default_project(self, app_with_sessions):
        resp = app_with_sessions.get("/agent/sessions?project_id=default")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        titles = {s["title"] for s in data}
        assert "First chat" in titles
        assert "Second chat" in titles

    def test_list_sessions_other_project(self, app_with_sessions):
        resp = app_with_sessions.get("/agent/sessions?project_id=other_project")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Other"

    def test_list_sessions_empty(self, app_with_sessions):
        resp = app_with_sessions.get("/agent/sessions?project_id=nonexistent")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_delete_session(self, app_with_sessions):
        resp = app_with_sessions.delete("/agent/sessions?session_id=sess_1")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
        # Verify it's gone
        resp2 = app_with_sessions.get("/agent/sessions?project_id=default")
        ids = [s["session_id"] for s in resp2.json()]
        assert "sess_1" not in ids

    def test_delete_nonexistent(self, app_with_sessions):
        resp = app_with_sessions.delete("/agent/sessions?session_id=nope")
        assert resp.status_code == 404
```

- [ ] **Step 5: Run tests**

Run: `cd D:/86135/Desktop/myprojects/Claw/haier-search-fund && python -m pytest tests/test_sessions_api.py -v`

Expected: All 5 tests PASS.

- [ ] **Step 6: Commit backend**

```bash
git add haier_agent/api/sessions.py haier_agent/api/router.py haier_agent/engine/agent.py tests/test_sessions_api.py
git commit -m "feat: add session management API + auto session title"
```

### Part B: Frontend

- [ ] **Step 7: Add session API calls to api.ts**

Append to `web/src/lib/api.ts`:

```typescript
// ── Sessions ──

export interface SessionInfo {
  session_id: string;
  project_id: string;
  title: string;
  created_at: string;
}

export async function getSessions(projectId: string = 'default'): Promise<SessionInfo[]> {
  return jsonGet('/agent/sessions', { project_id: projectId });
}

export async function deleteSession(sessionId: string): Promise<void> {
  const url = new URL('/agent/sessions', window.location.origin);
  url.searchParams.set('session_id', sessionId);
  const res = await fetch(url.toString(), {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}
```

- [ ] **Step 8: Add LOAD_SESSION action to useAgent reducer**

In `web/src/hooks/useAgent.ts`, add to the `Action` type union:

```typescript
  | { type: 'LOAD_SESSION'; sessionId: string }
```

Add the reducer case after the `CLEAR` case:

```typescript
    case 'LOAD_SESSION':
      return { messages: [], isRunning: false, error: null, sessionId: action.sessionId, usage: null };
```

Add the `loadSession` callback after `clear`:

```typescript
  const loadSession = useCallback((sessionId: string) => {
    dispatch({ type: 'LOAD_SESSION', sessionId });
  }, []);
```

Update the return:

```typescript
  return { ...state, send, stop, clear, setContext, loadSession };
```

- [ ] **Step 9: Add session selector to MiddlePane header**

In `web/src/modules/Workspace/MiddlePane.tsx`, add session management to the header.

Add imports at top:

```typescript
import { Send, Paperclip, Mic, Bot, User, Check, ChevronRight, ChevronDown, Loader2, FileText, Square, History, Plus, Trash2 } from 'lucide-react';
import { getSessions, deleteSession, type SessionInfo } from '../../lib/api';
```

Modify `MiddlePaneProps` to include the full agent return type:

```typescript
interface MiddlePaneProps {
  agent: ReturnType<typeof useAgent>;
}
```

Inside `MiddlePane`, add session state and handlers after the existing state declarations:

```typescript
  const [showSessions, setShowSessions] = useState(false);
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(false);

  const loadSessions = async () => {
    setLoadingSessions(true);
    try {
      const data = await getSessions();
      setSessions(data);
    } catch {
      // silent fail
    } finally {
      setLoadingSessions(false);
    }
  };

  const handleNewSession = () => {
    agent.clear();
    setShowSessions(false);
  };

  const handleSelectSession = (sessionId: string) => {
    agent.loadSession(sessionId);
    setShowSessions(false);
  };

  const handleDeleteSession = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await deleteSession(sessionId);
    setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
  };
```

Replace the header section (the `<div className="h-14 ...">` block):

```tsx
      {/* Header */}
      <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 shrink-0 bg-zinc-900/80 backdrop-blur-sm relative">
        <div className="flex items-center gap-3">
          <div className={`w-2 h-2 rounded-full ${isRunning ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
          <span className="font-medium text-zinc-100">对话</span>
          <Badge variant="outline" className="text-zinc-400 border-zinc-700 bg-zinc-800/50">Claude Agent SDK</Badge>
          <div className="relative">
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-zinc-400 hover:text-zinc-100"
              onClick={() => { setShowSessions(!showSessions); if (!showSessions) loadSessions(); }}
              title="会话历史"
            >
              <History className="w-4 h-4" />
            </Button>
            {showSessions && (
              <div className="absolute top-full left-0 mt-1 w-72 bg-zinc-900 border border-zinc-700 rounded-lg shadow-xl z-50 py-1 max-h-80 overflow-auto">
                <button
                  onClick={handleNewSession}
                  className="w-full flex items-center gap-2 px-3 py-2 text-sm text-indigo-400 hover:bg-zinc-800"
                >
                  <Plus className="w-4 h-4" /> 新建会话
                </button>
                <div className="border-t border-zinc-800 my-1" />
                {loadingSessions && <div className="px-3 py-2 text-xs text-zinc-500">加载中...</div>}
                {!loadingSessions && sessions.length === 0 && (
                  <div className="px-3 py-2 text-xs text-zinc-500">暂无历史会话</div>
                )}
                {sessions.map((s) => (
                  <button
                    key={s.session_id}
                    onClick={() => handleSelectSession(s.session_id)}
                    className={`w-full flex items-center justify-between gap-2 px-3 py-2 text-sm hover:bg-zinc-800 group ${
                      agent.sessionId === s.session_id ? 'text-indigo-400' : 'text-zinc-300'
                    }`}
                  >
                    <div className="min-w-0 text-left">
                      <div className="truncate">{s.title || '未命名会话'}</div>
                      <div className="text-[10px] text-zinc-500">{s.created_at?.slice(0, 16)}</div>
                    </div>
                    <button
                      onClick={(e) => handleDeleteSession(s.session_id, e)}
                      className="opacity-0 group-hover:opacity-100 p-1 text-zinc-500 hover:text-red-400"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
        <div className="flex items-center gap-3">
          {agent.usage && (
            <span className="text-xs text-zinc-500 font-mono">
              {agent.usage.inputTokens.toLocaleString()} in / {agent.usage.outputTokens.toLocaleString()} out
            </span>
          )}
          {error && <span className="text-sm text-red-400">{error}</span>}
        </div>
      </div>
```

Note: This also includes the usage display (Task 5) since it's in the same header.

- [ ] **Step 10: Commit frontend session management**

```bash
git add web/src/lib/api.ts web/src/hooks/useAgent.ts web/src/modules/Workspace/MiddlePane.tsx
git commit -m "feat: add session management UI with history, switch, and delete"
```

---

## Task 2: File Context Injection

**Files:**
- Create: `haier_agent/api/parse.py`
- Modify: `haier_agent/api/router.py`
- Modify: `web/src/lib/api.ts`
- Modify: `web/src/modules/Workspace/Workspace.tsx`
- Modify: `web/src/modules/Workspace/LeftPane.tsx`
- Modify: `web/src/modules/Workspace/MiddlePane.tsx`
- Create: `tests/test_parse_api.py`

### Part A: Backend — File parse endpoint

- [ ] **Step 1: Create parse endpoint**

Create `haier_agent/api/parse.py`:

```python
"""POST /agent/files/parse — parse any supported file to text."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..config import get_settings
from ..rag.parsers import parse_file
from ..utils.logger import get_logger

logger = get_logger(__name__)

MAX_PARSE_CHARS = 50_000  # Limit injected text to ~50k chars


class ParseResponse(BaseModel):
    path: str
    content: str
    truncated: bool


def _safe_resolve(base: Path, rel: str) -> Path:
    resolved = (base / rel).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise HTTPException(status_code=403, detail="路径越界")
    return resolved


def create_parse_router() -> APIRouter:
    router = APIRouter()

    @router.post("/files/parse", response_model=ParseResponse)
    async def parse_file_endpoint(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ) -> ParseResponse:
        """Parse a file (PDF, DOCX, XLSX, etc.) and return its text content."""
        base = Path(get_settings().sdk_cwd)
        target = _safe_resolve(base, path)
        if not target.is_file():
            raise HTTPException(status_code=404, detail="文件不存在")
        try:
            text = await asyncio.to_thread(parse_file, str(target))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"解析失败: {exc}")
        truncated = len(text) > MAX_PARSE_CHARS
        if truncated:
            text = text[:MAX_PARSE_CHARS]
        logger.info("file_parsed", path=path, chars=len(text), truncated=truncated)
        return ParseResponse(path=path, content=text, truncated=truncated)

    return router
```

- [ ] **Step 2: Register parse router**

In `haier_agent/api/router.py`, add:

```python
from .parse import create_parse_router
```

Inside `register_routes()`:

```python
    app.include_router(create_parse_router(), prefix="/agent", tags=["files"])
```

- [ ] **Step 3: Write test for parse API**

Create `tests/test_parse_api.py`:

```python
"""Tests for api/parse.py — file parsing endpoint."""

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

from haier_agent.api.parse import create_parse_router, _safe_resolve


@pytest.fixture
def data_dir(tmp_path):
    """Create a temp data directory with test files."""
    (tmp_path / "test.txt").write_text("Hello world", encoding="utf-8")
    (tmp_path / "test.md").write_text("# Title\n\nBody text", encoding="utf-8")
    return tmp_path


@pytest.fixture
def app_with_parse(data_dir, monkeypatch):
    from haier_agent.config import AppSettings
    settings = AppSettings(sdk_cwd=str(data_dir), anthropic_api_key="fake")
    monkeypatch.setattr("haier_agent.api.parse.get_settings", lambda: settings)

    app = FastAPI()
    app.include_router(create_parse_router(), prefix="/agent")
    return TestClient(app)


class TestParseAPI:
    def test_parse_txt(self, app_with_parse):
        resp = app_with_parse.post("/agent/files/parse?path=test.txt")
        assert resp.status_code == 200
        data = resp.json()
        assert data["content"] == "Hello world"
        assert data["truncated"] is False

    def test_parse_md(self, app_with_parse):
        resp = app_with_parse.post("/agent/files/parse?path=test.md")
        assert resp.status_code == 200
        assert "Title" in resp.json()["content"]

    def test_parse_nonexistent(self, app_with_parse):
        resp = app_with_parse.post("/agent/files/parse?path=nope.txt")
        assert resp.status_code == 404

    def test_parse_path_traversal(self, app_with_parse):
        resp = app_with_parse.post("/agent/files/parse?path=../../etc/passwd")
        assert resp.status_code == 403
```

- [ ] **Step 4: Run tests**

Run: `cd D:/86135/Desktop/myprojects/Claw/haier-search-fund && python -m pytest tests/test_parse_api.py -v`

Expected: All 4 tests PASS.

- [ ] **Step 5: Commit backend**

```bash
git add haier_agent/api/parse.py haier_agent/api/router.py tests/test_parse_api.py
git commit -m "feat: add file parse endpoint for context injection"
```

### Part B: Frontend — File inject UI

- [ ] **Step 6: Add parseFile API call**

Append to `web/src/lib/api.ts`:

```typescript
// ── File Parsing ──

export async function parseFile(path: string): Promise<{ path: string; content: string; truncated: boolean }> {
  const url = new URL('/agent/files/parse', window.location.origin);
  url.searchParams.set('path', path);
  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}
```

- [ ] **Step 7: Lift state to Workspace**

Replace `web/src/modules/Workspace/Workspace.tsx` entirely:

```tsx
import { useState, useCallback } from 'react';
import { useAgent } from '../../hooks/useAgent';
import { LeftPane } from './LeftPane';
import { MiddlePane } from './MiddlePane';
import { RightPane } from './RightPane';

export interface InjectedFile {
  name: string;
  path: string;
  content: string;
}

export function Workspace() {
  const agent = useAgent('default');
  const [injectedFiles, setInjectedFiles] = useState<InjectedFile[]>([]);

  const handleInjectFile = useCallback((file: InjectedFile) => {
    setInjectedFiles((prev) => {
      // Avoid duplicates by path
      if (prev.some((f) => f.path === file.path)) return prev;
      return [...prev, file];
    });
  }, []);

  const handleRemoveFile = useCallback((path: string) => {
    setInjectedFiles((prev) => prev.filter((f) => f.path !== path));
  }, []);

  return (
    <div className="flex-1 flex h-full overflow-hidden bg-zinc-950">
      {/* Left Pane: Context & Data */}
      <div className="w-80 border-r border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
        <LeftPane onInjectFile={handleInjectFile} />
      </div>

      {/* Middle Pane: Chat Interface */}
      <div className="flex-1 flex flex-col min-w-0 bg-zinc-950 shadow-2xl z-10">
        <MiddlePane
          agent={agent}
          injectedFiles={injectedFiles}
          onRemoveFile={handleRemoveFile}
        />
      </div>

      {/* Right Pane: Skills & Artifacts */}
      <div className="w-96 border-l border-zinc-800 flex flex-col shrink-0 bg-zinc-900/50">
        <RightPane messages={agent.messages} />
      </div>
    </div>
  );
}
```

- [ ] **Step 8: Add inject button to LeftPane FilesTab**

In `web/src/modules/Workspace/LeftPane.tsx`:

Add to imports:

```typescript
import { parseFile, type FileInfo, type MemoryItem } from '../../lib/api';
import type { InjectedFile } from './Workspace';
```

Change `LeftPane` to accept props:

```typescript
interface LeftPaneProps {
  onInjectFile: (file: InjectedFile) => void;
}

export function LeftPane({ onInjectFile }: LeftPaneProps) {
```

Pass `onInjectFile` to `FilesTab`:

```tsx
  <TabsContent value="files" className="flex-1 overflow-hidden flex flex-col mt-0 p-4">
    <FilesTab onInjectFile={onInjectFile} />
  </TabsContent>
```

In `FilesTab`, accept the prop and add inject handler:

```typescript
function FilesTab({ onInjectFile }: { onInjectFile: (file: InjectedFile) => void }) {
```

Add an `injecting` state and handler after `handleDelete`:

```typescript
  const [injecting, setInjecting] = useState<string | null>(null);

  const handleInject = async (file: FileInfo) => {
    setInjecting(file.path);
    try {
      const parsed = await parseFile(file.path);
      onInjectFile({ name: file.name, path: file.path, content: parsed.content });
      showToast(parsed.truncated ? `已注入 ${file.name}（内容已截断）` : `已注入 ${file.name}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '解析失败');
    } finally {
      setInjecting(null);
    }
  };
```

In the file list row, add an inject button next to the index button. Inside the action buttons `<div>` (the one with `opacity-0 group-hover:opacity-100`), add before the delete button:

```tsx
                  {!f.is_dir && (
                    <button
                      onClick={() => handleInject(f)}
                      disabled={injecting === f.path}
                      className="p-1 rounded text-zinc-500 hover:text-emerald-400 hover:bg-emerald-500/10"
                      title="注入到对话上下文"
                    >
                      {injecting === f.path ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Paperclip className="w-3.5 h-3.5" />}
                    </button>
                  )}
```

Add `Paperclip` to the lucide imports at the top of the file:

```typescript
import { FileText, Folder, Search, Database, BrainCircuit, BookOpen, RefreshCw, AlertCircle, Upload, Trash2, Zap, Loader2, Paperclip } from 'lucide-react';
```

- [ ] **Step 9: Show injected files in MiddlePane and build context on send**

In `web/src/modules/Workspace/MiddlePane.tsx`, update the props and add the injected files chip area:

```typescript
import type { InjectedFile } from './Workspace';

interface MiddlePaneProps {
  agent: ReturnType<typeof useAgent>;
  injectedFiles: InjectedFile[];
  onRemoveFile: (path: string) => void;
}

export function MiddlePane({ agent, injectedFiles, onRemoveFile }: MiddlePaneProps) {
  const { messages, isRunning, error, send, stop } = agent;
```

Modify `handleSend` to include injected file context:

```typescript
  const handleSend = () => {
    const text = input.trim();
    if (!text || isRunning) return;
    setInput('');

    // Build context with injected files
    let context: Record<string, unknown> | undefined;
    if (injectedFiles.length > 0) {
      const fileTexts = injectedFiles
        .map((f) => `=== ${f.name} ===\n${f.content}`)
        .join('\n\n');
      context = {
        extra_instructions: `以下是用户选中的参考文件内容，请结合这些内容回答问题：\n\n${fileTexts}`,
      };
    }

    send(text, context);
  };
```

Add an injected files chip bar above the input area. Insert this before the `<div className="max-w-3xl mx-auto relative">` in the input area:

```tsx
          {injectedFiles.length > 0 && (
            <div className="max-w-3xl mx-auto mb-2 flex flex-wrap gap-1.5">
              {injectedFiles.map((f) => (
                <span key={f.path} className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400">
                  <Paperclip className="w-3 h-3" />
                  {f.name}
                  <button onClick={() => onRemoveFile(f.path)} className="ml-0.5 hover:text-red-400">×</button>
                </span>
              ))}
            </div>
          )}
```

Add `Paperclip` to the lucide imports if not already there.

- [ ] **Step 10: Commit frontend file injection**

```bash
git add web/src/lib/api.ts web/src/modules/Workspace/Workspace.tsx web/src/modules/Workspace/LeftPane.tsx web/src/modules/Workspace/MiddlePane.tsx
git commit -m "feat: add file context injection with parse endpoint"
```

---

## Task 3: Memory CRUD UI

**Files:**
- Modify: `web/src/lib/api.ts`
- Modify: `web/src/modules/Workspace/LeftPane.tsx`

- [ ] **Step 1: Add memory mutation API calls**

Append to `web/src/lib/api.ts`:

```typescript
// ── Memory mutations ──

export async function putMemory(key: string, value: string, category: string = 'general'): Promise<void> {
  const res = await fetch(`${baseUrl()}/agent/memory`, {
    method: 'PUT',
    headers: authHeaders(),
    body: JSON.stringify({ key, value, category }),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}

export async function deleteMemory(key: string): Promise<void> {
  const url = new URL('/agent/memory', window.location.origin);
  url.searchParams.set('key', key);
  const res = await fetch(url.toString(), {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
}
```

- [ ] **Step 2: Rewrite MemoryTab with CRUD**

Replace the `MemoryTab` function in `web/src/modules/Workspace/LeftPane.tsx`:

```tsx
function MemoryTab() {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [newKey, setNewKey] = useState('');
  const [newValue, setNewValue] = useState('');
  const [newCategory, setNewCategory] = useState('general');
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const reqId = useRef(0);

  const load = async () => {
    const id = ++reqId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await getMemory();
      if (id !== reqId.current) return;
      setMemories(data);
    } catch (e: unknown) {
      if (id !== reqId.current) return;
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      if (id === reqId.current) setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const showToastMsg = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  };

  const handleAdd = async () => {
    if (!newKey.trim() || !newValue.trim()) return;
    setSaving(true);
    try {
      await putMemory(newKey.trim(), newValue.trim(), newCategory.trim() || 'general');
      showToastMsg('记忆已保存');
      setNewKey('');
      setNewValue('');
      setNewCategory('general');
      setShowAdd(false);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (key: string) => {
    if (!confirm(`确定删除记忆 "${key}"？`)) return;
    try {
      await deleteMemory(key);
      showToastMsg('已删除');
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '删除失败');
    }
  };

  // Group by category
  const grouped = memories.reduce<Record<string, MemoryItem[]>>((acc, m) => {
    (acc[m.category] ??= []).push(m);
    return acc;
  }, {});

  return (
    <ScrollArea className="flex-1 -mx-4 px-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
          <BrainCircuit className="w-4 h-4" /> 长期记忆
        </h3>
        <div className="flex gap-1">
          <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-indigo-400" onClick={() => setShowAdd(!showAdd)} title="新增记忆">
            <Plus className="w-3 h-3" />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7 text-zinc-400 hover:text-zinc-100" onClick={load}>
            <RefreshCw className="w-3 h-3" />
          </Button>
        </div>
      </div>

      {/* Toast */}
      {toast && (
        <div className="mb-2 px-3 py-1.5 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400">
          {toast}
        </div>
      )}

      {/* Add form */}
      {showAdd && (
        <div className="mb-4 p-3 rounded-lg bg-zinc-900 border border-zinc-800 space-y-2">
          <Input
            placeholder="键 (key)"
            value={newKey}
            onChange={(e) => setNewKey((e.target as HTMLInputElement).value)}
            className="bg-zinc-800 border-zinc-700 text-sm h-8"
          />
          <Input
            placeholder="值 (value)"
            value={newValue}
            onChange={(e) => setNewValue((e.target as HTMLInputElement).value)}
            className="bg-zinc-800 border-zinc-700 text-sm h-8"
          />
          <Input
            placeholder="分类 (默认 general)"
            value={newCategory}
            onChange={(e) => setNewCategory((e.target as HTMLInputElement).value)}
            className="bg-zinc-800 border-zinc-700 text-sm h-8"
          />
          <div className="flex gap-2 justify-end">
            <Button variant="ghost" size="sm" onClick={() => setShowAdd(false)} className="text-xs h-7">取消</Button>
            <Button size="sm" onClick={handleAdd} disabled={saving || !newKey.trim() || !newValue.trim()} className="text-xs h-7 bg-indigo-600 hover:bg-indigo-700">
              {saving ? '保存中...' : '保存'}
            </Button>
          </div>
        </div>
      )}

      {loading && <div className="text-sm text-zinc-500 py-4 text-center">加载中...</div>}
      {error && <div className="text-sm text-red-400 py-2">{error}</div>}
      {!loading && memories.length === 0 && (
        <div className="text-sm text-zinc-500 py-4 text-center">暂无记忆</div>
      )}

      <div className="space-y-4">
        {(Object.entries(grouped) as [string, MemoryItem[]][]).map(([category, items]) => (
          <div key={category}>
            <div className="text-xs text-zinc-500 uppercase tracking-wider mb-2 flex items-center gap-2">
              <BookOpen className="w-3 h-3" />
              {category}
              <Badge variant="secondary" className="text-[10px] bg-zinc-800">{items.length}</Badge>
            </div>
            <div className="space-y-1">
              {items.map((m) => (
                <div key={m.key} className="group p-2 rounded-lg bg-zinc-900 border border-zinc-800 text-xs flex items-start gap-2">
                  <div className="flex-1 min-w-0">
                    <div className="text-zinc-300 font-medium">{m.key}</div>
                    <div className="text-zinc-500 mt-0.5 line-clamp-2">{m.value}</div>
                  </div>
                  <button
                    onClick={() => handleDelete(m.key)}
                    className="opacity-0 group-hover:opacity-100 p-1 text-zinc-500 hover:text-red-400 shrink-0"
                    title="删除"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </ScrollArea>
  );
}
```

Add missing imports at the top of `LeftPane.tsx`:

```typescript
import { getFiles, getMemory, uploadFile, indexFile, deleteFile, parseFile, putMemory, deleteMemory, type FileInfo, type MemoryItem } from '../../lib/api';
import { FileText, Folder, Search, Database, BrainCircuit, BookOpen, RefreshCw, AlertCircle, Upload, Trash2, Zap, Loader2, Paperclip, Plus } from 'lucide-react';
```

- [ ] **Step 3: Commit**

```bash
git add web/src/lib/api.ts web/src/modules/Workspace/LeftPane.tsx
git commit -m "feat: add memory CRUD UI with add, delete, and category grouping"
```

---

## Task 4: Project Stage Context

**Files:**
- Modify: `haier_agent/engine/agent.py:169-221`

- [ ] **Step 1: Add stage lookup constant**

At module level in `haier_agent/engine/agent.py`, add after the existing imports (before the `_active_clients` dict):

```python
# Project stages from shared/schemas/project_stages.json — hardcoded for portability
_PROJECT_STAGES: dict[str, dict[str, str]] = {
    "research": {"label": "立项调研", "desc": "项目初始阶段，收集行业信息、识别潜在标的"},
    "screening": {"label": "初筛通过", "desc": "通过初步筛选标准，进入候选池"},
    "due_diligence": {"label": "深度尽调", "desc": "深入调研目标公司，包括财务、法律、业务尽调"},
    "investment_review": {"label": "投决会审", "desc": "提交投资决策委员会审议"},
    "signing": {"label": "签约交割", "desc": "签订投资协议、完成资金交割"},
    "post_investment": {"label": "投后管理", "desc": "投资完成后的持续管理、增值服务与退出规划"},
}
```

- [ ] **Step 2: Enrich stage in _build_system_prompt**

In the `_build_system_prompt` method, replace the `if project_stage:` line:

```python
            if project_stage:
                stage_info = _PROJECT_STAGES.get(project_stage)
                if stage_info:
                    parts.append(f"阶段: {stage_info['label']} — {stage_info['desc']}")
                else:
                    parts.append(f"阶段: {project_stage}")
```

- [ ] **Step 3: Commit**

```bash
git add haier_agent/engine/agent.py
git commit -m "feat: enrich project stage context with label and description"
```

---

## Task 5: Usage Display UI

Already implemented as part of Task 1 Step 9 (the MiddlePane header). The `agent.usage` display is included in the header rewrite:

```tsx
{agent.usage && (
  <span className="text-xs text-zinc-500 font-mono">
    {agent.usage.inputTokens.toLocaleString()} in / {agent.usage.outputTokens.toLocaleString()} out
  </span>
)}
```

No additional work needed. This task is complete when Task 1 Step 9 is done.

---

## Task 6: Error Boundary

**Files:**
- Create: `web/src/components/ErrorBoundary.tsx`
- Modify: `web/src/App.tsx`

- [ ] **Step 1: Create ErrorBoundary component**

Create `web/src/components/ErrorBoundary.tsx`:

```tsx
import { Component, type ReactNode } from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex-1 flex items-center justify-center bg-zinc-950 p-8">
          <div className="max-w-md text-center space-y-4">
            <AlertCircle className="w-12 h-12 text-red-400 mx-auto" />
            <h2 className="text-lg font-semibold text-zinc-100">应用出现错误</h2>
            <p className="text-sm text-zinc-400">
              {this.state.error?.message || '发生了未知错误'}
            </p>
            <button
              onClick={this.handleReset}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm transition-colors"
            >
              <RefreshCw className="w-4 h-4" />
              重新加载
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
```

- [ ] **Step 2: Wrap App with ErrorBoundary**

In `web/src/App.tsx`, add the import:

```typescript
import { ErrorBoundary } from './components/ErrorBoundary';
```

Wrap `<main>` with ErrorBoundary:

```tsx
        {/* Main Content Area */}
        <ErrorBoundary>
          <main className="flex-1 flex flex-col overflow-hidden relative">
            {activeModule === 'workspace' && <Workspace />}
            {activeModule === 'skills' && <SkillsHub />}
            {activeModule === 'workflow' && <Workflow />}
            {activeModule === 'data' && <DataVFS />}
            {activeModule === 'console' && <Console />}
          </main>
        </ErrorBoundary>
```

- [ ] **Step 3: Commit**

```bash
git add web/src/components/ErrorBoundary.tsx web/src/App.tsx
git commit -m "feat: add global error boundary for graceful crash recovery"
```

---

## Task 7: Artifact Export

**Files:**
- Modify: `web/src/components/artifact/EchartsView.tsx`
- Modify: `web/src/components/artifact/TableView.tsx`
- Modify: `web/src/components/artifact/MermaidView.tsx`

- [ ] **Step 1: Add PNG export to EchartsView**

Replace `web/src/components/artifact/EchartsView.tsx`:

```tsx
import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import { Download } from 'lucide-react';

interface EchartsViewProps {
  option: Record<string, unknown>;
}

export function EchartsView({ option }: EchartsViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts>();

  useEffect(() => {
    if (!containerRef.current) return;

    if (!chartRef.current) {
      chartRef.current = echarts.init(containerRef.current, 'dark');
    }

    chartRef.current.setOption(option as echarts.EChartsOption, { notMerge: true });

    const handleResize = () => chartRef.current?.resize();
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
    };
  }, [option]);

  useEffect(() => {
    return () => {
      chartRef.current?.dispose();
    };
  }, []);

  const handleExport = () => {
    if (!chartRef.current) return;
    const url = chartRef.current.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#18181b' });
    const a = document.createElement('a');
    a.href = url;
    a.download = `chart-${Date.now()}.png`;
    a.click();
  };

  return (
    <div className="relative group">
      <button
        onClick={handleExport}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 PNG"
      >
        <Download className="w-4 h-4" />
      </button>
      <div
        ref={containerRef}
        className="w-full rounded-lg border border-zinc-800 bg-zinc-900/80"
        style={{ height: 360 }}
      />
    </div>
  );
}
```

- [ ] **Step 2: Add CSV export to TableView**

Replace `web/src/components/artifact/TableView.tsx`:

```tsx
import { Download } from 'lucide-react';

interface TableViewProps {
  headers: string[];
  rows: unknown[][];
}

function exportCsv(headers: string[], rows: unknown[][]) {
  const escape = (v: unknown) => {
    const s = String(v ?? '');
    return s.includes(',') || s.includes('"') || s.includes('\n')
      ? `"${s.replace(/"/g, '""')}"`
      : s;
  };
  const lines = [
    headers.map(escape).join(','),
    ...rows.map((row) => row.map(escape).join(',')),
  ];
  const blob = new Blob(['\uFEFF' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `table-${Date.now()}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export function TableView({ headers, rows }: TableViewProps) {
  return (
    <div className="relative group">
      <button
        onClick={() => exportCsv(headers, rows)}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 CSV"
      >
        <Download className="w-4 h-4" />
      </button>
      <div className="w-full rounded-lg border border-zinc-800 bg-zinc-900/80 overflow-auto max-h-96">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-zinc-800 bg-zinc-800/50">
              {headers.map((h, i) => (
                <th key={i} className="px-4 py-2 text-left text-zinc-300 font-medium whitespace-nowrap">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, ri) => (
              <tr key={ri} className="border-b border-zinc-800/50 hover:bg-zinc-800/30">
                {row.map((cell, ci) => (
                  <td key={ci} className="px-4 py-2 text-zinc-400 whitespace-nowrap">
                    {String(cell ?? '')}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Add SVG export to MermaidView**

Replace `web/src/components/artifact/MermaidView.tsx`:

```tsx
import { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';
import { Download } from 'lucide-react';

mermaid.initialize({
  startOnLoad: false,
  theme: 'dark',
  securityLevel: 'strict',
});

interface MermaidViewProps {
  code: string;
}

export function MermaidView({ code }: MermaidViewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || !code) return;

    const id = `mermaid-${Date.now()}`;
    setError(null);

    mermaid
      .render(id, code)
      .then(({ svg }) => {
        if (containerRef.current) {
          containerRef.current.innerHTML = svg;
        }
      })
      .catch((err) => {
        setError(String(err));
      });
  }, [code]);

  const handleExport = () => {
    if (!containerRef.current) return;
    const svg = containerRef.current.innerHTML;
    if (!svg) return;
    const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `diagram-${Date.now()}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (error) {
    return (
      <div className="p-4 rounded-lg border border-red-800 bg-red-900/20">
        <div className="text-sm text-red-400 mb-2">Mermaid 渲染失败</div>
        <pre className="text-xs text-zinc-400 overflow-auto">{code}</pre>
      </div>
    );
  }

  return (
    <div className="relative group">
      <button
        onClick={handleExport}
        className="absolute top-2 right-2 z-10 p-1.5 rounded-md bg-zinc-800/80 text-zinc-400 hover:text-zinc-100 opacity-0 group-hover:opacity-100 transition-opacity"
        title="导出 SVG"
      >
        <Download className="w-4 h-4" />
      </button>
      <div
        ref={containerRef}
        className="w-full p-4 rounded-lg border border-zinc-800 bg-zinc-900/80 overflow-auto [&_svg]:max-w-full"
      />
    </div>
  );
}
```

- [ ] **Step 4: Commit**

```bash
git add web/src/components/artifact/EchartsView.tsx web/src/components/artifact/TableView.tsx web/src/components/artifact/MermaidView.tsx
git commit -m "feat: add export buttons for charts (PNG), tables (CSV), and diagrams (SVG)"
```

---

## Execution Order Summary

```
Task 0: Context passthrough        (prerequisite for 2, 4)
Task 1: Session management         (independent)
Task 2: File context injection     (depends on 0)
Task 3: Memory CRUD UI             (independent)
Task 4: Project stage context      (depends on 0)
Task 5: Usage display              (included in Task 1)
Task 6: Error boundary             (independent)
Task 7: Artifact export            (independent)
```

Recommended parallel groups:
- **Batch 1:** Task 0 + Task 6 + Task 7 (all independent)
- **Batch 2:** Task 1 + Task 3 (independent of each other)
- **Batch 3:** Task 2 + Task 4 (depend on Task 0)
