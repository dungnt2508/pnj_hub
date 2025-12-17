# 🔗 Hướng dẫn tích hợp Authentication

## 📋 Tổng quan

Bot service đã được thiết kế với authentication system linh hoạt, dễ tích hợp với Catalog service và các ứng dụng khác.

## 🚀 Quick Start

### 1. Cấu hình JWT Secret

**Quan trọng**: Bot service và Catalog service phải dùng **chung JWT secret** để tokens có thể validate được.

```bash
# bot/.env
JWT_SECRET=<same_secret_as_catalog>  # Phải giống với catalog/backend/.env
ENABLE_JWT_AUTH=true
```

```bash
# catalog/backend/.env
JWT_SECRET=<same_secret_as_bot>  # Phải giống với bot/.env
```

### 2. Cài đặt dependencies

```bash
cd bot
pip install PyJWT
# Hoặc thêm vào requirements.txt: PyJWT>=2.8.0
```

### 3. Khởi động service

```bash
cd bot
docker-compose up -d
```

## 🔗 Tích hợp với Catalog Service

### Option 1: Shared JWT Secret (Recommended)

**Cách hoạt động:**
1. User login vào Catalog → Catalog generate JWT token
2. Frontend lưu token vào localStorage
3. Khi gọi Bot API, frontend gửi token trong header
4. Bot validate token với shared secret
5. Bot extract user_id từ token

**Implementation:**

```typescript
// catalog/frontend/src/services/bot.service.ts
import apiClient from '../shared/api/client';

export async function sendMessageToBot(
  message: string, 
  sessionId?: string
) {
  // apiClient tự động thêm JWT token vào header
  const response = await apiClient.post('/api/v1/router/route', {
    message,
    session_id: sessionId,
  });
  
  return response;
}
```

**Flow:**
```
User → Catalog Login → JWT Token → Frontend → Bot API (với token) → Bot validates → Router
```

### Option 2: Direct API Call

```typescript
// Từ bất kỳ ứng dụng nào
const token = localStorage.getItem('token'); // Hoặc từ Catalog login

const response = await fetch('http://localhost:8386/api/v1/router/route', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({
    message: 'Tôi muốn xem phép của tôi',
    session_id: 'optional-session-id',
  }),
});

const data = await response.json();
```

## 🔑 Service-to-Service với API Key

### 1. Tạo API Key (TODO: Implement)

```python
# Tạo API key trong database
# Key format: pnj_<random_string>
api_key = "pnj_service_key_12345"
```

### 2. Sử dụng API Key

```python
import httpx

async def call_bot_api(message: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://bot-service:8386/api/v1/router/route",
            headers={
                "X-API-Key": "pnj_service_key_12345",
                "Content-Type": "application/json",
            },
            json={"message": message},
            timeout=30.0
        )
        return response.json()
```

## 📝 API Endpoints

### POST `/api/v1/router/route` (Requires Auth)

**Headers:**
- `Authorization: Bearer <jwt_token>` (JWT authentication)
- `X-API-Key: <api_key>` (API key authentication)

**Request Body:**
```json
{
  "message": "Tôi muốn xem phép của tôi",
  "session_id": "optional-session-id"
}
```

**Response:**
```json
{
  "domain": "hr",
  "intent": "view_leave",
  "confidence": 0.95,
  "response": "..."
}
```

**Error Responses:**
- `401 Unauthorized`: Token không hợp lệ hoặc thiếu
- `400 Bad Request`: Message rỗng hoặc không hợp lệ

### GET `/api/v1/config` (Optional Auth)

**Headers:** (Optional)
- `Authorization: Bearer <jwt_token>`

**Response:**
```json
{
  "embedding_threshold": 0.8,
  "llm_threshold": 0.65,
  "max_message_length": 5000,
  "enable_llm_fallback": true,
  "authenticated": true,
  "user_id": "user-uuid"
}
```

## 🧪 Testing

### 1. Test với JWT Token từ Catalog

```bash
# 1. Login vào Catalog để lấy token
TOKEN=$(curl -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}' \
  | jq -r '.token')

# 2. Gọi Bot API với token
curl -X POST http://localhost:8386/api/v1/router/route \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Xin chào",
    "session_id": "test-session"
  }'
```

### 2. Test với API Key

```bash
curl -X POST http://localhost:8386/api/v1/router/route \
  -H "X-API-Key: pnj_test_key" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Test message"
  }'
```

### 3. Test không có auth (sẽ fail)

```bash
curl -X POST http://localhost:8386/api/v1/router/route \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Test message"
  }'
# Response: 401 Unauthorized
```

## 🔒 Security Best Practices

1. **JWT Secret**:
   - Dùng secret mạnh (ít nhất 32 ký tự)
   - Không commit vào code
   - Rotate định kỳ

2. **HTTPS**:
   - Production phải dùng HTTPS
   - Không gửi token qua HTTP

3. **Token Expiration**:
   - JWT có expiration (7 days)
   - Client cần refresh khi hết hạn

4. **Rate Limiting**:
   - Giới hạn request per user
   - Prevent brute force

## 🐛 Troubleshooting

### Lỗi: "JWT_SECRET is not configured"

**Giải pháp:**
```bash
# Thêm vào bot/.env
JWT_SECRET=your-secret-key-minimum-32-characters
```

### Lỗi: "Invalid token"

**Nguyên nhân:**
- Token đã hết hạn
- JWT secret khác với Catalog
- Token không đúng format

**Giải pháp:**
- Kiểm tra JWT_SECRET có giống Catalog không
- Kiểm tra token có còn hạn không
- Login lại để lấy token mới

### Lỗi: "Authentication required"

**Nguyên nhân:**
- Không gửi token trong header
- Header format sai

**Giải pháp:**
- Đảm bảo header: `Authorization: Bearer <token>`
- Kiểm tra token không rỗng

## 📚 Tài liệu tham khảo

- [Authentication Architecture](./authentication_architecture.md)
- [JWT.io](https://jwt.io/) - JWT Debugger
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)

