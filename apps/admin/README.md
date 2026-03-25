# Haier Search Fund Admin

后台管理系统前端，基于 React + Ant Design + Vite。

## 环境要求

- Node.js >= 18
- npm >= 9（或 pnpm / yarn）

## 初始化

```bash
cd apps/admin
npm install
```

## 启动开发服务

```bash
npm run dev
```

启动后访问：http://localhost:3001/admin/

> API 请求会自动代理到后端 http://localhost:8000，请确保后端服务已启动。

## 构建生产包

```bash
npm run build
```

构建产物输出到 `dist/admin/`。

## 预览生产包

```bash
npm run preview
```

## 项目结构

```
apps/admin/
├── src/              # 源码目录
├── index.html        # 入口 HTML
├── package.json      # 依赖配置
├── tsconfig.json     # TypeScript 配置
└── vite.config.ts    # Vite 配置（端口 3001，API 代理到 8000）
```

## 技术栈

- React 18
- React Router 6
- Ant Design 5
- TypeScript 5
- Vite 6
