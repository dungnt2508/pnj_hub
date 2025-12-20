# Quick Debug Guide - Bot Service Connection

## Lỗi: ERR_CONNECTION_REFUSED

### Checklist nhanh:

1. **Bot service có đang chạy?**
   ```bash
   docker ps | grep pnj_hub_backend
   ```
   Nếu không thấy → Chạy: `cd bot && docker-compose up -d`

2. **Port 8386 có được expose?**
   ```bash
   docker-compose ps
   # Phải thấy: 0.0.0.0:8386->8386/tcp
   ```

3. **Health endpoint có hoạt động?**
   ```bash
   curl http://localhost:8386/health
   ```
   Nếu không được → Xem logs: `docker-compose logs backend`

4. **Network có đúng?**
   ```bash
   docker network inspect pnj_hub_shared_net
   # Container pnj_hub_backend phải có trong network này
   ```

5. **Infra services có chạy?**
   ```bash
   cd ../infra
   docker-compose ps
   # postgres và redis phải running
   ```

### Commands để fix:

```bash
# 1. Start infra (nếu chưa)
cd infra
docker-compose -f docker-compose.infra.yml up -d

# 2. Start bot service
cd ../bot
docker-compose -f docker-compose.yml up -d

# 3. Check logs
docker-compose logs -f backend

# 4. Test health
curl http://localhost:8386/health

# 5. Test embed.js
curl http://localhost:8386/embed.js | head -20
```

### Common Issues:

**Issue 1: Port conflict**
```bash
# Kiểm tra port 8386 có đang được dùng không
netstat -an | grep 8386
# Nếu có, đổi port trong docker-compose.yml
```

**Issue 2: Network không tồn tại**
```bash
# Tạo network nếu chưa có
docker network create pnj_hub_shared_net
```

**Issue 3: Container crash**
```bash
# Xem logs để biết lỗi
docker-compose logs backend
# Thường là: database connection, redis connection, hoặc import errors
```

