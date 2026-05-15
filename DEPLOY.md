# 发货清单智能识别对比平台 — Linux 部署指南

## 架构概览

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Nginx     │────▶│  Backend    │────▶│   Redis     │
│  (前端+代理) │     │  (FastAPI)  │     │  (消息队列)  │
│   :80       │     │  :8000      │     │  :6379      │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                    ┌──────┴──────┐
                    │   Worker    │
                    │  (Celery)   │
                    └─────────────┘
```

- **Nginx**：托管前端静态文件 + 反向代理 API 请求到 Backend
- **Backend**：FastAPI 应用，提供 REST API
- **Worker**：Celery 异步任务，处理 OCR 识别和对比
- **Redis**：Celery 消息队列
- **SQLite**：嵌入式数据库（文件存储在 Docker volume 中）

## 前置要求

- Linux 服务器（推荐 Ubuntu 22.04 / CentOS 7+）
- Docker 20.10+
- Docker Compose V2（`docker compose` 命令）
- 至少 2GB 内存
- 开放端口：80（Web）、443（HTTPS，可选）

安装 Docker（如果未安装）：

```bash
# Ubuntu
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# 重新登录使 docker 组生效
```

## 部署步骤

### 1. 上传项目文件

将整个 `delivery-check` 目录上传到服务器，例如：

```bash
scp -r delivery-check/ user@server:/opt/delivery-check/
```

或使用 git：

```bash
cd /opt
git clone <仓库地址> delivery-check
```

### 2. 配置环境变量

编辑项目根目录的 `.env` 文件：

```bash
cd /opt/delivery-check
cp .env .env.backup
vi .env
```

**必须修改的配置项：**

```bash
# 智谱GLM API（你的API Key）
API_KEY=你的GLM_API_KEY

# JWT密钥（改为随机字符串，用于用户登录加密）
JWT_SECRET_KEY=用openssl生成: openssl rand -hex 32

# 前端地址（改为服务器实际IP或域名）
FRONTEND_BASE_URL=http://你的服务器IP

# 外部系统API密钥（如需外部系统调用）
EXTERNAL_API_KEY=自定义一个密钥
```

**无需修改的配置项：**

```bash
# 简道云接口（已配置好）
ACCOUNT=taiyue
SECRET=qmsjyfftaiyue

# Redis（Docker容器内自动解析）
REDIS_URL=redis://redis:6379/0

# 数据库
DATABASE_URL=sqlite:///./data/delivery.db

# 文件存储
UPLOAD_FOLDER=/delivery-files
```

### 3. 构建并启动

```bash
cd /opt/delivery-check

# 构建所有镜像
docker compose build

# 启动所有服务（后台运行）
docker compose up -d

# 查看运行状态
docker compose ps

# 查看日志（如有问题）
docker compose logs -f
```

启动后会运行 4 个容器：

| 容器 | 端口 | 说明 |
|------|------|------|
| nginx | 80 | Web 入口 |
| backend | 8000 | API 服务 |
| worker | - | 异步任务处理 |
| redis | 6379 | 消息队列 |

### 4. 创建管理员账号

首次部署后，访问 `http://服务器IP/register` 注册第一个账号，该账号自动获得管理员权限。

或通过命令行创建：

```bash
docker compose exec backend python -c "
from app.database import SessionLocal, User, init_db
import bcrypt
init_db()
db = SessionLocal()
if not db.query(User).filter(User.username == 'admin').first():
    pwd = bcrypt.hashpw('admin123'.encode(), bcrypt.gensalt()).decode()
    db.add(User(username='admin', password_hash=pwd, is_admin=True))
    db.commit()
    print('管理员账号已创建: admin / admin123')
else:
    print('管理员账号已存在')
db.close()
"
```

### 5. 验证部署

```bash
# 检查健康状态
curl http://localhost/health

# 检查API
curl http://localhost/api/v1/auth/login -X POST \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

浏览器访问 `http://服务器IP`，登录后即可使用。

## 常用运维命令

```bash
# 查看所有服务状态
docker compose ps

# 查看实时日志
docker compose logs -f

# 查看某个服务的日志
docker compose logs -f backend
docker compose logs -f worker

# 重启所有服务
docker compose restart

# 重启单个服务
docker compose restart backend

# 停止所有服务
docker compose down

# 停止并删除数据卷（慎用，会清空数据库）
docker compose down -v

# 更新代码后重新部署
git pull
docker compose up -d --build
```

## 配置 HTTPS（可选）

如果需要 HTTPS，安装 nginx 反向代理：

```bash
# 安装 nginx 和 certbot
apt install nginx certbot python3-certbot-nginx

# 配置 nginx 反向代理
cat > /etc/nginx/sites-available/delivery << 'EOF'
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:80;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 200m;
        proxy_read_timeout 600s;
    }
}
EOF

ln -s /etc/nginx/sites-available/delivery /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

# 申请证书
certbot --nginx -d your-domain.com
```

申请证书后，修改 `.env` 中的 `FRONTEND_BASE_URL=https://your-domain.com`，然后重启：

```bash
docker compose restart backend
```

## 数据备份

数据库和上传文件存储在 Docker volume 中：

```bash
# 查看 volume
docker volume ls

# 备份数据库
docker compose exec backend cp /app/data/delivery.db /tmp/delivery.db
docker cp $(docker compose ps -q backend):/tmp/delivery.db ./delivery-backup.db

# 备份上传文件
docker cp $(docker compose ps -q backend):/delivery-files ./delivery-files-backup
```

## 故障排查

| 问题 | 排查命令 | 解决方案 |
|------|----------|----------|
| 服务启动失败 | `docker compose logs backend` | 查看错误日志 |
| OCR 识别为空 | `docker compose logs worker` | 检查 API_KEY 是否正确 |
| 前端无法访问 | `docker compose ps` | 确认 nginx 容器运行中 |
| API 超时 | `docker compose logs worker` | 检查 Redis 连接 |
| 文件上传失败 | `docker compose logs nginx` | 检查 client_max_body_size |
