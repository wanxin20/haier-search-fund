# 海尔蓝前端主题重设计方案

> 日期：2026-04-14
> 状态：待实施
> 范围：web/src 前端主题 + 布局调整

## 1. 设计目标

将前端整体视觉从当前的"浅灰底 + 紫靛色(#4d6cf8)玻璃态"切换为**海尔品牌蓝(#005AAA)底 + 白色浮岛**风格，参考 NotebookLM 的"左中右三区留缝隙、纯白卡片"布局语言。

## 2. 方案选型

采用**方案 A（Workspace 三白岛 + 其他模块大白卡）**：

- **Workspace**：三个白色浮岛（左/中/右），卡间留 16px 缝隙，蓝底透出
- **其他模块**（技能中心 / 工作流 / MCP 服务 / 控制台）：内容包在一张大白卡里，四边留蓝底边距
- **侧栏**：纯 #005AAA 实色背景，白色文字/图标

配色方向采用**方案 C（渐变蓝底）**：侧栏纯 #005AAA，页面底 135° 渐变 #005AAA → #004088。

## 3. 色彩 Token 定义

在 `index.css` 的 `[data-theme="haier"]` 中定义，全站单一来源：

| Token | 值 | 用途 |
|-------|-----|------|
| `--brand-blue` | `#005AAA` | 品牌锚点：侧栏背景、主按钮、高亮、焦点环 |
| `--brand-blue-hover` | `#004A8F` | 按钮 hover、侧栏激活态底色 |
| `--brand-blue-deep` | `#004088` | 页面背景渐变深端 |
| `--page-bg` | `linear-gradient(135deg, #005AAA 0%, #004088 100%)` | 页面大底 |
| `--card-bg` | `#ffffff` | 浮岛白卡背景 |
| `--card-border` | `rgba(0, 90, 170, 0.08)` | 白卡内部分割线 |
| `--card-shadow` | `0 4px 16px rgba(0, 40, 90, 0.12)` | 白卡漂浮阴影 |
| `--text-on-blue` | `#ffffff` | 蓝底上主文字（侧栏菜单） |
| `--text-on-blue-dim` | `rgba(255, 255, 255, 0.7)` | 蓝底上次要文字 |
| `--text-primary` | `#1E2D6B` | 白卡内主文字（沿用现有深蓝黑） |

同时将所有硬编码的 `#4d6cf8` / `rgba(77, 108, 248, ...)` 替换为对应 `var(--brand-blue)` 系列。

## 4. 整体骨架

```
┌──────────────────────────────────────────────────┐
│  渐变蓝底（整页 --page-bg）                       │
│  ┌────────┐ ┌──────────────────────────────────┐ │
│  │        │ │                                  │ │
│  │ 侧栏   │ │  模块内容区（白卡或三白岛）      │ │
│  │#005AAA │ │  16px 圆角 + 软阴影              │ │
│  │ 实色   │ │                                  │ │
│  │        │ │                                  │ │
│  └────────┘ └──────────────────────────────────┘ │
│     ↑ 侧栏与白卡之间 16px 缝隙                    │
└──────────────────────────────────────────────────┘
```

关键度量：

- 主内容区四边外边距：16px
- 侧栏宽度不变（展开 192px / 收起 64px）
- 侧栏与主区缝隙：16px
- 白卡圆角：16px（`rounded-2xl`）
- 白卡阴影：`0 4px 16px rgba(0, 40, 90, 0.12)`

## 5. 模块级设计

### 5.1 侧栏（Sidebar.tsx）

```
┌──────────────┐
│ [logo-white] │  ← 切换为 /logo-white.png
│              │
│ ▌工作区      │  ← 激活：纯白文字 + 左侧 3px 白色竖条
│  技能中心    │     + rgba(255,255,255,0.15) 蒙层底
│  工作流      │  ← 非激活：rgba(255,255,255,0.7) 文字
│  MCP 服务    │     hover: rgba(255,255,255,0.1) 底
│  控制台      │
│ ─────────── │
│  收起        │  ← 收起态：小号白 logo（去掉渐变 "G" 字块）
│ [头像] 姓名  │  ← 白字
└──────────────┘
  纯 #005AAA 背景（去除 backdrop-blur glassmorphism）
```

主要改动：

- 底色：去除 `backdrop-blur-[20px]` 和 `--glass-bg`，改为纯 `var(--brand-blue)` 实色
- Logo：`logo-blue.png` → `logo-white.png`
- 文字/图标：统一白色系（激活纯白，非激活 70% 白）
- 激活指示：`bg-indigo-600/20 border-indigo-500` → `rgba(255,255,255,0.15) + 白色 border-l`
- 收起态：渐变 "G" 块 → 小号白色 logo 图标
- 退出按钮 hover：去红色，改为 `rgba(255,255,255,0.2)`

### 5.2 Workspace 三区（Workspace.tsx）

```
┌────────────────────────────────────────────────┐
│ (主区域 = 蓝渐变底 --page-bg)                   │
│                                                │
│ ┌────────┐  ┌──────────────┐  ┌─────────────┐ │
│ │ 左栏   │  │  中栏        │  │  右栏       │ │
│ │ 文件/  │  │  对话        │  │  任务轨迹/  │ │
│ │ 会话   │  │              │  │  产物       │ │
│ │(白卡)  │  │  (白卡)      │  │  (白卡)     │ │
│ └────────┘  └──────────────┘  └─────────────┘ │
│     ↑ 卡间缝隙 16px，蓝底透出，无 Separator 线  │
└────────────────────────────────────────────────┘
```

主要改动：

- 外层容器：`bg-zinc-950` + `var(--th-page-gradient)` → `var(--page-bg)`
- 每个 Panel 的 wrapper div：去除 `var(--glass-bg-strong)` inline style，改为 `bg-white rounded-2xl shadow-[var(--card-shadow)]`
- `<Separator>`：`w-1`(4px) → `w-4`(16px) 透明拖拽区，去除 1px 线；hover 时显示 `32px × 2px` 半透明白色手柄指示（`rgba(255,255,255,0.5)`）
- 拖拽能力保留，仅视觉更克制

**注意**：`--glass-bg-strong` inline style 在 `Workspace.tsx` 的 wrapper div 上（不是在 LeftPane/RightPane 内部），修改定位在 `Workspace.tsx`。

### 5.3 其他模块（SkillsHub / Workflow / McpServices / Console）

统一规则——外层蓝底 + 内层大白卡：

```
┌──────────────────────────────────────┐
│ (蓝底，16px padding)                 │
│ ┌──────────────────────────────────┐ │
│ │                                  │ │
│ │  模块原有内容（不改内部结构）    │ │
│ │                                  │ │
│ │  bg-white rounded-2xl shadow     │ │
│ └──────────────────────────────────┘ │
└──────────────────────────────────────┘
```

实现方式：在 `App.tsx` 的 `<main>` 中，为非 Workspace 模块的容器 div 统一加 wrapper（`p-4` + 子元素 `bg-white rounded-2xl shadow-[var(--card-shadow)] overflow-hidden`）。Workspace 走特殊分支，不加单卡 wrapper。

### 5.4 登录页（Login.tsx）

- 外层 `bg-zinc-950` → `background: var(--page-bg)` 渐变蓝底
- 登录白卡自然落在"蓝底+白浮岛"的视觉语言中，无需额外调整卡片样式

## 6. 文件变更清单

| 文件 | 改动内容 |
|------|----------|
| `src/index.css` | 新增 color tokens；重写 `[data-theme="haier"]` 中所有 `#4d6cf8` / `rgba(77,108,248,...)` 为 `var(--brand-blue)` 系列 |
| `src/components/Sidebar.tsx` | logo 换白版；底色改实色 `--brand-blue`；去除 glassmorphism；文字/图标/激活态改白色系 |
| `src/modules/Workspace/Workspace.tsx` | 外层背景改 `--page-bg`；三个 Panel wrapper 改白卡样式（去除 `--glass-bg-strong`）；Separator 加宽到 16px 透明拖拽区 |
| `src/App.tsx` | 主容器背景改 `--page-bg`；为非 Workspace 模块加 16px padding + 大白卡 wrapper |
| `src/modules/Login/Login.tsx` | 底色 `bg-zinc-950` → `var(--page-bg)` |

## 7. 不在范围内

- 不改动各模块内部的业务布局/交互逻辑
- 不改 markdown prose、代码高亮等内容样式
- 不做深色模式切换（当前仅 haier 单主题）
- 不改动后端 API

## 8. 实施顺序

1. **Step 1**：`index.css` — 定义 token + 全局替换 `#4d6cf8`
2. **Step 2**：`App.tsx` — 主容器背景 + 模块 wrapper
3. **Step 3**：`Sidebar.tsx` — 品牌蓝实色侧栏
4. **Step 4**：`Workspace.tsx` — 三白岛 + 宽 Separator
5. **Step 5**：`Login.tsx` — 登录页底色
6. **Step 6**：整体走查，修复遗漏的 `#4d6cf8` 硬编码和 glass 残留样式

## 9. 视觉审查要点

- [ ] 侧栏在展开/收起两态下 logo 和文字颜色均为白色系
- [ ] Workspace 三卡间缝隙均匀，蓝底透出
- [ ] Separator 拖拽功能正常，hover 有白色手柄指示
- [ ] 其他模块内容在白卡内显示正常，无溢出
- [ ] 登录页在蓝渐变底上白卡居中
- [ ] 所有按钮/链接的 hover/focus 态使用 `--brand-blue` 系列色
- [ ] 无残留的 `#4d6cf8` / `rgba(77, 108, 248)` 硬编码
