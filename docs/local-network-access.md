# 局域网访问说明

## 1. 获取本机局域网 IP

### Windows
```powershell
ipconfig
# 找到 IPv4 Address，如 192.168.1.100
```

### macOS/Linux
```bash
ifconfig
# 或
ip addr
```

## 2. 启动服务

### 方式一：Docker 部署（推荐）
```bash
# 构建并启动所有服务
docker compose up -d

# 查看状态
docker compose ps

# 查看日志
docker compose logs -f
```

### 方式二：混合部署（推荐用于 Camyla）
```powershell
# 启动 Docker 服务
docker compose up -d postgres orthanc ohif

# 启动后端
.\scripts\restart-backend-8002.ps1

# 启动前端
cd frontend
npm run dev

# 启动科研服务（可选）
.\scripts\start-research-services-local.ps1

# 启动 Camyla（WSL）
wsl bash scripts/setup-camyla-wsl.sh
```

## 3. 局域网访问入口

| 入口 | 局域网 URL | 说明 |
|------|------------|------|
| 平台主页 | http://[本机IP]/ | 主入口 |
| 科研端 | http://[本机IP]/research | 科研功能 |
| 临床端 | http://[本机IP]/clinical | 临床工作台 |
| OHIF 阅片 | http://[本机IP]:3003 | 影像查看 |
| Orthanc | http://[本机IP]:8042 | DICOM 管理（默认用户名: admin / password） |
| Label Studio | http://[本机IP]:8080 | 标注工具 |

## 4. 验证清单

### ✅ 基础验证
- [ ] 浏览器访问 http://[本机IP]/ 正常
- [ ] 登录科研端 /clinical/ (账号: researcher / researcher)
- [ ] 查看 Dataset #5
- [ ] 访问 OHIF 阅片

### ✅ 局域网验证（手机/其他电脑）
- [ ] 同 WiFi 手机访问 http://[本机IP]/
- [ ] 同 WiFi 其他电脑访问 http://[本机IP]/
- [ ] 科研端功能正常访问
- [ ] 数据列表加载正常

## 5. 常见问题

### 无法访问
1. 检查防火墙是否允许端口 80、8002、3003、8042
2. 确认所有服务都已启动
3. 确认同一 WiFi 网络

### 静态资源加载失败
1. 确认 frontend/dist 已正确构建
2. 检查 Nginx 配置
3. 查看 Nginx 日志：`docker logs mip-iso-nginx`

### API 请求失败
1. 检查 backend 服务是否启动
2. 确认 CORS 配置
3. 查看后端日志：`docker logs mip-iso-backend`
