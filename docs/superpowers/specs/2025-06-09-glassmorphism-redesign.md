# Workspace Glassmorphism 视觉升级 + 可拖拽面板

## 现状分析

项目已有 `[data-theme="haier"]` 主题系统（`index.css` + `useTheme.ts`），通过 CSS `!important` 覆盖将 Tailwind zinc/indigo 暗色类映射为蓝白色：

- `bg-zinc-950` → `#ffffff`，`bg-zinc-900` → `#f5f8ff`，`bg-zinc-800` → `#edf1fc`
- `text-zinc-50/100/200` → `#1e2d6b`，`text-zinc-300` → `#4a5a8a`，`text-zinc-400/500` → `#5c6ea8`
- `bg-indigo-*` / `text-indigo-*` → `#4d6cf8` (Haier 蓝)

**当前覆盖率约 70%**，以下类未覆盖（共 30+ 处使用）：

| 未覆盖类 | 出现次数 | 需新增覆盖 |
|----------|---------|-----------|
| `text-zinc-600` | 5+ | `#7c8fa8` |
| `bg-zinc-800/30`, `/40` | 3+ | `color-mix` 半透明 |
| `bg-zinc-700/50`, `bg-zinc-600/50` | 2+ | 映射到 elevated 变体 |
| `border-zinc-800/30`, `/60` | 2+ | `color-mix` 半透明 |
| `hover:bg-zinc-800/30`, `/50` | 3+ | 悬停半透明 |
| `hover:bg-indigo-500/10` | 3+ | accent-dim |
| `hover:text-indigo-300` | 2+ | accent |
| `focus:border-indigo-500` | 2+ | accent |
| `bg-zinc-600` | 1 | 管道阶段按钮 |
| `hover:bg-zinc-600/50` | 1 | MarkdownContent |
| `hover:text-zinc-200` | 5+ | text-primary |
| `text-zinc-700` | 1 | RightPane |

## 设计目标

在已有蓝白主题基础上做**增量升级**：

1. **毛玻璃效果**（限制在 2 层以内避免性能问题）
2. **柔和渐变背景**替代纯色
3. **阴影替代硬边框**分隔区域
4. **圆润边角**提升
5. **可拖拽三栏面板**
6. **补全未覆盖的 30% CSS 类**

## 具体改动

### 第一步：补全主题覆盖 (`index.css`)

在 `[data-theme="haier"]` 块中新增：

```css
/* ── 缺失覆盖补全 ── */
.text-zinc-600 { color: #7c8fa8 !important; }
.text-zinc-700 { color: #6b7a99 !important; }
.bg-zinc-600 { background-color: #c8d0e4 !important; }
.bg-zinc-800\/30 { background-color: color-mix(in srgb, var(--th-bg-elevated) 30%, transparent) !important; }
.bg-zinc-800\/40 { background-color: color-mix(in srgb, var(--th-bg-elevated) 40%, transparent) !important; }
.bg-zinc-700\/50 { background-color: color-mix(in srgb, var(--th-bg-elevated) 70%, transparent) !important; }
.bg-zinc-600\/50 { background-color: color-mix(in srgb, var(--th-bg-elevated) 60%, transparent) !important; }
.border-zinc-800\/30 { border-color: color-mix(in srgb, var(--th-border) 30%, transparent) !important; }
.border-zinc-800\/60 { border-color: color-mix(in srgb, var(--th-border) 60%, transparent) !important; }
.hover\:bg-zinc-800\/30:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 30%, transparent) !important; }
.hover\:bg-zinc-800\/50:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 50%, transparent) !important; }
.hover\:bg-zinc-600\/50:hover { background-color: color-mix(in srgb, var(--th-bg-elevated) 60%, transparent) !important; }
.hover\:text-zinc-200:hover { color: var(--th-text-primary) !important; }
.hover\:text-indigo-300:hover { color: var(--th-accent) !important; }
.hover\:bg-indigo-500\/10:hover { background-color: var(--th-accent-dim) !important; }
.focus\:border-indigo-500:focus { border-color: var(--th-accent) !important; }
```

### 第二步：Glassmorphism 层（`index.css` 新增）

新增全局 glassmorphism 工具类，通过主题块控制是否生效：

```css
/* ── Glassmorphism 效果层 ── */
[data-theme="haier"] {
  /* 页面级渐变背景 — 应用在 Workspace 容器上 */
  --th-page-gradient: linear-gradient(135deg, #f0f4ff 0%, #e8eeff 40%, #f5f8ff 100%);

  /* 毛玻璃变量 */
  --glass-bg: rgba(255, 255, 255, 0.6);
  --glass-bg-strong: rgba(255, 255, 255, 0.8);
  --glass-blur: 20px;
  --glass-border: rgba(77, 108, 248, 0.08);
  --glass-shadow: 0 8px 32px rgba(77, 108, 248, 0.08);
  --glass-shadow-sm: 0 2px 8px rgba(77, 108, 248, 0.06);

  /* 阴影替代硬边框 */
  --th-divider-shadow: 0 1px 0 rgba(77, 108, 248, 0.06);

  /* 全局圆角提升 */
  --radius: 0.75rem;
}
```

**毛玻璃仅应用在 2 个位置**（性能考虑）：
1. **Sidebar** — 悬浮在渐变背景上的毛玻璃导航
2. **聊天输入框区域** — 底部浮起的毛玻璃输入条

其余区域用 `--glass-bg-strong`（高不透明度白色）+ 阴影模拟类似效果，无 `backdrop-filter` 开销。

### 第三步：组件级改动

以下改动通过**直接修改组件的 `className`** 实现（不是 CSS 覆盖，因为 `backdrop-filter` 等属性无法通过类名覆盖注入）：

#### 3.1 Workspace.tsx — 渐变背景容器 + 可拖拽面板

- 外层容器 `bg-zinc-950` → 添加内联 `style={{ background: 'var(--th-page-gradient, #fff)' }}`
- 用 `react-resizable-panels` 替换固定 flex 布局：
  - `PanelGroup direction="horizontal"`
  - 左面板 `Panel defaultSize={20} minSize={15} maxSize={35}`
  - 中面板 `Panel minSize={40}`
  - 右面板 `Panel defaultSize={20} minSize={15} maxSize={35}`
  - `PanelResizeHandle` 样式：4px 宽，透明默认，hover 时 `bg-blue-400/30` + `cursor-col-resize`
- 面板尺寸通过 `onLayout` + `localStorage` 持久化
- 保留移动端 overlay 模式（`PanelGroup` 仅在 `lg+` 生效）

#### 3.2 Sidebar.tsx — 毛玻璃导航（唯一使用 backdrop-filter 的主体）

- 背景：`bg-zinc-900` → `bg-white/60 backdrop-blur-xl`
- 右边框：`border-r border-zinc-800` → `shadow-[1px_0_0_rgba(77,108,248,0.06)]`（阴影替代边框）
- Logo：添加 `bg-gradient-to-br from-[#4d6cf8] to-[#7b93ff]`
- 活跃项：加左侧 3px 蓝色指示条 `border-l-3 border-indigo-500`
- hover：`hover:bg-white/40` 替代 `hover:bg-zinc-800`

#### 3.3 MiddlePane.tsx — 聊天区

- 顶栏：`border-b border-zinc-800` → `shadow-[var(--th-divider-shadow)]`（阴影替代边框）
- 用户气泡：添加 `bg-[rgba(77,108,248,0.04)]` 淡蓝底色
- AI 气泡：`bg-white shadow-[var(--glass-shadow-sm)]` 微浮起
- 输入区域（**第 2 个 backdrop-filter 位置**）：
  - 底部容器：`bg-white/70 backdrop-blur-lg`
  - 输入框：`border-[rgba(77,108,248,0.12)]` + `focus:border-[#4d6cf8] focus:ring-1 focus:ring-[#4d6cf8]/20`
  - 发送按钮：`bg-gradient-to-br from-[#4d6cf8] to-[#7b93ff] shadow-md`

#### 3.4 LeftPane.tsx — 会话/上下文面板

- 面板背景：已是 `bg-zinc-900/50`，主题映射后为半透明蓝白，无需改
- 会话卡片：选中态加 `ring-1 ring-[var(--th-accent-border)]` 描边
- 进度条填充：`bg-indigo-500` → `bg-gradient-to-r from-[#4d6cf8] to-[#7b93ff]`
- 分区标题：加 `tracking-wider` 字间距

#### 3.5 RightPane.tsx — 产物/引用面板

- 与 LeftPane 对称处理：阴影替代左边框
- Tab 切换器圆角提升
- 产物卡片加微阴影

#### 3.6 子组件适配（样式微调，不改结构）

| 组件 | 改动 |
|------|------|
| `ToolTrace.tsx` | 工具调用条：加圆角 + 微阴影，去除硬边框 |
| `MarkdownContent.tsx` | 代码块背景调为 `var(--th-bg-elevated)`，复制按钮样式统一 |
| `StagePipeline.tsx` | 阶段按钮边框柔化 |
| `ProjectSelector.tsx` | 下拉框样式统一 |
| `ConfirmDialog.tsx` | 弹窗加 `shadow-xl` + 圆角提升 |
| `WorkspaceMembersModal.tsx` | 同 ConfirmDialog 处理 |
| `ArtifactRenderer.tsx` | 容器卡片阴影统一 |
| `EchartsView.tsx` | 工具栏按钮样式统一 |
| `TableView.tsx` | 表格边框柔化 |
| `MermaidView.tsx` | 同 EchartsView |
| `FileView.tsx` | 文件预览卡片阴影/边框统一 |

### 第四步：shadcn/ui 基础组件

不直接改 `components/ui/` 的源文件。通过主题变量控制：

- `--radius` 已在主题层提升到 `0.75rem`，所有 shadcn 组件自动继承
- `--border`、`--input`、`--ring` 等 shadcn 变量已通过 `:root` / `.dark` 定义
- 需在 `[data-theme="haier"]` 中覆盖这些 shadcn 变量：

```css
[data-theme="haier"] {
  --background: #ffffff;
  --foreground: #1e2d6b;
  --card: #ffffff;
  --card-foreground: #1e2d6b;
  --border: rgba(77, 108, 248, 0.12);
  --input: rgba(77, 108, 248, 0.12);
  --ring: #4d6cf8;
  --muted: #f5f8ff;
  --muted-foreground: #5c6ea8;
  --accent: #edf1fc;
  --accent-foreground: #1e2d6b;
}
```

## 性能考虑

- `backdrop-filter: blur()` 严格限制在 2 层：Sidebar + 聊天输入区
- 其余"毛玻璃感"通过 `rgba` 高不透明度白色 + 阴影模拟
- `react-resizable-panels` 使用 CSS resize，无 JS 动画循环
- 不新增任何 `setInterval` / `requestAnimationFrame`

## 完整受影响文件清单

| 文件 | 改动类型 |
|------|---------|
| `package.json` | 新增 `react-resizable-panels` |
| `index.css` | 补全覆盖 + glassmorphism 变量 + shadcn 变量覆盖 |
| `Workspace.tsx` | 渐变背景 + PanelGroup 可拖拽布局 |
| `Sidebar.tsx` | 毛玻璃背景 + 渐变 logo + 活跃指示条 |
| `MiddlePane.tsx` | 气泡样式 + 输入区毛玻璃 + 阴影替代边框 |
| `LeftPane.tsx` | 卡片描边 + 渐变进度条 |
| `RightPane.tsx` | 阴影替代边框 + 卡片样式 |
| `ToolTrace.tsx` | 圆角 + 微阴影 |
| `MarkdownContent.tsx` | 代码块背景 |
| `StagePipeline.tsx` | 按钮边框柔化 |
| `ProjectSelector.tsx` | 下拉框统一 |
| `ConfirmDialog.tsx` | 弹窗阴影 + 圆角 |
| `WorkspaceMembersModal.tsx` | 同上 |
| `ArtifactRenderer.tsx` | 容器阴影 |
| `EchartsView.tsx` | 工具栏样式 |
| `TableView.tsx` | 表格边框 |
| `MermaidView.tsx` | 容器样式 |
| `FileView.tsx` | 文件预览样式 |

共 **18 个文件**，均为纯样式改动（除 Workspace.tsx 涉及布局结构变更）。
