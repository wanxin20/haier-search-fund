# 海尔蓝前端主题重设计 — 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `web/` 前端从"浅底 + 紫靛 (#4d6cf8) 玻璃态"切换到"海尔蓝 (#005AAA) 渐变底 + 白色浮岛"视觉语言，对齐品牌识别。

**Architecture:** 采用 CSS 变量（token）做全局色彩单源；App 外壳改蓝渐变底、侧栏改实色蓝 + 白字；Workspace 三栏改白色浮岛 + 16px 透明拖拽缝；非 Workspace 模块统一包一层 16px padding + 白色圆角卡片 wrapper。

**Tech Stack:** React 19、Tailwind v4、Tailwind CSS 变量（`[data-theme="haier"]`）、react-resizable-panels、Vite。

**Spec 引用：** `docs/specs/2026-04-14-haier-blue-frontend-redesign.md`

---

## 约定

- **工作目录：** `D:\86135\Desktop\myprojects\Claw\haier-search-fund\web\`
- **验证命令：**
  - 类型检查：`npm run lint`（= `tsc --noEmit`）
  - 本地预览：`npm run dev`（Vite 开在 `http://localhost:3000`）
- **提交风格：** 按任务粒度每完成一项单独提交，信息用 `feat:` / `refactor:` / `style:` 前缀 + 中文描述
- **色值全局映射（本次所有替换统一按此规则）：**
  - `#4d6cf8` → `#005AAA`
  - `rgba(77, 108, 248, X)` → `rgba(0, 90, 170, X)`（透明度 X 保持不变）
  - `#7b93ff`（渐变副色，仅在 Sidebar 和 MiddlePane 的渐变中出现）→ `#0077D4`（海尔蓝 lighten 20%）

---

## File Structure（本次改动文件汇总）

| 文件 | 职责 | 本计划改动 |
|---|---|---|
| `src/index.css` | 全局主题 token | 新增 `--brand-blue`/`--page-bg`/`--card-*`/`--text-on-blue*` 等 token；将 `--th-accent` 改为 `#005AAA`；其余色值全局替换 |
| `src/App.tsx` | 全局外壳 + 模块渲染 | 主容器背景改 `var(--page-bg)`；为非 Workspace 模块套 16px padding + 白色圆角卡 wrapper |
| `src/components/Sidebar.tsx` | 主导航 | 去玻璃态；底色改实色 `var(--brand-blue)`；logo 切白版；激活/hover/文字色统一白系 |
| `src/modules/Workspace/Workspace.tsx` | 三栏工作台 | 外层背景改 `var(--page-bg)`；三个 Panel wrapper 改白卡样式；Separator 加宽到 16px 透明拖拽区 |
| `src/modules/Login/Login.tsx` | 登录页 | 外层底色改 `var(--page-bg)`；卡片加 `rounded-2xl shadow` |
| `src/components/TodoList.tsx` | 待办列表 | 硬编码 `rgba(77,108,248,*)` 替换 |
| `src/components/artifact/FileView.tsx` | 文件预览组件 | 硬编码 `rgba(77,108,248,*)` 替换 |
| `src/modules/Workspace/MessageBubbles.tsx` | 消息气泡 | 硬编码 `rgba(77,108,248,*)` 替换 |
| `src/modules/Workspace/MiddlePane.tsx` | 对话区主面板 | 硬编码 `#4d6cf8` + `rgba(77,108,248,*)` 替换 |
| `src/modules/Workspace/ContextTab.tsx` | 上下文进度条 | 硬编码 `#4d6cf8` 渐变替换 |
| `src/modules/Workspace/RightPane.tsx` | 右侧产物/任务区 | 硬编码 `#4d6cf8` + `rgba(77,108,248,*)` 替换 |
| `src/modules/SkillsHub/BuilderView.tsx` | 技能编辑弹窗 | 硬编码 `rgba(77,108,248,*)` 替换 |

---

## Task 1：新增色彩 token + 全局值替换（index.css）

**Files:**
- Modify: `src/index.css`

- [ ] **Step 1.1：在 `[data-theme="haier"]` 块顶部新增品牌 token**

打开 `src/index.css`，定位到第 134 行 `[data-theme="haier"] {` 下面。在现有 `--th-bg-deep` 声明**之前**插入以下新 token：

```css
[data-theme="haier"] {
  /* ── 海尔品牌蓝 token（本次新增，作为全局单一来源）── */
  --brand-blue: #005AAA;
  --brand-blue-hover: #004A8F;
  --brand-blue-deep: #004088;
  --page-bg: linear-gradient(135deg, #005AAA 0%, #004088 100%);
  --card-bg: #ffffff;
  --card-border: rgba(0, 90, 170, 0.08);
  --card-shadow: 0 4px 16px rgba(0, 40, 90, 0.12);
  --text-on-blue: #ffffff;
  --text-on-blue-dim: rgba(255, 255, 255, 0.7);
  --text-primary: #1e2d6b;

  /* ── 以下为原有 token（保留，但色值已全局替换为海尔蓝派生）── */
  --th-bg-deep: #ffffff;
  ...（保留原有其余行不变）
```

- [ ] **Step 1.2：将文件内所有旧色值全局替换**

对 `src/index.css` 执行以下替换（使用 Edit 工具 `replace_all: true`）：

1. `#4d6cf8` → `#005AAA`
2. `rgba(77, 108, 248,` → `rgba(0, 90, 170,`
3. `rgba(77,108,248,` → `rgba(0,90,170,`（注意无空格变体，两种都要处理）

- [ ] **Step 1.3：类型检查**

```bash
cd web && npm run lint
```

Expected: 无 TypeScript 错误（CSS 改动不影响 ts）

- [ ] **Step 1.4：提交**

```bash
cd web && git add src/index.css
git commit -m "refactor(web): 新增海尔蓝 token + 全局替换旧色值 #4d6cf8 → #005AAA"
```

---

## Task 2：App 外壳 — 蓝渐变底 + 非 Workspace 模块白卡 wrapper

**Files:**
- Modify: `src/App.tsx`

- [ ] **Step 2.1：修改 App.tsx 主容器背景**

定位到 `App.tsx` 第 86 行的外层 `<div>`：

```tsx
<div className="flex h-screen w-full bg-zinc-950 text-zinc-50 overflow-hidden font-sans">
```

改为：

```tsx
<div className="flex h-screen w-full text-zinc-50 overflow-hidden font-sans" style={{ background: 'var(--page-bg)' }}>
```

- [ ] **Step 2.2：为非 Workspace 模块加 wrapper（padding + 白卡）**

定位到第 91-95 行 `modules.map(...)` 循环：

```tsx
{modules.map(([key, Module]) => (
  <div key={key} className="flex-1 flex flex-col overflow-hidden" style={{ display: activeModule === key ? 'flex' : 'none' }}>
    <Module />
  </div>
))}
```

替换为：

```tsx
{modules.map(([key, Module]) => {
  const isWorkspace = key === 'workspace';
  return (
    <div
      key={key}
      className="flex-1 flex flex-col overflow-hidden"
      style={{
        display: activeModule === key ? 'flex' : 'none',
        padding: isWorkspace ? 0 : '16px',
      }}
    >
      {isWorkspace ? (
        <Module />
      ) : (
        <div
          className="flex-1 flex flex-col overflow-hidden rounded-2xl"
          style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
        >
          <Module />
        </div>
      )}
    </div>
  );
})}
```

> **说明：** Workspace 自己内部做三白卡，不需要外层大白卡；其他五个模块（SkillsHub/Workflow/McpServices/Console）都套一个 16px padding 的蓝底容器 + 一张大白卡。

- [ ] **Step 2.3：AuthGuard loading 态底色也改蓝**

定位到第 41-45 行 `AuthGuard` 中 `if (loading)` 分支：

```tsx
return (
  <div className="flex min-h-screen items-center justify-center bg-zinc-950 text-zinc-50">
    <p className="text-zinc-400">正在检查登录状态...</p>
  </div>
);
```

改为：

```tsx
return (
  <div
    className="flex min-h-screen items-center justify-center text-white"
    style={{ background: 'var(--page-bg)' }}
  >
    <p className="text-white/70">正在检查登录状态...</p>
  </div>
);
```

- [ ] **Step 2.4：AnnouncementBar 在蓝底上的可读性**

第 62 行当前：

```tsx
<div className="bg-blue-900/50 border-b border-blue-800 px-4 py-2 text-sm text-blue-200 shrink-0">
```

改为（在蓝底上需要对比色）：

```tsx
<div
  className="px-4 py-2 text-sm text-white shrink-0"
  style={{ background: 'rgba(255,255,255,0.12)', borderBottom: '1px solid rgba(255,255,255,0.15)' }}
>
```

- [ ] **Step 2.5：类型检查**

```bash
cd web && npm run lint
```

- [ ] **Step 2.6：提交**

```bash
cd web && git add src/App.tsx
git commit -m "feat(web): App 外壳改蓝渐变底 + 非 Workspace 模块白卡 wrapper"
```

---

## Task 3：Sidebar — 实色蓝 + 白字 + 白 logo

**Files:**
- Modify: `src/components/Sidebar.tsx`

- [ ] **Step 3.1：外层容器去玻璃态，改实色蓝**

定位到第 29 行：

```tsx
<div className={`${expanded ? 'w-48' : 'w-16'} transition-all duration-300 ease-in-out flex flex-col items-center py-4 z-50 overflow-hidden shrink-0 backdrop-blur-[20px]`} style={{ background: 'var(--glass-bg, rgba(255,255,255,0.6))', boxShadow: '1px 0 0 var(--glass-border, rgba(77,108,248,0.08))' }}>
```

替换为：

```tsx
<div
  className={`${expanded ? 'w-48' : 'w-16'} transition-all duration-300 ease-in-out flex flex-col items-center py-4 z-50 overflow-hidden shrink-0`}
  style={{ background: 'var(--brand-blue)' }}
>
```

> 变化：去掉 `backdrop-blur-[20px]`、去掉 `boxShadow` 右分隔线；背景从半透白改为实色 `var(--brand-blue)`。

- [ ] **Step 3.2：logo 改白版 + 收起态去渐变 "G" 块**

定位到第 30-43 行 logo 区域：

```tsx
<div className="mb-8 flex items-center justify-center w-full px-2">
  {expanded ? (
    <img
      src="/logo-blue.png"
      alt="海尔集团"
      className="h-7 w-auto select-none"
      draggable={false}
    />
  ) : (
    <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 shadow-md" style={{ background: 'linear-gradient(135deg, #4d6cf8, #7b93ff)' }}>
      <span className="font-bold text-white text-sm">G</span>
    </div>
  )}
</div>
```

替换为：

```tsx
<div className="mb-8 flex items-center justify-center w-full px-2">
  <img
    src="/logo-white.png"
    alt="海尔集团"
    className={`${expanded ? 'h-7' : 'h-6'} w-auto select-none`}
    draggable={false}
  />
</div>
```

> 展开/收起都显示白版 logo，仅尺寸不同，去掉 "G" 字渐变块。

- [ ] **Step 3.3：菜单按钮激活/非激活/hover 态改白系**

定位到第 53-58 行菜单 `<button>` 的 className 三目：

```tsx
className={`flex items-center w-full p-2 rounded-lg transition-all ${
  isActive
    ? 'bg-indigo-600/20 text-indigo-400 border-l-[3px] border-indigo-500 pl-[5px]'
    : 'text-zinc-400 hover:bg-white/40 hover:text-zinc-100 border-l-[3px] border-transparent pl-[5px]'
}`}
```

改为：

```tsx
className={`flex items-center w-full p-2 rounded-lg transition-all ${
  isActive
    ? 'text-white border-l-[3px] border-white pl-[5px]'
    : 'text-white/70 hover:text-white border-l-[3px] border-transparent pl-[5px]'
}`}
style={isActive ? { background: 'rgba(255,255,255,0.15)' } : undefined}
```

> 把 inline style 和 className 分开：激活态用白色 15% 作为蒙层，非激活 hover 时单独加一层 inline `hover:bg-white/10`——Tailwind 不支持原生 inline hover，所以加一个条件：

再把上述 `className` 的 `text-white/70 hover:text-white` 后面接 `hover:bg-white/10`：

```tsx
className={`flex items-center w-full p-2 rounded-lg transition-all ${
  isActive
    ? 'text-white border-l-[3px] border-white pl-[5px]'
    : 'text-white/70 hover:text-white hover:bg-white/10 border-l-[3px] border-transparent pl-[5px]'
}`}
style={isActive ? { background: 'rgba(255,255,255,0.15)' } : undefined}
```

- [ ] **Step 3.4：收起按钮改白系**

定位到第 74 行折叠按钮 className：

```tsx
className="flex items-center w-full p-2 rounded-lg text-zinc-400 hover:bg-white/40 hover:text-zinc-100 transition-colors"
```

改为：

```tsx
className="flex items-center w-full p-2 rounded-lg text-white/70 hover:bg-white/10 hover:text-white transition-colors"
```

- [ ] **Step 3.5：用户信息区改白字 + 去玻璃分割线 + logout 去红色**

定位到第 83 行用户信息 div：

```tsx
<div className="flex items-center w-full p-2 pt-4" style={{ boxShadow: '0 -1px 0 var(--glass-border, rgba(77,108,248,0.08))' }}>
```

改为：

```tsx
<div className="flex items-center w-full p-2 pt-4" style={{ borderTop: '1px solid rgba(255,255,255,0.15)' }}>
```

定位到第 90-91 行用户名 + 角色 span：

```tsx
<span className="text-sm font-medium text-zinc-200 truncate">{user?.display_name ?? '未登录'}</span>
<span className="text-xs text-zinc-400 truncate">{user?.role ?? ''}</span>
```

改为：

```tsx
<span className="text-sm font-medium text-white truncate">{user?.display_name ?? '未登录'}</span>
<span className="text-xs text-white/60 truncate">{user?.role ?? ''}</span>
```

定位到第 94-95 行 logout 按钮：

```tsx
className="p-1.5 rounded-md text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition-colors shrink-0 ml-1"
```

改为：

```tsx
className="p-1.5 rounded-md text-white/60 hover:text-white hover:bg-white/20 transition-colors shrink-0 ml-1"
```

- [ ] **Step 3.6：类型检查**

```bash
cd web && npm run lint
```

- [ ] **Step 3.7：提交**

```bash
cd web && git add src/components/Sidebar.tsx
git commit -m "feat(web): Sidebar 改实色海尔蓝 + 白字 + 白版 logo"
```

---

## Task 4：Workspace — 三白卡浮岛 + 16px 拖拽缝

**Files:**
- Modify: `src/modules/Workspace/Workspace.tsx`

- [ ] **Step 4.1：外层容器改蓝渐变底 + 16px padding**

定位到第 77 行：

```tsx
<div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950 relative" style={{ background: 'var(--th-page-gradient, #fff)' }}>
```

替换为：

```tsx
<div className="flex-1 flex flex-col h-full overflow-hidden relative" style={{ background: 'var(--page-bg)', padding: '16px' }}>
```

- [ ] **Step 4.2：移动端 overlay 抽屉面板 wrapper 改白卡**

定位到第 102 行（左抽屉）：

```tsx
<div className="fixed inset-y-0 left-0 z-50 w-80 flex flex-col shrink-0" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
```

改为：

```tsx
<div className="fixed inset-y-0 left-0 z-50 w-80 flex flex-col shrink-0" style={{ background: 'var(--card-bg)' }}>
```

第 133 行（右抽屉）同样处理：

```tsx
<div className="fixed inset-y-0 right-0 z-50 w-96 flex flex-col shrink-0" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
```

改为：

```tsx
<div className="fixed inset-y-0 right-0 z-50 w-96 flex flex-col shrink-0" style={{ background: 'var(--card-bg)' }}>
```

- [ ] **Step 4.3：桌面端左 Panel wrapper 改白卡样式**

定位到第 146 行：

```tsx
<div className="h-full flex flex-col overflow-hidden" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
```

替换为：

```tsx
<div
  className="h-full flex flex-col overflow-hidden rounded-2xl"
  style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
>
```

- [ ] **Step 4.4：桌面端右 Panel wrapper 同样改白卡**

定位到第 188 行：

```tsx
<div className="h-full flex flex-col overflow-hidden" style={{ background: 'var(--glass-bg-strong, #fff)' }}>
```

替换为：

```tsx
<div
  className="h-full flex flex-col overflow-hidden rounded-2xl"
  style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
>
```

- [ ] **Step 4.5：中间 Panel 的内容容器也包白卡**

定位到第 166-180 行：

```tsx
<Panel id="middle" minSize="20%">
  <div className="h-full flex flex-col min-w-0">
    <MiddlePane
      ...
    />
  </div>
</Panel>
```

替换为：

```tsx
<Panel id="middle" minSize="20%">
  <div
    className="h-full flex flex-col min-w-0 overflow-hidden rounded-2xl"
    style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}
  >
    <MiddlePane
      ...
    />
  </div>
</Panel>
```

> 保留内部的 `<MiddlePane>` 参数原样。

- [ ] **Step 4.6：Separator 加宽到 16px 透明拖拽区**

定位到第 160-162 行（左右栏间第一个 Separator）：

```tsx
<Separator className="w-1 hover:w-1.5 bg-transparent hover:bg-[rgba(77,108,248,0.2)] transition-all cursor-col-resize group flex items-center justify-center">
  <div className="w-px h-8 bg-[rgba(77,108,248,0.15)] group-hover:bg-[rgba(77,108,248,0.4)] rounded-full transition-colors" />
</Separator>
```

替换为：

```tsx
<Separator className="w-4 bg-transparent transition-all cursor-col-resize group flex items-center justify-center">
  <div className="w-0.5 h-8 bg-transparent group-hover:bg-white/50 rounded-full transition-colors" />
</Separator>
```

定位到第 184-186 行（中右栏间第二个 Separator），同样替换为上面的版本。

> 核心变化：宽度从 `w-1`(4px) 加宽到 `w-4`(16px) 形成"蓝底露出"的缝隙；内部手柄线默认透明，只有 hover 拖拽时才显示白色半透明竖条。

- [ ] **Step 4.7：类型检查**

```bash
cd web && npm run lint
```

- [ ] **Step 4.8：提交**

```bash
cd web && git add src/modules/Workspace/Workspace.tsx
git commit -m "feat(web): Workspace 改三白卡浮岛 + 16px 拖拽缝"
```

---

## Task 5：Login — 蓝渐变底 + 圆角白卡

**Files:**
- Modify: `src/modules/Login/Login.tsx`

- [ ] **Step 5.1：外层底色改蓝渐变 + 卡片加圆角阴影**

定位到第 27-28 行：

```tsx
<div className="flex min-h-screen items-center justify-center bg-zinc-950">
  <div className="w-full max-w-sm space-y-6 rounded-lg border border-zinc-800 p-8 shadow-sm">
```

替换为：

```tsx
<div className="flex min-h-screen items-center justify-center" style={{ background: 'var(--page-bg)' }}>
  <div className="w-full max-w-sm space-y-6 rounded-2xl p-8" style={{ background: 'var(--card-bg)', boxShadow: 'var(--card-shadow)' }}>
```

> Login 卡本身内部样式（标题、输入框、按钮）由 `index.css` 的主题 token 自动接管，无需改。

- [ ] **Step 5.2：类型检查**

```bash
cd web && npm run lint
```

- [ ] **Step 5.3：提交**

```bash
cd web && git add src/modules/Login/Login.tsx
git commit -m "feat(web): 登录页改蓝渐变底 + 圆角白卡"
```

---

## Task 6：扫尾 — 其他组件硬编码色值清理

**说明：** 这批文件里的 `rgba(77,108,248,*)` 和 `#4d6cf8` 都是工作区内部的渲染细节，本次统一按全局映射替换，不改结构逻辑。每项改完后统一提交一次。

**Files:**
- Modify: `src/components/TodoList.tsx`
- Modify: `src/components/artifact/FileView.tsx`
- Modify: `src/modules/Workspace/MessageBubbles.tsx`
- Modify: `src/modules/Workspace/MiddlePane.tsx`
- Modify: `src/modules/Workspace/ContextTab.tsx`
- Modify: `src/modules/Workspace/RightPane.tsx`
- Modify: `src/modules/SkillsHub/BuilderView.tsx`

- [ ] **Step 6.1：对 7 个文件分别执行批量替换**

对每个文件，依次执行以下三个 `replace_all` 替换：

1. `#4d6cf8` → `#005AAA`
2. `#7b93ff` → `#0077D4`
3. `rgba(77, 108, 248,` → `rgba(0, 90, 170,`
4. `rgba(77,108,248,` → `rgba(0,90,170,`

> **注意**：每个文件逐一处理（Edit `replace_all: true`），不要用脚本批量跑——因为个别文件里可能还含 `'var(--glass-border, rgba(77,108,248,0.08))'` 这种 fallback 字面量，需要一起替换，但其他上下文保持不变。

- [ ] **Step 6.2：验证无残留**

```bash
cd web && grep -rn --include='*.tsx' --include='*.ts' --include='*.css' -E '(#4d6cf8|#7b93ff|rgba\(77,\s*108,\s*248)' src
```

Expected: 无输出（所有硬编码已清理）

- [ ] **Step 6.3：类型检查**

```bash
cd web && npm run lint
```

- [ ] **Step 6.4：提交**

```bash
cd web && git add src/components/TodoList.tsx src/components/artifact/FileView.tsx src/modules/Workspace/MessageBubbles.tsx src/modules/Workspace/MiddlePane.tsx src/modules/Workspace/ContextTab.tsx src/modules/Workspace/RightPane.tsx src/modules/SkillsHub/BuilderView.tsx
git commit -m "refactor(web): 清理散落组件中的旧紫靛色硬编码"
```

---

## Task 7：视觉走查 + 终检

**Files:** 无代码改动（仅验证）

- [ ] **Step 7.1：启动开发服务器**

```bash
cd web && npm run dev
```

打开浏览器访问 `http://localhost:3000`。

- [ ] **Step 7.2：按 spec §9 清单逐项视觉检查**

检查项：

- [ ] 侧栏底色是纯海尔蓝 `#005AAA`，无半透白玻璃态
- [ ] 侧栏 logo 是白色版（展开态显示完整 Haier 字样，收起态显示小号版）
- [ ] 侧栏菜单项：激活项白字 + 左侧 3px 白竖条 + 15% 白蒙层；非激活 70% 白字，hover 时亮到 100% 白 + 10% 白蒙层底
- [ ] 侧栏底部头像区分割线是半透白（不是玻璃态蓝）
- [ ] 页面整体底是海尔蓝渐变（左上到右下 `#005AAA → #004088`）
- [ ] Workspace 三白卡之间有明显 16px 缝隙，蓝底透出；卡本身纯白圆角 + 软阴影
- [ ] 拖拽 Workspace 分隔条功能正常，hover 时在缝隙中央显示一根半透明白色竖条手柄
- [ ] SkillsHub / Workflow / McpServices / Console 四个模块：内容落在一张大白卡里，卡四边离蓝底 16px
- [ ] 登录页（未登录状态）：白卡居中浮在蓝渐变底上
- [ ] 所有按钮/链接的 hover/focus 环是海尔蓝系（不是紫靛）
- [ ] MessageBubbles、TodoList、FileView 等内嵌组件在白卡内显示正常，边框/背景色都是海尔蓝派生

- [ ] **Step 7.3：确认无 `#4d6cf8` / `rgba(77, 108, 248)` / `#7b93ff` 残留**

```bash
cd web && grep -rn --include='*.tsx' --include='*.ts' --include='*.css' --include='*.html' -E '(#4d6cf8|#7b93ff|rgba\(77,\s*108,\s*248|logo-blue\.png)' src index.html
```

Expected: 无任何匹配（`logo-blue.png` 也应没被引用）

- [ ] **Step 7.4：构建验证**

```bash
cd web && npm run build
```

Expected: 构建成功，无报错；`dist/` 中生成新产物。

- [ ] **Step 7.5：如果 Step 7.2 有不符项，返回对应 Task 修补并补提交**

> 常见遗漏点：某个模块内部用了 `text-indigo-*` / `bg-indigo-*` Tailwind 类，被 `index.css` 自动映射到 `--th-accent`（已是海尔蓝），理论上不用再改——但如果视觉上仍然偏紫，检查是否有被硬编码覆盖。

---

## 总体检查表

- [ ] Task 1 完成并提交（index.css token）
- [ ] Task 2 完成并提交（App.tsx 外壳）
- [ ] Task 3 完成并提交（Sidebar 实色蓝）
- [ ] Task 4 完成并提交（Workspace 三白卡）
- [ ] Task 5 完成并提交（Login 蓝底）
- [ ] Task 6 完成并提交（散落组件清理）
- [ ] Task 7 视觉走查通过
- [ ] 全部 `npm run lint` + `npm run build` 通过
