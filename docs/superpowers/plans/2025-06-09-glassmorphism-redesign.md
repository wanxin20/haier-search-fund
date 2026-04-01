# Workspace Glassmorphism 视觉升级 + 可拖拽面板 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在已有 Haier 蓝白主题基础上增量升级为 Glassmorphism 风格，并将 Workspace 三栏布局改为可拖拽调整宽度。

**Architecture:** 项目已有 `[data-theme="haier"]` CSS 覆盖机制将 Tailwind zinc/indigo 类映射为蓝白色。本次改动分两层：(1) CSS 主题层扩展——补全缺失覆盖 + 添加 glassmorphism 变量 + shadcn 变量覆盖；(2) 组件层——仅对需要 `backdrop-filter` 或结构变更的组件直接修改 className。`backdrop-filter` 严格限制在 Sidebar + 聊天输入区 2 层，其余用高不透明度白色 + 阴影模拟。

**Tech Stack:** React 19, Tailwind CSS v4, react-resizable-panels, CSS custom properties

**Spec:** `docs/superpowers/specs/2025-06-09-glassmorphism-redesign.md`

**验证方式:** 纯样式改动无法单元测试，每个 Task 用 `npm run lint`（`tsc --noEmit`）验证编译通过 + `npm run dev` 视觉确认。

---

### Task 1: 安装依赖 + CSS 主题基础

**Files:**
- Modify: `web/package.json` — 新增 `react-resizable-panels`
- Modify: `web/src/index.css` — 补全缺失覆盖 + glassmorphism 变量 + shadcn 变量覆盖

- [ ] **Step 1: 安装 react-resizable-panels**

```bash
cd web && npm install react-resizable-panels
```

- [ ] **Step 2: 在 index.css 的 `[data-theme="haier"]` 块末尾追加缺失覆盖**

在 `index.css` 文件中 `[data-theme="haier"] { ... }` 块的**末尾**（`}` 之前），追加以下内容：

```css
  /* ── 缺失覆盖补全 ── */
  .text-zinc-600 { color: #7c8fa8 !important; }
  .text-zinc-700 { color: #6b7a99 !important; }
  .text-zinc-800 { color: #5a6a8a !important; }
  .bg-zinc-600 { background-color: #c8d0e4 !important; }
  .bg-zinc-800\/30 { background-color: color-mix(in srgb, var(--th-bg-elevated) 30%, transparent) !important; }
  .bg-zinc-800\/40 { background-color: color-mix(in srgb, var(--th-bg-elevated) 40%, transparent) !important; }
  .bg-zinc-800\/80 { background-color: color-mix(in srgb, var(--th-bg-elevated) 80%, transparent) !important; }
  .bg-zinc-700\/50 { background-color: color-mix(in srgb, var(--th-bg-elevated) 70%, transparent) !important; }
  .bg-zinc-600\/50 { background-color: color-mix(in srgb, var(--th-bg-elevated) 60%, transparent) !important; }
  .border-zinc-800\/30 { border-color: color-mix(in srgb, var(--th-border) 30%, transparent) !important; }
  .border-zinc-800\/60 { border-color: color-mix(in srgb, var(--th-border) 60%, transparent) !important; }
  .hover\:bg-zinc-800\/30:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 30%, transparent) !important; }
  .hover\:bg-zinc-800\/50:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 50%, transparent) !important; }
  .hover\:bg-zinc-600\/50:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 60%, transparent) !important; }
  .hover\:bg-zinc-700\/50:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 70%, transparent) !important; }
  .hover\:text-zinc-200:hover { color: var(--th-text-primary) !important; }
  .hover\:text-zinc-300:hover { color: var(--th-text-secondary) !important; }
  .hover\:text-indigo-300:hover { color: var(--th-accent) !important; }
  .hover\:bg-indigo-500\/10:hover { background-color: var(--th-accent-dim) !important; }
  .focus\:border-indigo-500:focus { border-color: var(--th-accent) !important; }
  .hover\:border-zinc-700:hover { border-color: var(--th-border) !important; }
```

- [ ] **Step 3: 追加 Glassmorphism 变量和 shadcn 覆盖**

在 `[data-theme="haier"]` 块的同一位置继续追加：

```css
  /* ── Glassmorphism 效果层 ── */
  --th-page-gradient: linear-gradient(135deg, #f0f4ff 0%, #e8eeff 40%, #f5f8ff 100%);
  --glass-bg: rgba(255, 255, 255, 0.6);
  --glass-bg-strong: rgba(255, 255, 255, 0.85);
  --glass-border: rgba(77, 108, 248, 0.08);
  --glass-shadow: 0 8px 32px rgba(77, 108, 248, 0.08);
  --glass-shadow-sm: 0 2px 8px rgba(77, 108, 248, 0.06);
  --th-divider-shadow: 0 1px 0 rgba(77, 108, 248, 0.06);
  --radius: 0.75rem;

  /* ── shadcn 基础变量覆盖 ── */
  --background: #ffffff;
  --foreground: #1e2d6b;
  --card: #ffffff;
  --card-foreground: #1e2d6b;
  --popover: #ffffff;
  --popover-foreground: #1e2d6b;
  --border: rgba(77, 108, 248, 0.12);
  --input: rgba(77, 108, 248, 0.12);
  --ring: #4d6cf8;
  --muted: #f5f8ff;
  --muted-foreground: #5c6ea8;
  --accent: #edf1fc;
  --accent-foreground: #1e2d6b;
  --secondary: #f0f4ff;
  --secondary-foreground: #1e2d6b;
  --primary: #4d6cf8;
  --primary-foreground: #ffffff;
```

- [ ] **Step 4: 验证编译通过**

```bash
cd web && npm run lint
```

Expected: 无错误输出

- [ ] **Step 5: Commit**

```bash
git add web/package.json web/package-lock.json web/src/index.css
git commit -m "style: 补全 Haier 主题覆盖 + 添加 glassmorphism CSS 变量"
```

---

### Task 2: Workspace.tsx — 渐变背景 + 可拖拽面板

**Files:**
- Modify: `web/src/modules/Workspace/Workspace.tsx`

- [ ] **Step 1: 添加渐变背景**

在 `Workspace.tsx` 第 54 行，将外层容器：

```tsx
<div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950">
```

改为：

```tsx
<div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950" style={{ background: 'var(--th-page-gradient, #fff)' }}>
```

- [ ] **Step 2: 导入 react-resizable-panels**

在文件顶部 imports 区域添加：

```tsx
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels';
```

- [ ] **Step 3: 替换桌面端三栏 flex 布局为可拖拽面板**

将 `{/* Main content row */}` 部分（第 75-149 行）替换为以下内容。核心变更：
- 桌面端（lg+）使用 `PanelGroup` 实现可拖拽三栏
- 移动端保留 overlay 模式不变
- 面板尺寸通过 `localStorage` 键 `"workspace-panel-layout"` 持久化

```tsx
      {/* Main content row */}
      <div className="flex-1 flex overflow-hidden">
        {/* ── 移动端 overlay 模式（lg 以下） ── */}
        <div className="lg:hidden flex-1 flex overflow-hidden">
          {leftOpen && (
            <>
              <div className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm" onClick={() => setLeftOpen(false)} />
              <div className="fixed inset-y-0 left-0 z-50 w-80 flex flex-col shrink-0" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
                <LeftPane onInjectFile={handleInjectFile} injectedFiles={injectedFiles} usage={agent.usage} projectId={activeProject?.id ?? 'default'} currentSessionId={agent.sessionId} onSwitchSession={agent.switchSession} onNewSession={agent.newSession} />
              </div>
            </>
          )}
          <div className="flex-1 flex flex-col min-w-0">
            <MiddlePane agent={agent} injectedFiles={injectedFiles} onInjectFile={handleInjectFile} onRemoveFile={handleRemoveFile} onToggleLeft={() => setLeftOpen(!leftOpen)} onToggleRight={() => setRightOpen(!rightOpen)} leftOpen={leftOpen} rightOpen={rightOpen} />
          </div>
          {rightOpen && (
            <>
              <div className="fixed inset-0 z-40 bg-black/30 backdrop-blur-sm" onClick={() => setRightOpen(false)} />
              <div className="fixed inset-y-0 right-0 z-50 w-96 flex flex-col shrink-0" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
                <RightPane messages={agent.messages} projectId={activeProject?.id} />
              </div>
            </>
          )}
        </div>

        {/* ── 桌面端可拖拽面板（lg+） ── */}
        <div className="hidden lg:flex flex-1 overflow-hidden">
          <PanelGroup direction="horizontal" autoSaveId="workspace-panel-layout">
            {leftOpen && (
              <>
                <Panel defaultSize={20} minSize={15} maxSize={35} order={1}>
                  <div className="h-full flex flex-col overflow-hidden" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
                    <LeftPane onInjectFile={handleInjectFile} injectedFiles={injectedFiles} usage={agent.usage} projectId={activeProject?.id ?? 'default'} currentSessionId={agent.sessionId} onSwitchSession={agent.switchSession} onNewSession={agent.newSession} />
                  </div>
                </Panel>
                <PanelResizeHandle className="w-1 hover:w-1.5 bg-transparent hover:bg-[rgba(77,108,248,0.2)] transition-all cursor-col-resize group flex items-center justify-center">
                  <div className="w-px h-8 bg-[rgba(77,108,248,0.15)] group-hover:bg-[rgba(77,108,248,0.4)] rounded-full transition-colors" />
                </PanelResizeHandle>
              </>
            )}

            <Panel minSize={40} order={2}>
              <div className="h-full flex flex-col min-w-0">
                <MiddlePane agent={agent} injectedFiles={injectedFiles} onInjectFile={handleInjectFile} onRemoveFile={handleRemoveFile} onToggleLeft={() => setLeftOpen(!leftOpen)} onToggleRight={() => setRightOpen(!rightOpen)} leftOpen={leftOpen} rightOpen={rightOpen} />
              </div>
            </Panel>

            {rightOpen && (
              <>
                <PanelResizeHandle className="w-1 hover:w-1.5 bg-transparent hover:bg-[rgba(77,108,248,0.2)] transition-all cursor-col-resize group flex items-center justify-center">
                  <div className="w-px h-8 bg-[rgba(77,108,248,0.15)] group-hover:bg-[rgba(77,108,248,0.4)] rounded-full transition-colors" />
                </PanelResizeHandle>
                <Panel defaultSize={20} minSize={15} maxSize={35} order={3}>
                  <div className="h-full flex flex-col overflow-hidden" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
                    <RightPane messages={agent.messages} projectId={activeProject?.id} />
                  </div>
                </Panel>
              </>
            )}
          </PanelGroup>

          {/* 折叠状态的展开按钮 */}
          {!leftOpen && (
            <button onClick={() => setLeftOpen(true)} className="absolute left-[68px] top-3 z-20 p-1.5 rounded-md text-[var(--th-text-muted)] hover:text-[var(--th-text-primary)] hover:bg-[var(--th-bg-elevated)] transition-colors" title="展开左侧面板">
              <PanelLeftOpen className="w-4 h-4" />
            </button>
          )}
          {!rightOpen && (
            <button onClick={() => setRightOpen(true)} className="absolute right-2 top-3 z-20 p-1.5 rounded-md text-[var(--th-text-muted)] hover:text-[var(--th-text-primary)] hover:bg-[var(--th-bg-elevated)] transition-colors" title="展开右侧面板">
              <PanelRightOpen className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
```

注意：外层 `<div>` 需要添加 `relative` 用于折叠按钮定位：

```tsx
<div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950 relative" style={{ background: 'var(--th-page-gradient, #fff)' }}>
```

- [ ] **Step 4: 移除移动端顶栏的旧样式硬边框**

将第 56 行的移动端 top bar：

```tsx
<div className="lg:hidden flex items-center gap-2 p-2 border-b border-zinc-800 shrink-0">
```

改为：

```tsx
<div className="lg:hidden flex items-center gap-2 p-2 shrink-0" style={{ boxShadow: 'var(--th-divider-shadow)' }}>
```

- [ ] **Step 5: 验证**

```bash
cd web && npm run lint
```

Expected: 无错误。启动 `npm run dev`，确认：
- 页面背景为蓝白渐变（非纯白）
- 面板之间可拖拽调整宽度
- 拖拽手柄 hover 时显示蓝色指示线
- 刷新页面后面板宽度保持不变

- [ ] **Step 6: Commit**

```bash
git add web/src/modules/Workspace/Workspace.tsx
git commit -m "feat: Workspace 可拖拽面板布局 + 渐变背景"
```

---

### Task 3: Sidebar.tsx — 毛玻璃导航

**Files:**
- Modify: `web/src/components/Sidebar.tsx`

- [ ] **Step 1: 修改 Sidebar 容器样式**

将第 24 行的容器：

```tsx
<div className="w-16 hover:w-48 transition-all duration-300 ease-in-out bg-zinc-900 border-r border-zinc-800 flex flex-col items-center py-4 z-50 group overflow-hidden shrink-0">
```

改为（毛玻璃背景 + 阴影替代边框）：

```tsx
<div className="w-16 hover:w-48 transition-all duration-300 ease-in-out flex flex-col items-center py-4 z-50 group overflow-hidden shrink-0" style={{ background: 'var(--glass-bg, rgba(255,255,255,0.6))', backdropFilter: 'blur(20px)', WebkitBackdropFilter: 'blur(20px)', boxShadow: '1px 0 0 var(--glass-border, rgba(77,108,248,0.08))' }}>
```

- [ ] **Step 2: 修改 Logo 为渐变**

将第 26-28 行的 Logo：

```tsx
<div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center shrink-0">
  <span className="font-bold text-white text-sm">H</span>
</div>
```

改为：

```tsx
<div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 shadow-md" style={{ background: 'linear-gradient(135deg, #4d6cf8, #7b93ff)' }}>
  <span className="font-bold text-white text-sm">H</span>
</div>
```

- [ ] **Step 3: 修改导航项活跃/悬停样式**

将第 46-50 行的按钮 className：

```tsx
className={`flex items-center w-full p-2 rounded-lg transition-colors ${
  isActive
    ? 'bg-indigo-600/20 text-indigo-400'
    : 'text-zinc-400 hover:bg-zinc-800 hover:text-zinc-100'
}`}
```

改为（活跃态加左侧指示条）：

```tsx
className={`flex items-center w-full p-2 rounded-lg transition-all ${
  isActive
    ? 'bg-indigo-600/20 text-indigo-400 border-l-[3px] border-indigo-500 pl-[5px]'
    : 'text-zinc-400 hover:text-zinc-100 border-l-[3px] border-transparent pl-[5px]'
}`}
style={!isActive ? { ['--tw-bg-opacity' as string]: undefined } : undefined}
onMouseEnter={undefined}
```

简化版（去掉不必要的 style/onMouseEnter）：

```tsx
className={`flex items-center w-full p-2 rounded-lg transition-all ${
  isActive
    ? 'bg-indigo-600/20 text-indigo-400 border-l-[3px] border-indigo-500 pl-[5px]'
    : 'text-zinc-400 hover:bg-white/40 hover:text-zinc-100 border-l-[3px] border-transparent pl-[5px]'
}`}
```

- [ ] **Step 4: 修改底部用户区分隔线**

将第 69 行的底部容器：

```tsx
<div className="flex items-center w-full p-2 border-t border-zinc-800 pt-4">
```

改为：

```tsx
<div className="flex items-center w-full p-2 pt-4" style={{ boxShadow: '0 -1px 0 var(--glass-border, rgba(77,108,248,0.08))' }}>
```

- [ ] **Step 5: 验证**

```bash
cd web && npm run lint
```

Expected: 无错误。视觉确认 Sidebar 有毛玻璃效果、渐变 logo、活跃项有蓝色左侧指示条。

- [ ] **Step 6: Commit**

```bash
git add web/src/components/Sidebar.tsx
git commit -m "style: Sidebar 毛玻璃效果 + 渐变 logo + 活跃指示条"
```

---

### Task 4: MiddlePane.tsx — 聊天区样式升级

**Files:**
- Modify: `web/src/modules/Workspace/MiddlePane.tsx`

- [ ] **Step 1: 用户气泡添加淡蓝底色**

将 `UserBubble` 组件（第 23-35 行）中的头像和内容容器修改：

```tsx
function UserBubble({ content }: { content: string }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0" style={{ background: 'var(--th-bg-elevated, #edf1fc)' }}>
        <User className="w-4 h-4 text-zinc-400" />
      </div>
      <div className="flex-1 space-y-2">
        <div className="font-medium text-zinc-200">你</div>
        <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap rounded-2xl px-4 py-3" style={{ background: 'rgba(77, 108, 248, 0.04)' }}>{content}</div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: AI 气泡添加白底微阴影**

将 `AssistantBubble` 组件（第 58-92 行）中的头像修改：

```tsx
<div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm" style={{ background: 'linear-gradient(135deg, rgba(77,108,248,0.15), rgba(77,108,248,0.05))' }}>
  <Bot className="w-4 h-4 text-indigo-400" />
</div>
```

将主内容区 `{msg.content && (` 块（第 76-80 行）的容器添加白底阴影：

```tsx
{msg.content && (
  <div className="text-zinc-300 leading-relaxed rounded-2xl px-4 py-3" style={{ background: '#fff', boxShadow: 'var(--glass-shadow-sm, 0 2px 8px rgba(77,108,248,0.06))' }}>
    <MarkdownContent content={msg.content} />
    {isStreaming && <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse" />}
  </div>
)}
```

- [ ] **Step 3: 顶栏阴影替代边框**

将第 222 行的顶栏：

```tsx
<div className="border-b border-zinc-800 shrink-0 bg-zinc-900/80 backdrop-blur-sm relative z-20">
```

改为：

```tsx
<div className="shrink-0 bg-zinc-900/80 backdrop-blur-sm relative z-20" style={{ boxShadow: '0 1px 3px rgba(77,108,248,0.06)' }}>
```

- [ ] **Step 4: 输入区域毛玻璃效果**

将第 328 行的输入区容器：

```tsx
<div className="p-4 bg-zinc-950 border-t border-zinc-800 shrink-0">
```

改为：

```tsx
<div className="p-4 shrink-0" style={{ background: 'var(--glass-bg, rgba(255,255,255,0.6))', backdropFilter: 'blur(16px)', WebkitBackdropFilter: 'blur(16px)', boxShadow: '0 -1px 3px rgba(77,108,248,0.06)' }}>
```

- [ ] **Step 5: 输入框样式升级**

将第 341 行的输入框容器：

```tsx
<div className="relative rounded-xl border border-zinc-700 bg-zinc-900 focus-within:border-indigo-500 focus-within:ring-1 focus-within:ring-indigo-500 transition-all shadow-lg">
```

改为：

```tsx
<div className="relative rounded-xl border bg-white focus-within:ring-1 focus-within:ring-indigo-500 transition-all" style={{ borderColor: 'rgba(77,108,248,0.12)', boxShadow: 'var(--glass-shadow, 0 8px 32px rgba(77,108,248,0.08))' }}>
```

- [ ] **Step 6: 发送按钮渐变**

将第 470-478 行的发送按钮：

```tsx
<Button
  size="icon"
  onClick={handleSend}
  disabled={!input.trim()}
  className="h-8 w-8 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full transition-colors disabled:opacity-50"
  aria-label="发送消息"
>
  <Send className="w-4 h-4" />
</Button>
```

改为：

```tsx
<Button
  size="icon"
  onClick={handleSend}
  disabled={!input.trim()}
  className="h-8 w-8 text-white rounded-full transition-all disabled:opacity-50 shadow-md hover:shadow-lg"
  style={{ background: 'linear-gradient(135deg, #4d6cf8, #7b93ff)' }}
  aria-label="发送消息"
>
  <Send className="w-4 h-4" />
</Button>
```

- [ ] **Step 7: 分隔线阴影化**

将第 242 行的竖分隔线：

```tsx
<div className="w-px h-5 bg-zinc-800" />
```

改为：

```tsx
<div className="w-px h-5" style={{ background: 'var(--glass-border, rgba(77,108,248,0.08))' }} />
```

将第 263 行的 StagePipeline 分隔线：

```tsx
<div className="border-t border-zinc-800/50">
```

改为：

```tsx
<div style={{ boxShadow: 'inset 0 1px 0 rgba(77,108,248,0.06)' }}>
```

- [ ] **Step 8: 弹出面板样式统一**

将附件选择弹出面板（第 379 行）和技能选择弹出面板（第 419 行）的容器样式从：

```tsx
className="absolute bottom-full left-0 mb-2 w-72 max-h-64 bg-zinc-900 border border-zinc-700 rounded-lg shadow-xl overflow-hidden z-50"
```

都改为：

```tsx
className="absolute bottom-full left-0 mb-2 w-72 max-h-64 bg-white rounded-xl overflow-hidden z-50" style={{ border: '1px solid rgba(77,108,248,0.12)', boxShadow: '0 12px 40px rgba(77,108,248,0.12)' }}
```

- [ ] **Step 9: 验证**

```bash
cd web && npm run lint
```

Expected: 无错误。视觉确认聊天气泡有淡蓝/白底区分，输入区有毛玻璃效果，发送按钮为渐变蓝。

- [ ] **Step 10: Commit**

```bash
git add web/src/modules/Workspace/MiddlePane.tsx
git commit -m "style: MiddlePane 聊天气泡 + 输入区毛玻璃 + 阴影替代边框"
```

---

### Task 5: LeftPane + RightPane 面板样式

**Files:**
- Modify: `web/src/modules/Workspace/LeftPane.tsx`
- Modify: `web/src/modules/Workspace/RightPane.tsx`

- [ ] **Step 1: LeftPane 进度条渐变**

在 `LeftPane.tsx` 中找到上下文占用进度条（约第 773 行附近）：

```tsx
className={`h-full rounded-full transition-all duration-500 ${contextPct > 80 ? 'bg-amber-500' : 'bg-indigo-500'}`}
```

改为：

```tsx
className={`h-full rounded-full transition-all duration-500 ${contextPct > 80 ? 'bg-amber-500' : ''}`}
style={contextPct <= 80 ? { background: 'linear-gradient(90deg, #4d6cf8, #7b93ff)' } : undefined}
```

- [ ] **Step 2: LeftPane 分区标题加字间距**

在 `LeftPane.tsx` 中，所有 `tracking-wider` 已有的标题保持不变。找到 Section 标题（如 "会话"、"上下文"、"资源使用情况"），确认已有 `tracking-wider`。如果某个标题缺少，添加之。

- [ ] **Step 3: RightPane 阴影替代边框**

在 `RightPane.tsx` 中，面板容器的左边框由 `Workspace.tsx` 控制（已通过 PanelResizeHandle 替代）。确认 RightPane 内部无需改动左边框。

检查 RightPane 内部的 Tab 切换区域和产物卡片，确保圆角和阴影一致。如果 RightPane 头部有 `border-b border-zinc-800`，改为 `style={{ boxShadow: '0 1px 3px rgba(77,108,248,0.06)' }}`。

- [ ] **Step 4: 验证**

```bash
cd web && npm run lint
```

- [ ] **Step 5: Commit**

```bash
git add web/src/modules/Workspace/LeftPane.tsx web/src/modules/Workspace/RightPane.tsx
git commit -m "style: LeftPane 渐变进度条 + RightPane 阴影分隔"
```

---

### Task 6: 子组件样式统一 — ToolTrace + MarkdownContent + StagePipeline + ProjectSelector

**Files:**
- Modify: `web/src/components/ToolTrace.tsx`
- Modify: `web/src/components/MarkdownContent.tsx`
- Modify: `web/src/components/StagePipeline.tsx`
- Modify: `web/src/components/ProjectSelector.tsx`

- [ ] **Step 1: ToolTrace 圆角 + 微阴影**

在 `ToolTrace.tsx` 中，找到工具调用条的外层容器（通常有 `border border-zinc-800` 或类似），将硬边框改为：

```tsx
style={{ border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 1px 4px rgba(77,108,248,0.04)', borderRadius: '0.75rem' }}
```

保留内部结构不变，只修改容器的 border/shadow/radius。

- [ ] **Step 2: MarkdownContent 代码块背景**

在 `MarkdownContent.tsx` 中，找到代码块容器（通常有 `bg-zinc-800` 或 `bg-zinc-900` 相关类），确认主题覆盖已处理。如果有 `bg-zinc-700/50` 的复制按钮，主题覆盖已在 Task 1 中补全。无需额外改动。

- [ ] **Step 3: StagePipeline 按钮柔化**

在 `StagePipeline.tsx` 中，如果阶段按钮使用了 `bg-zinc-600` 或 `bg-zinc-800`，主题覆盖已在 Task 1 中处理。确认视觉效果一致。

- [ ] **Step 4: ProjectSelector 下拉框**

在 `ProjectSelector.tsx` 中，确认下拉面板的 `bg-zinc-900 border-zinc-700` 等已被主题覆盖为蓝白色。如有硬编码的 border/shadow，统一为主题变量。

- [ ] **Step 5: 验证**

```bash
cd web && npm run lint
```

视觉确认工具调用区域、代码块、阶段管道、项目选择器在蓝白主题下风格一致。

- [ ] **Step 6: Commit**

```bash
git add web/src/components/ToolTrace.tsx web/src/components/MarkdownContent.tsx web/src/components/StagePipeline.tsx web/src/components/ProjectSelector.tsx
git commit -m "style: 子组件样式统一 — 圆角/阴影/主题适配"
```

---

### Task 7: 弹窗组件样式 — ConfirmDialog + WorkspaceMembersModal

**Files:**
- Modify: `web/src/components/ConfirmDialog.tsx`
- Modify: `web/src/components/WorkspaceMembersModal.tsx`

- [ ] **Step 1: ConfirmDialog 弹窗阴影 + 圆角**

在 `ConfirmDialog.tsx` 中，找到弹窗容器（通常有 `bg-zinc-900 border border-zinc-700`），将样式改为：

```tsx
className="... bg-white rounded-2xl ..."
style={{ border: '1px solid rgba(77,108,248,0.12)', boxShadow: '0 20px 60px rgba(30,45,107,0.15)' }}
```

确保遮罩层有 `backdrop-blur-sm` 效果。

- [ ] **Step 2: WorkspaceMembersModal 同样处理**

在 `WorkspaceMembersModal.tsx` 中，对弹窗容器做同样的处理：白底 + 蓝色微边框 + 大阴影 + 圆角提升。

- [ ] **Step 3: 验证**

```bash
cd web && npm run lint
```

- [ ] **Step 4: Commit**

```bash
git add web/src/components/ConfirmDialog.tsx web/src/components/WorkspaceMembersModal.tsx
git commit -m "style: 弹窗组件阴影 + 圆角提升"
```

---

### Task 8: Artifact 渲染组件样式统一

**Files:**
- Modify: `web/src/components/artifact/ArtifactRenderer.tsx`
- Modify: `web/src/components/artifact/EchartsView.tsx`
- Modify: `web/src/components/artifact/TableView.tsx`
- Modify: `web/src/components/artifact/MermaidView.tsx`
- Modify: `web/src/components/artifact/FileView.tsx`

- [ ] **Step 1: ArtifactRenderer 容器阴影**

在 `ArtifactRenderer.tsx` 中，找到产物容器的 `border border-zinc-800` 等样式，改为：

```tsx
style={{ border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 2px 8px rgba(77,108,248,0.06)', borderRadius: '0.75rem' }}
```

- [ ] **Step 2: EchartsView + MermaidView 工具栏统一**

在 `EchartsView.tsx` 和 `MermaidView.tsx` 中，找到工具栏按钮区域（通常右上角有下载/全屏按钮），确认 `bg-zinc-800/80` 和 `border-zinc-800` 已被主题覆盖。如有硬编码的 bg/border，统一使用主题变量。

- [ ] **Step 3: TableView 表格边框柔化**

在 `TableView.tsx` 中，确认表头和单元格的 `border-zinc-800` 已被主题覆盖。如有 `divide-zinc-*` 类未被覆盖，添加覆盖到 `index.css`。

- [ ] **Step 4: FileView 文件预览样式**

在 `FileView.tsx` 中，确认文件预览容器的 border/shadow 与其他产物一致。主题覆盖应已处理大部分情况。

- [ ] **Step 5: 验证**

```bash
cd web && npm run lint
```

视觉确认图表、表格、流程图、文件预览的容器风格与整体 glassmorphism 主题一致。

- [ ] **Step 6: Commit**

```bash
git add web/src/components/artifact/
git commit -m "style: Artifact 渲染组件容器样式统一"
```

---

### Task 9: 最终验证 + 清理

- [ ] **Step 1: 全量编译验证**

```bash
cd web && npm run lint && npm run build
```

Expected: 无错误，构建成功。

- [ ] **Step 2: 视觉全面检查清单**

启动 `npm run dev`，逐项确认：

- [ ] 页面背景为蓝白渐变
- [ ] Sidebar 有毛玻璃效果 + 渐变 logo
- [ ] 导航项活跃态有左侧蓝色指示条
- [ ] 三栏面板可拖拽调整宽度
- [ ] 刷新后面板宽度保持不变
- [ ] 聊天气泡：用户淡蓝底，AI 白底微阴影
- [ ] 输入区有毛玻璃效果
- [ ] 发送按钮为蓝色渐变 + 阴影
- [ ] 弹窗（确认/成员管理）白底 + 大阴影
- [ ] 产物渲染（图表/表格/流程图）容器风格统一
- [ ] 移动端 overlay 模式正常工作
- [ ] 无明显卡顿（确认 backdrop-filter 仅 2 层）

- [ ] **Step 3: Commit 清理（如有遗漏改动）**

```bash
git add -A
git commit -m "style: Glassmorphism 视觉升级完成 — 最终调整"
```
