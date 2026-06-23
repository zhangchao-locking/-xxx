# 移动端访问与安全配置说明

## 一、移动端基础访问优化

### 1. 移动端能力边界

| 功能 | 桌面端 | 移动端 | 说明 |
|------|--------|--------|------|
| 平台首页/导航 | ✅ | ✅ | 完全支持 |
| 科研端功能 | ✅ | ✅ | 完全支持 |
| 临床工作列表 | ✅ | ✅ | 完全支持 |
| 报告查看 | ✅ | ✅ | 完全支持 |
| OHIF 阅片 | ✅ | ⚠️ | 基础可用，复杂阅片推荐桌面端 |
| 标注编辑 | ✅ | ❌ | 标注推荐桌面端 |

### 2. Nginx 优化配置

```nginx
server {
    listen 80;
    server_name localhost;

    # Gzip 压缩
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css text/xml text/javascript application/x-javascript application/xml+rss application/json application/javascript;

    # 静态资源缓存
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # 影像资源优化
    location /api/studies/ {
        proxy_pass http://backend:8002;
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
    }
}
```

### 3. 前端移动端适配

当前平台已实现基础响应式设计：
- 导航栏在小屏幕自动适配
- 内容区域响应式布局
- 触摸操作支持

---

## 二、安全配置

### 1. 环境变量管理

所有敏感配置必须通过环境变量管理，不要硬编码：

```env
# 数据库
POSTGRES_PASSWORD=your_secure_password

# Orthanc
ORTHANC_PASSWORD=your_orthanc_password

# LLM API（如果使用）
LLM_API_KEY=your_api_key_here
```

### 2. 用户角色与权限

| 角色 | 权限 | 说明 |
|------|------|------|
| **管理员** | 全部 | 系统管理、用户管理 |
| **临床医生** | 临床工作台、阅片、报告 | 临床业务 |
| **科研人员** | 科研端、数据集、实验 | 科研功能 |
| **患者** | 个人报告、影像查看 | 患者门户 |

### 3. HTTPS 强制

公网部署必须强制 HTTPS：

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}
```

### 4. 敏感数据处理

- 不要在前端日志中记录敏感数据
- API 响应中不要包含密码、密钥等
- DICOM 数据传输加密

---

## 三、日志与审计

### 1. 服务日志位置

| 服务 | 日志位置 |
|------|----------|
| Nginx | /var/log/nginx/access.log, error.log |
| Backend | 容器日志或 stdout |
| Orthanc | 容器日志或 /var/log/orthanc/ |
| PostgreSQL | 容器日志或 /var/log/postgresql/ |

### 2. Docker 日志查看

```bash
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f backend
docker compose logs -f orthanc
```

---

## 四、安全最佳实践

### 1. 部署检查清单

- [ ] HTTPS 已配置并强制使用
- [ ] 所有密码使用强密码
- [ ] .env 文件不提交到 Git
- [ ] 防火墙正确配置
- [ ] SSH 使用密钥认证（公网部署）
- [ ] 定期备份数据
- [ ] 日志监控已配置

### 2. 定期维护

- [ ] 每月更新 Docker 镜像
- [ ] 每月检查并应用安全补丁
- [ ] 定期备份数据库和 Orthanc 数据
- [ ] 审查访问日志
- [ ] 轮换 API 密钥和密码

---

## 五、Camyla 部署策略

### 推荐：WSL/宿主机优先

Camyla 当前更适合在 WSL 或宿主机运行：

```bash
# WSL 启动 Camyla
wsl bash scripts/setup-camyla-wsl.sh
```

### Docker 化（待完善）

当前版本暂不推荐 Camyla 完全 Docker 化，建议：
- 科研端其他服务使用 Docker
- Camyla 使用 WSL/宿主机运行
- 后续版本完善 Dockerfile

---

## 六、移动端建议

### 用户引导
- 复杂阅片操作（如标注、精细测量）明确建议使用桌面端
- 移动端首页提示“复杂操作推荐桌面端”
- 关键操作保留移动端入口

### 性能优化
- 影像懒加载
- 缩略图优先显示
- 避免在移动端加载超大数据集
