## haier-search-fund

海尔搜索基金


## 服务端启动
uvicorn apps.server.main:app --reload --host 0.0.0.0 --port 8000
## admin管理后台启动
cd apps/admin 
npm run dev

## 客户端启动web服务器
安装agent 依赖
pip install -e .
cd web
npm install
python dev.py agent web

