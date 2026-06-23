# 公网云服务器部署手册

## 一、云服务器配置

### 推荐配置
- **云厂商**: 阿里云 / 腾讯云 / AWS / GCP
- **实例规格**: 4核8GB 以上
- **系统盘**: 40GB SSD
- **数据盘**: 100GB SSD（用于 DICOM 存储）
- **带宽**: 5Mbps 以上
- **操作系统**: Ubuntu 22.04 LTS

### 安全组配置
| 协议 | 端口 | 来源 | 说明 |
|------|------|------|------|
| TCP | 22 | 0.0.0.0/0 | SSH（生产环境建议限制 IP） |
| TCP | 80 | 0.0.0.0/0 | HTTP |
| TCP | 443 | 0.0.0.0/0 | HTTPS |

---

## 二、服务器初始化

### 1. 系统更新
```bash
sudo apt-get update && sudo apt-get upgrade -y

# 安装基础工具
sudo apt-get install -y curl git vim nginx certbot python3-certbot-nginx
```

### 2. 安装 Docker
```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

sudo systemctl start docker
sudo systemctl enable docker

sudo usermod -aG docker $USER
```

### 3. 安装 Docker Compose
```bash
sudo apt-get install docker-compose-plugin -y
docker compose version
```

---

## 三、域名配置

### 1. 购买域名
在阿里云、腾讯云等平台购买域名。

### 2. DNS 解析
添加 A 记录，将域名指向云服务器公网 IP：
```
记录类型: A
主机记录: @ (或 www)
记录值: [你的公网IP]
TTL: 600
```

---

## 四、HTTPS 配置（Let's Encrypt）

### 1. 安装 Certbot
```bash
sudo apt-get install certbot python3-certbot-nginx -y
```

### 2. 获取证书
```bash
# 确保 80 端口开放，Nginx 停止
sudo systemctl stop nginx

# 获取证书
sudo certbot certonly --standalone -d your-domain.com

# 证书位置
# /etc/letsencrypt/live/your-domain.com/fullchain.pem
# /etc/letsencrypt/live/your-domain.com/privkey.pem
```

### 3. 自动续期
```bash
# 测试续期
sudo certbot renew --dry-run

# Certbot 会自动配置定时任务
```

---

## 五、部署平台

### 1. 上传代码
```bash
git clone <repository-url>
cd medical-imaging-platform
```

### 2. 配置环境变量
```bash
cp .env.example .env
nano .env

# 设置生产环境变量
POSTGRES_DB=medimg_platform
POSTGRES_USER=medimg
POSTGRES_PASSWORD=your_secure_password_here
ORTHANC_USERNAME=admin
ORTHANC_PASSWORD=your_orthanc_password_here
```

### 3. 配置 Nginx HTTPS
创建 HTTPS 配置文件：
```nginx
server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    client_max_body_size 1G;

    location / {
        root /path/to/medical-imaging-platform/frontend/dist;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://localhost:8002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /orthanc/ {
        proxy_pass http://localhost:8042;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}
```

### 4. 启动服务
```bash
# 生产环境建议使用宿主机部署后端（性能更好）
# 或使用 Docker Compose

# Docker 部署
docker compose up -d --build

# 或混合部署
docker compose up -d postgres orthanc ohif

# 本地启动后端
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8002
```

---

## 六、Docker Compose 部署（简化版）

### 可选：使用 Docker 化的 Nginx + HTTPS
创建 `docker/nginx/nginx-https.conf`：
```nginx
server {
    listen 443 ssl;
    listen 80;
    server_name _;

    ssl_certificate /etc/nginx/ssl/fullchain.pem;
    ssl_certificate_key /etc/nginx/ssl/privkey.pem;

    # 其他配置同前...
}
```

修改 `docker-compose.yml` 中的 nginx 服务，挂载证书目录。

---

## 七、服务拆分建议

### 高负载场景拆分
- **Web 层**: Nginx + Frontend（独立容器）
- **应用层**: Backend（可扩展多个实例）
- **数据层**: PostgreSQL、Orthanc（持久化存储）
- **AI 层**: Inference Service（GPU 实例）

---

## 八、监控与维护

### 1. 查看服务状态
```bash
docker compose ps
docker compose logs -f
```

### 2. 数据备份
```bash
# 数据库备份
docker compose exec postgres pg_dump -U medimg medimg_platform > backup_$(date +%Y%m%d).sql

# 上传备份到云存储（可选）
```

### 3. 日志管理
```bash
# 配置日志轮转
# /etc/logrotate.d/docker
```

---

## 九、安全加固

### 1. SSH 安全
```bash
# 禁用 root 登录
# /etc/ssh/sshd_config
PermitRootLogin no

# 使用密钥认证
# PasswordAuthentication no
```

### 2. 防火墙
```bash
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 3. 敏感信息
- 永远不要将 .env 文件提交到 Git
- 使用强密码
- 定期更换密钥
