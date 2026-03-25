1. 安装 uv

  pip install uv

  进入 server 目录
  cd D:/GIT_Codes/haier-search-fund

  1. 创建虚拟环境（在项目根目录执行）

  uv venv --python 3.11

  3. 激活虚拟环境 使用PowerShell

  # Git Bash
  source .venv/Scripts/activate
  # PowerShell
   .\.venv\Scripts\Activate.ps1
  如果提示执行策略错误，先运行：
  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

  4. 安装依赖
  uv pip install -r apps/server/requirements.txt
  报错用
  uv pip install -r apps/server/requirements.txt --link-mode=copy

  # 回到项目根目录启动（因为 import 路径是 apps.server.xxx）
  cd D:/GIT_Codes/haier-search-fund
  5. 启动项目

  uvicorn apps.server.main:app --reload --host 0.0.0.0 --port 8000

  6. 退出虚拟环境
  deactivate