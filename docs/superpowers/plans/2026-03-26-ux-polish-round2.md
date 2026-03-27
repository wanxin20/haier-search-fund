# UX Polish Round 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix 10 UX issues: IME composing bug, Markdown rendering, ScrollArea ref fix, session history UX, error handling, file badge overflow, Escape key, message keys, search empty state, ToolTrace truncation indicator.

**Architecture:** All frontend changes in `web/src/`. Task 1 (IME) and Task 2 (Markdown) are P0 priorities. Markdown rendering uses `react-markdown` + `remark-gfm` + `rehype-highlight` for full GFM support with syntax highlighting. ScrollArea fix requires modifying the shared component to forward viewport ref.

**Tech Stack:** React 19, TypeScript, react-markdown, remark-gfm, rehype-highlight, highlight.js

---

### Task 1: Fix Chinese IME Enter Key Bug

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:201-206`

The `handleKeyDown` handler triggers send on Enter without checking `isComposing`, causing Chinese IME candidate selection to fire send.

- [ ] **Step 1: Add isComposing check**

In `MiddlePane.tsx`, replace the `handleKeyDown` function:

```tsx
// OLD (lines 201-206):
const handleKeyDown = (e: React.KeyboardEvent) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    handleSend();
  }
};

// NEW:
const handleKeyDown = (e: React.KeyboardEvent) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
    e.preventDefault();
    handleSend();
  }
};
```

- [ ] **Step 2: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: prevent IME composing Enter from triggering send"
```

---

### Task 2: Add Markdown Rendering for Assistant Messages

**Files:**
- Install: `react-markdown`, `remark-gfm`, `rehype-highlight`
- Create: `web/src/components/MarkdownContent.tsx`
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:73-111` (AssistantBubble)
- Modify: `web/src/index.css` (add highlight.js code block styles)

- [ ] **Step 1: Install dependencies**

```bash
cd web && npm install react-markdown remark-gfm rehype-highlight
```

- [ ] **Step 2: Create MarkdownContent component**

Create `web/src/components/MarkdownContent.tsx`:

```tsx
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';
import { useState, useCallback } from 'react';
import { Check, Copy } from 'lucide-react';

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = useCallback(() => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }, [text]);

  return (
    <button
      onClick={handleCopy}
      className="absolute top-2 right-2 p-1.5 rounded-md bg-zinc-700/50 hover:bg-zinc-600/50 text-zinc-400 hover:text-zinc-200 transition-colors opacity-0 group-hover:opacity-100"
      title="复制代码"
    >
      {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
    </button>
  );
}

interface MarkdownContentProps {
  content: string;
  className?: string;
}

export function MarkdownContent({ content, className }: MarkdownContentProps) {
  return (
    <ReactMarkdown
      className={`prose prose-invert prose-sm max-w-none ${className ?? ''}`}
      remarkPlugins={[remarkGfm]}
      rehypePlugins={[rehypeHighlight]}
      components={{
        pre({ children, ...props }) {
          // Extract code text for copy button
          const codeElement = Array.isArray(children)
            ? children.find((c: any) => c?.type === 'code')
            : (children as any)?.type === 'code' ? children : null;
          const codeText = codeElement?.props?.children
            ? String(codeElement.props.children).replace(/\n$/, '')
            : '';

          return (
            <div className="relative group">
              <pre className="rounded-lg bg-zinc-900 border border-zinc-800 p-4 overflow-x-auto text-sm" {...props}>
                {children}
              </pre>
              {codeText && <CopyButton text={codeText} />}
            </div>
          );
        },
        code({ className, children, ...props }) {
          const isInline = !className;
          if (isInline) {
            return (
              <code className="px-1.5 py-0.5 rounded bg-zinc-800 text-indigo-300 text-xs" {...props}>
                {children}
              </code>
            );
          }
          return (
            <code className={className} {...props}>
              {children}
            </code>
          );
        },
        a({ href, children, ...props }) {
          return (
            <a href={href} target="_blank" rel="noopener noreferrer" className="text-indigo-400 hover:text-indigo-300 underline" {...props}>
              {children}
            </a>
          );
        },
        table({ children, ...props }) {
          return (
            <div className="overflow-x-auto">
              <table className="border-collapse border border-zinc-700 text-sm" {...props}>
                {children}
              </table>
            </div>
          );
        },
        th({ children, ...props }) {
          return <th className="border border-zinc-700 bg-zinc-800 px-3 py-1.5 text-left text-zinc-200" {...props}>{children}</th>;
        },
        td({ children, ...props }) {
          return <td className="border border-zinc-700 px-3 py-1.5 text-zinc-300" {...props}>{children}</td>;
        },
      }}
    >
      {content}
    </ReactMarkdown>
  );
}
```

- [ ] **Step 3: Add Markdown prose styles to index.css**

Append to the end of `web/src/index.css`:

```css
/* ── Markdown prose overrides ── */
.prose h1, .prose h2, .prose h3, .prose h4 {
  color: var(--th-text-primary, #e4e4e7);
  margin-top: 1.25em;
  margin-bottom: 0.5em;
}
.prose h1 { font-size: 1.25rem; font-weight: 700; }
.prose h2 { font-size: 1.125rem; font-weight: 600; }
.prose h3 { font-size: 1rem; font-weight: 600; }
.prose p { margin-top: 0.5em; margin-bottom: 0.5em; }
.prose ul, .prose ol { margin-top: 0.5em; margin-bottom: 0.5em; padding-left: 1.5em; }
.prose li { margin-top: 0.25em; }
.prose blockquote {
  border-left: 3px solid var(--th-accent, #818cf8);
  padding-left: 1em;
  color: var(--th-text-secondary, #a1a1aa);
  font-style: italic;
}
.prose strong { color: var(--th-text-primary, #e4e4e7); }
.prose hr { border-color: var(--th-border, rgba(63,63,70,1)); margin: 1em 0; }

/* highlight.js dark theme overrides */
.hljs { background: transparent !important; }
```

- [ ] **Step 4: Update AssistantBubble to use MarkdownContent**

In `MiddlePane.tsx`, add the import at the top:

```tsx
import { MarkdownContent } from '../../components/MarkdownContent';
```

Replace the main text rendering in `AssistantBubble` (around lines 95-101):

```tsx
// OLD:
{msg.content && (
  <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap">
    {msg.content}
    {isStreaming && <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse" />}
  </div>
)}

// NEW:
{msg.content && (
  <div className="text-zinc-300 leading-relaxed">
    <MarkdownContent content={msg.content} />
    {isStreaming && <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse" />}
  </div>
)}
```

- [ ] **Step 5: Commit**

```bash
git add web/package.json web/package-lock.json web/src/components/MarkdownContent.tsx web/src/index.css web/src/modules/Workspace/MiddlePane.tsx
git commit -m "feat: add Markdown rendering with syntax highlighting for assistant messages"
```

---

### Task 3: Fix ScrollArea Ref for Auto-Scroll

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:129,170-181,284`

The ScrollArea component wraps content in a Viewport div. The ref passed to ScrollArea points to the Root element, not the Viewport that actually scrolls. Fix by querying the viewport element inside.

- [ ] **Step 1: Fix the scroll ref logic**

In `MiddlePane.tsx`, replace the scroll-related code. Change the `scrollRef` usage to find the actual viewport:

```tsx
// Replace line 129:
// OLD:
const scrollRef = useRef<HTMLDivElement>(null);

// NEW:
const scrollContainerRef = useRef<HTMLDivElement>(null);
```

Replace the `handleScroll` and auto-scroll `useEffect` (lines 167-181):

```tsx
// Helper to get the actual scrollable viewport element
const getViewport = () => scrollContainerRef.current?.querySelector('[data-slot="scroll-area-viewport"]') as HTMLElement | null;

const isNearBottomRef = useRef(true);

const handleScroll = useCallback(() => {
  const el = getViewport();
  if (!el) return;
  const threshold = 150;
  isNearBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < threshold;
}, []);

useEffect(() => {
  const el = getViewport();
  if (isNearBottomRef.current && el) {
    el.scrollTop = el.scrollHeight;
  }
}, [messages]);
```

Update the ScrollArea JSX (around line 284):

```tsx
// OLD:
<ScrollArea className="flex-1 p-6" ref={scrollRef} onScroll={handleScroll}>

// NEW:
<ScrollArea className="flex-1 p-6" ref={scrollContainerRef} onScroll={handleScroll}>
```

- [ ] **Step 2: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: target ScrollArea viewport for auto-scroll instead of root"
```

---

### Task 4: Improve Session History UX

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:144-165,286-300`

Two issues: (a) loadSessions silently fails, (b) selecting a historical session shows empty page with no guidance. Backend has no endpoint to fetch historical messages, so we show a clear "resume" state.

- [ ] **Step 1: Add error feedback in loadSessions**

Replace the catch block in `loadSessions` (lines 144-146):

```tsx
// OLD:
} catch {
  // silent fail
}

// NEW:
} catch {
  setSessions([]);
  sessionsLoaded.current = false;
}
```

- [ ] **Step 2: Add try/catch to handleDeleteSession**

Replace `handleDeleteSession` (lines 161-165):

```tsx
// OLD:
const handleDeleteSession = async (sessionId: string, e: React.MouseEvent) => {
  e.stopPropagation();
  await deleteSession(sessionId);
  setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
};

// NEW:
const handleDeleteSession = async (sessionId: string, e: React.MouseEvent) => {
  e.stopPropagation();
  try {
    await deleteSession(sessionId);
    setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
  } catch {
    // deletion failed — keep session in list
  }
};
```

- [ ] **Step 3: Improve the empty state for loaded sessions**

Replace the empty state in the chat area (around lines 286-300):

```tsx
// OLD:
{messages.length === 0 && (
  <div className="text-center text-zinc-500 mt-20">
    <Bot className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
    {agent.sessionId ? (
      <>
        <p className="text-lg">历史会话</p>
        <p className="text-sm mt-1">发送消息继续此对话</p>
      </>
    ) : (
      <>
        <p className="text-lg">Haier Search Fund AI 助手</p>
        <p className="text-sm mt-1">发送消息开始对话</p>
      </>
    )}
  </div>
)}

// NEW:
{messages.length === 0 && (
  <div className="text-center text-zinc-500 mt-20">
    <Bot className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
    {agent.sessionId ? (
      <>
        <p className="text-lg">继续历史会话</p>
        <p className="text-sm mt-1 max-w-md mx-auto">已加载会话上下文。发送消息即可继续对话，Agent 会记住之前的内容。</p>
      </>
    ) : (
      <>
        <p className="text-lg">Haier Search Fund AI 助手</p>
        <p className="text-sm mt-1">发送消息开始对话</p>
      </>
    )}
  </div>
)}
```

- [ ] **Step 4: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: add session error handling and improve history UX"
```

---

### Task 5: Escape Key Closes Session Dropdown

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:231-265`

- [ ] **Step 1: Add onKeyDown to the dropdown container**

Find the dropdown `<div>` with `ref={sessionsDropdownRef}` (around line 221). Add an `onKeyDown` handler:

```tsx
// OLD:
<div className="relative" ref={sessionsDropdownRef}>

// NEW:
<div className="relative" ref={sessionsDropdownRef} onKeyDown={(e) => { if (e.key === 'Escape') setShowSessions(false); }}>
```

- [ ] **Step 2: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: close session dropdown on Escape key"
```

---

### Task 6: Fix Injected File Badge Overflow

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:322-328`

- [ ] **Step 1: Add truncation to file name badges**

Replace the file badge span (lines 322-328):

```tsx
// OLD:
<span key={f.path} className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400">
  <Paperclip className="w-3 h-3" />
  {f.name}
  <button onClick={() => onRemoveFile(f.path)} className="ml-0.5 hover:text-red-400">&times;</button>
</span>

// NEW:
<span key={f.path} className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-400 max-w-[200px]">
  <Paperclip className="w-3 h-3 shrink-0" />
  <span className="truncate" title={f.name}>{f.name}</span>
  <button onClick={() => onRemoveFile(f.path)} className="ml-0.5 hover:text-red-400 shrink-0">&times;</button>
</span>
```

- [ ] **Step 2: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: truncate long injected file names in badges"
```

---

### Task 7: Stable Message Keys

**Files:**
- Modify: `web/src/hooks/useAgent.ts:136-146`
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:303-314`

Messages use array index as key. Add a stable `id` to each ChatMessage.

- [ ] **Step 1: Add id field to ChatMessage and generate IDs**

In `useAgent.ts`, add `id` to the `ChatMessage` interface (around line 77):

```tsx
// OLD:
export interface ChatMessage {
  role: 'user' | 'assistant';

// NEW:
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
```

Add a counter at module level (before the reducer function, around line 119):

```tsx
let msgIdCounter = 0;
```

Update the `SEND` case in the reducer (around lines 137-146) to include the id:

```tsx
// OLD:
case 'SEND':
  return {
    ...state,
    isRunning: true,
    error: null,
    messages: [
      ...state.messages,
      { role: 'user', content: action.text },
    ],
  };

// NEW:
case 'SEND':
  return {
    ...state,
    isRunning: true,
    error: null,
    messages: [
      ...state.messages,
      { id: `msg-${++msgIdCounter}`, role: 'user', content: action.text },
    ],
  };
```

Update `ensureAssistant` (around lines 120-127) to include the id:

```tsx
// OLD:
function ensureAssistant(msgs: ChatMessage[]): ChatMessage[] {
  const last = msgs[msgs.length - 1];
  if (last && last.role === 'assistant') return msgs;
  return [
    ...msgs,
    { role: 'assistant', content: '', toolCalls: [], toolResults: [], artifacts: [] },
  ];
}

// NEW:
function ensureAssistant(msgs: ChatMessage[]): ChatMessage[] {
  const last = msgs[msgs.length - 1];
  if (last && last.role === 'assistant') return msgs;
  return [
    ...msgs,
    { id: `msg-${++msgIdCounter}`, role: 'assistant', content: '', toolCalls: [], toolResults: [], artifacts: [] },
  ];
}
```

- [ ] **Step 2: Use msg.id as key in MiddlePane**

In `MiddlePane.tsx`, replace the message list rendering (around lines 303-314):

```tsx
// OLD:
{messages.map((msg, i) => (
  <div key={i}>

// NEW:
{messages.map((msg, i) => (
  <div key={msg.id}>
```

- [ ] **Step 3: Commit**

```bash
git add web/src/hooks/useAgent.ts web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: use stable message IDs instead of array index as key"
```

---

### Task 8: Fix Search Empty State Confusion

**Files:**
- Modify: `web/src/modules/Workspace/LeftPane.tsx:243-248`

When file search finds no matches, it shows the upload prompt instead of a "no results" message.

- [ ] **Step 1: Distinguish empty directory from empty search results**

In `LeftPane.tsx`, find the empty state rendering (around lines 243-248):

```tsx
// OLD:
{!loading && !error && filtered.length === 0 && (
  <div className="text-center py-8 text-zinc-500">
    <Upload className="w-8 h-8 mx-auto mb-2 text-zinc-700" />
    <p className="text-sm">拖拽文件到这里上传</p>
    <p className="text-xs mt-1">支持 PDF、Word、Excel、PPT、TXT、MD、CSV</p>
  </div>
)}

// NEW:
{!loading && !error && filtered.length === 0 && (
  <div className="text-center py-8 text-zinc-500">
    {search ? (
      <>
        <Search className="w-8 h-8 mx-auto mb-2 text-zinc-700" />
        <p className="text-sm">未找到匹配「{search}」的文件</p>
        <p className="text-xs mt-1">尝试其他关键词或清空搜索</p>
      </>
    ) : (
      <>
        <Upload className="w-8 h-8 mx-auto mb-2 text-zinc-700" />
        <p className="text-sm">拖拽文件到这里上传</p>
        <p className="text-xs mt-1">支持 PDF、Word、Excel、PPT、TXT、MD、CSV</p>
      </>
    )}
  </div>
)}
```

Note: `Search` icon is already imported at the top of the file.

- [ ] **Step 2: Commit**

```bash
git add web/src/modules/Workspace/LeftPane.tsx
git commit -m "fix: show 'no results' instead of upload prompt when search finds nothing"
```

---

### Task 9: ToolTrace Truncation Indicator

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx:58-62`

Tool result output is sliced to 200 chars with no indication that more content exists.

- [ ] **Step 1: Add truncation indicator**

In the `ToolTrace` component, replace the output rendering (around lines 60-62):

```tsx
// OLD:
<div className="text-zinc-400 mt-1">
  {done ? result!.output.slice(0, 200) : '执行中...'}
</div>

// NEW:
<div className="text-zinc-400 mt-1">
  {done ? (
    <>
      {result!.output.slice(0, 200)}
      {result!.output.length > 200 && <span className="text-zinc-600"> …({result!.output.length} 字符)</span>}
    </>
  ) : '执行中...'}
</div>
```

- [ ] **Step 2: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "fix: show character count when tool output is truncated"
```
