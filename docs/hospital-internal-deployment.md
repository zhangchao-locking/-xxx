# 院内内网部署手册

## 一、服务器环境要求

### 硬件建议
- **CPU**: 4 核以上
- **内存**: 16GB 以上（推荐 32GB）
- **存储**: 100GB 以上 SSD
- **GPU**: 可选（用于 AI 推理）

### 操作系统
- **推荐**: Ubuntu 20.04/22.04 LTS
- **兼容**: CentOS 7/8

### 软件依赖
- Docker 20.10+
- Docker Compose 2.0+

---

## 二、安装 Docker 和 Docker Compose

### Ubuntu 安装
```bash
# 更新系统
sudo apt-get update && sudo apt-get upgrade -y

# 安装 Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# 启动 Docker
sudo systemctl start docker
sudo systemctl enable docker

# 验证安装
sudo docker --version

# 添加用户到 docker 组（可选）
sudo usermod -aG docker $USER

# 安装 Docker Compose
sudo apt-get install docker-compose-plugin -y
docker compose version
```

### CentOS 安装
```bash
# 安装 Docker
sudo yum install -y yum-utils
sudo yum-config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo yum install docker-ce docker-ce-cli containerd.io -y
sudo systemctl start docker
sudo systemctl enable docker

# 安装 Docker Compose
sudo yum install docker-compose-plugin -y
```

---

## 三、部署平台

### 1. 获取代码
```bash
# 克隆仓库
git clone <repository-url>
cd medical-imaging-platform

# 或者上传代码到服务器
```

### 2. 配置环境变量
```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，配置关键变量
nano .env

# 关键配置项
POSTGRES_DB=medimg_platform
POSTGRES_USER=medimg
POSTGRES_PASSWORD=your_secure_password
ORTHANC_USERNAME=admin
ORTHANC_PASSWORD=your_orthanc_password
```

### 3. 初始化数据库
```bash
# 启动数据库
docker compose up -d postgres

# 等待数据库就绪
docker compose exec postgres pg_isready -U medimg

# 初始化数据库（需要进入 backend 容器或本地运行）
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.db.init_db
```

### 4. 启动所有服务
```bash
# 构建并启动所有服务
docker compose up -d --build

# 查看服务状态
docker compose ps

# 查看服务日志
docker compose logs -f
```

---

## 四、推荐部署架构

### 单机部署（适合中小医院）
```
┌─────────────────────────────────────┐
│         医院内网服务器              │
│  ┌──────┐  ┌─────────────────┐    │
│  │ Nginx│─▶│ Frontend (dist) │    │
│  └───┬──┘  └─────────────────┘    │
│      │                            │
│      ├─▶ Backend (FastAPI)        │
│      ├─▶ PostgreSQL               │
│      ├─▶ Orthanc (DICOM)          │
│      ├─▶ OHIF                     │
│      ├─▶ Inference Service        │
│      ├─▶ Literature Service       │
│      └─▶ Paper Agent Service      │
└─────────────────────────────────────┘
       │
       │ 医院内网访问
       ▼
   医生工作站
```

### 混合部署（推荐，适合 AI 负载）
- **Docker 服务**（容器化）: Nginx、PostgreSQL、Orthanc、OHIF
- **宿主机/WSL 服务**: Backend、Inference、Camyla

---

## 五、服务启停

### 启动
```bash
docker compose up -d
```

### 停止
```bash
docker compose stop
```

### 重启
```bash
docker compose restart
```

### 查看状态
```bash
docker compose ps
```

### 查看日志
```bash
# 所有服务
docker compose logs -f

# 单个服务
docker compose logs -f backend
```

---

## 六、防火墙配置

### Ubuntu (ufw)
```bash
# 允许 SSH
sudo ufw allow 22/tcp

# 允许平台端口
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 8002/tcp
sudo ufw allow 3003/tcp
sudo ufw allow 8042/tcp

# 启用防火墙
sudo ufw enable
sudo ufw status
```

### CentOS (firewalld)
```bash
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --permanent --add-port=8002/tcp
sudo firewall-cmd --permanent --add-port=3003/tcp
sudo firewall-cmd --permanent --add-port=8042/tcp
sudo firewall-cmd --reload
```

---

## 七、数据持久化

### 关键数据卷
```yaml
volumes:
  mip_iso_postgres_data:  # PostgreSQL 数据
  mip_iso_orthanc_data:   # Orthanc DICOM 数据
  mip_iso_inference_work: # 推理工作目录
  mip_iso_label_studio_data: # Label Studio 数据
```

### 数据备份
```bash
# 备份数据库
docker compose exec postgres pg_dump -U medimg medimg_platform > backup_$(date +%Y%m%d).sql

# 备份 Orthanc
docker run --rm -v mip_iso_orthanc_data:/data -v $(pwd):/backup alpine tar czf /backup/orthanc_$(date +%Y%m%d).tar.gz /data
```

---

## 八、访问方式

### 内网 IP 访问
- **平台主页**: http://[服务器IP]/
- **OHIF**: http://[服务器IP]:3003
- **Orthanc**: http://[服务器IP]:8042

### 固定域名访问（可选）
配置医院内网 DNS，指向服务器 IP。

---

## 九、常见问题处理

### 1. 服务启动失败
```bash
# 查看具体服务日志
docker compose logs [service-name]
```

### 2. 数据库连接失败
- 确认 PostgreSQL 容器健康
- 检查 .env 中的数据库密码
- 查看 backend 日志

### 3. Orthanc 无法访问
- 确认 orthanc.json 配置正确
- 检查用户名/密码
- 查看 Orthanc 日志

### 4. DICOM 文件无法上传
- 检查文件大小限制 (nginx.conf 中 client_max_body_size)
- 确认 Orthanc 存储权限
- 查看上传日志
