# ⚡ Quick Test Guide - Authentication

## 🚀 Quick Start

### 1. Test JWKS Endpoint (Không cần auth)

```bash
curl http://localhost:3001/.well-known/jwks.json | jq
```

**Expected**: JSON với `keys` array chứa public keys

### 2. Test Google OAuth (Cần Google id_token)

#### Option A: Dùng Google OAuth Playground
1. Truy cập: https://developers.google.com/oauthplayground/
2. Chọn "Google OAuth2 API v2" → "userinfo.email"
3. Authorize → Copy `id_token`

#### Option B: Dùng Frontend
1. Mở `http://localhost:3000/login`
2. Click "Đăng nhập với Google"
3. Check browser DevTools → Network → tìm request có `id_token`

#### Test Endpoint:
```bash
export GOOGLE_ID_TOKEN="eyJhbGciOiJSUzI1NiIs..."

curl -X POST http://localhost:3001/auth/google \
  -H "Content-Type: application/json" \
  -d "{
    \"id_token\": \"$GOOGLE_ID_TOKEN\",
    \"audience\": \"bot-service\"
  }" | jq
```

**Lưu tokens:**
```bash
export ACCESS_TOKEN=$(curl -s -X POST http://localhost:3001/auth/google \
  -H "Content-Type: application/json" \
  -d "{\"id_token\": \"$GOOGLE_ID_TOKEN\", \"audience\": \"bot-service\"}" \
  | jq -r '.data.access_token')

export REFRESH_TOKEN=$(curl -s -X POST http://localhost:3001/auth/google \
  -H "Content-Type: application/json" \
  -d "{\"id_token\": \"$GOOGLE_ID_TOKEN\", \"audience\": \"bot-service\"}" \
  | jq -r '.data.refresh_token')
```

### 3. Test Token Refresh

```bash
curl -X POST http://localhost:3001/auth/refresh \
  -H "Content-Type: application/json" \
  -d "{
    \"refresh_token\": \"$REFRESH_TOKEN\",
    \"audience\": \"bot-service\"
  }" | jq
```

**Expected**: New `access_token` và `refresh_token` (rotated)

### 4. Test Bot Service Verification

```bash
cd bot/backend
python scripts/test-jwt-verification.py "$ACCESS_TOKEN"
```

**Expected**: 
```
✅ Token verified successfully!
Payload:
  - user_id (sub): uuid
  - email: user@example.com
  - role: user
  - iss: catalog-auth
  - aud: bot-service
```

### 5. Test Frontend Flow

1. Start frontend: `cd catalog/frontend && npm run dev`
2. Mở `http://localhost:3000/login`
3. Click "Đăng nhập với Google"
4. Check localStorage:
   ```javascript
   localStorage.getItem('token')  // Should have access_token
   localStorage.getItem('refresh_token')  // Should have refresh_token
   ```

## 🔍 Verify Token Claims

### Decode JWT (không verify):
```bash
# Decode header
echo "$ACCESS_TOKEN" | cut -d. -f1 | base64 -d | jq

# Decode payload
echo "$ACCESS_TOKEN" | cut -d. -f2 | base64 -d | jq
```

**Expected payload:**
```json
{
  "iss": "catalog-auth",
  "aud": "bot-service",
  "sub": "user-uuid",
  "exp": 1234567890,
  "iat": 1234567890,
  "jti": "token-uuid",
  "role": "user"
}
```

## ✅ Checklist

- [ ] JWKS endpoint accessible
- [ ] Google OAuth works
- [ ] Access token issued
- [ ] Refresh token issued
- [ ] Token refresh works
- [ ] Bot service verifies token
- [ ] Frontend stores tokens
- [ ] Token claims correct (iss, aud, sub)

