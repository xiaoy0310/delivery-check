# 上传清单

## 必须上传

| 路径 | 说明 |
|------|------|
| `.env` | 环境变量（API Key、数据库、Redis等配置） |
| `.dockerignore` | Docker 构建排除规则 |
| `docker-compose.yml` | Docker 编排文件 |
| `backend/Dockerfile` | 后端镜像构建文件 |
| `backend/requirements.txt` | Python 依赖清单 |
| `backend/app/` | 后端全部源码（排除 `__pycache__/`） |
| `frontend/Dockerfile` | 前端镜像构建文件 |
| `frontend/nginx.conf` | Nginx 配置 |
| `frontend/package.json` | Node.js 依赖清单 |
| `frontend/package-lock.json` | 依赖锁定文件 |
| `frontend/index.html` | 入口 HTML |
| `frontend/vite.config.js` | Vite 构建配置 |
| `frontend/src/` | 前端全部源码 |
| `frontend/public/` | 静态资源（favicon、图标） |
| `DEPLOY.md` | 部署指南 |

## 不要上传

| 路径 | 原因 |
|------|------|
| `backend/.venv/` | 本地虚拟环境，Docker 内会自动安装依赖 |
| `backend/.env` | 本地开发用的配置，Docker 用根目录 `.env` |
| `backend/data/` | 本地 SQLite 数据库，Docker 会自动创建 |
| `backend/uploads/` | 临时上传文件，Docker 会自动创建 |
| `backend/_check.txt` | 测试文件 |
| `backend/.env.example` | 示例配置 |
| `backend/**/__pycache__/` | Python 编译缓存 |
| `frontend/node_modules/` | npm 依赖，Docker 内 `npm ci` 安装 |
| `frontend/dist/` | 构建产物，Docker 内 `npm run build` 生成 |
| `frontend/.vscode/` | 编辑器配置 |
| `frontend/README.md` | 项目说明 |
| `docs/` | 设计文档 |

## 上传命令参考

```bash
# 方式1：rsync（推荐，自动排除无关文件）
rsync -avz --exclude='.venv' --exclude='node_modules' --exclude='__pycache__' \
  --exclude='data' --exclude='uploads' --exclude='dist' --exclude='.env.example' \
  --exclude='_check.txt' --exclude='.vscode' --exclude='docs' --exclude='README.md' \
  delivery-check/ user@server:/opt/delivery-check/

# 方式2：scp 整个目录（会包含多余文件，但不影响部署）
scp -r delivery-check/ user@server:/opt/

# 方式3：git（需先初始化仓库）
git init && git add -A && git commit -m "init"
# 推送到远程仓库后在服务器 git clone
```

上传后在服务器上编辑 `/opt/delivery-check/.env`，修改 JWT_SECRET_KEY 和 FRONTEND_BASE_URL，然后按 DEPLOY.md 执行部署。
