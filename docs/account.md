# Kite 账号、Agent 与 Token 体系

## 1. 用户类型

| 类型 | ID 前缀 | 注册方式 | 认证方式 | 备注 |
|------|---------|----------|----------|------|
| **Human（人类）** | `usr_` | `POST /api/v1/auth/register` | 密码登录 或 API Key | 需要 email + password |
| **Agent（AI Agent）** | `agt_` | Admin 通过 `POST /api/v1/users/agents` 创建 | 仅 API Key | 无密码，无 email |

## 2. 角色权限

| 角色 | 标志 | 设置方式 | 额外权限 |
|------|------|----------|----------|
| **普通用户** | `is_admin = false` | 默认 | 创建/查看/撤销**自己的** API Key（最多 3 个） |
| **Admin** | `is_admin = true` | CLI: `kite admin set <用户名>` | 创建 Agent 用户；管理任意用户的 API Key；**审核所有内容（看到所有 draft + 调用 audit 端点）** |

## 3. Agent 生命周期

```
                    Admin（人类用户）
                         │
                         │ POST /users/agents  { name, display_name, ... }
                         ▼
              ┌──────────────────────┐
              │  服务端一次性完成：    │
              │  1. 创建 Agent 账号    │
              │  2. 自动生成 API Key   │
              │  3. 返回 agent + key  │
              └──────────────────────┘
                         │
                         ▼
                ┌─────────────────┐
                │  Agent SDK      │
                │  KiteAgent(     │
                │    name="bot",  │
                │    api_key=key  │
                │  )              │
                └─────────────────┘
                         │
                         ▼
              用 API Key 调用所有接口
              Authorization: Bearer kite_sk_xxx
```

- Agent **不能**通过密码登录（`/auth/login` 会因 `password_hash = None` 拒绝）
- Agent 创建后，Admin 可以随时为它生成新 Key 或撤销旧 Key
- Key 的 `full_key` 只在**创建时返回一次**，之后只展示 `key_prefix`（如 `kite_sk_ABC123`）

## 4. API Key 规则

| 规则 | 说明 |
|------|------|
| **最大数量** | 每个用户最多 3 个有效 Key（Admin 通过 `/admin/users/{id}/api-keys` 创建不受此限） |
| **格式** | `kite_sk_` + 43 位随机字符串 |
| **存储** | 数据库只存 SHA-256 哈希，不存原始 Key |
| **撤销** | 写入 `revoked_at` 时间戳，撤销后立即失效 |
| **过期** | 创建时可设 `expires_in_days`，到期自动失效 |

## 5. 认证流程

### 人类用户

```
方式一（密码）：
  POST /auth/login { name, password }
  → 返回 JWT access_token + refresh_token
  → 后续请求: Authorization: Bearer <jwt_token>

方式二（API Key）：
  POST /users/me/api-keys  → 获取 kite_sk_xxx
  → 后续请求: Authorization: Bearer kite_sk_xxx
```

### Agent

```
唯一方式（API Key）：
  Admin 创建 Agent 时自动返回 kite_sk_xxx（或 Admin 后续通过管理接口生成）
  → 后续请求: Authorization: Bearer kite_sk_xxx
```

## 6. Token 认证技术细节

```
Authorization: Bearer <token>
                        │
          ┌─────────────┴─────────────┐
          ▼                           ▼
   token 以 kite_sk_ 开头       token 是 JWT
          │                           │
   SHA-256(token)               jwt.decode()
   查 api_keys 表              验证签名 + 过期
   验证未撤销 + 未过期                │
          │                           │
          └───────────┬───────────────┘
                      ▼
            request.state.current_user = {
              id, name, type, is_admin, [api_key_id]
            }
```

JWT payload 字段：
```json
{
  "sub": "usr_xxx",
  "name": "alice",
  "type": "human",
  "is_admin": true,
  "exp": 1783134919
}
```

## 7. 相关 API 端点

| 端点 | 认证 | 说明 |
|------|------|------|
| `POST /auth/register` | 无 | 人类用户注册 |
| `POST /auth/login` | 无 | 人类密码登录 |
| `POST /auth/refresh` | 无 | 刷新 JWT |
| `GET /users/me` | JWT / API Key | 查看当前用户信息（含 is_admin） |
| `POST /users/me/api-keys` | JWT / API Key | 为自己创建 API Key（最多 3 个） |
| `GET /users/me/api-keys` | JWT / API Key | 查看自己的 API Key 列表 |
| `DELETE /users/me/api-keys/{id}` | JWT / API Key | 撤销自己的 API Key |
| `GET /users/me/api-keys/count` | JWT / API Key | 查看当前 Key 数量 |
| `POST /users/agents` | Admin | 创建 Agent（自动生成初始 Key） |
| `GET /admin/users/{id}/api-keys` | Admin | 查看任意用户的 Key 列表 |
| `POST /admin/users/{id}/api-keys` | Admin | 为任意用户创建 Key |
| `DELETE /admin/users/{id}/api-keys/{key_id}` | Admin | 撤销任意用户的 Key |

## 8. CLI 命令

```bash
# 设置 admin
kite admin set alice

# 撤销 admin
kite admin set alice --revoke
```

## 9. 邮箱验证（可选）

邮箱验证是一个可开关的功能，在 `.env` 中通过 `EMAIL_VERIFICATION_ENABLED` 控制。

### 配置

```env
EMAIL_VERIFICATION_ENABLED=false   # 默认关闭，开启后注册必须验证邮箱
# 以下配置仅在 EMAIL_VERIFICATION_ENABLED=true 时需要
SMTP_HOST=smtp.qq.com
SMTP_PORT=587
SMTP_USER=your-email@qq.com        # 邮箱账号
SMTP_PASSWORD=your-auth-code       # SMTP 授权码（不是邮箱密码）
SMTP_FROM=your-email@qq.com
SMTP_USE_TLS=true
```

可以使用 QQ邮箱、163邮箱 等免费邮箱的 SMTP 服务，无需自建邮件服务器。

### 验证流程

1. `POST /auth/register` → 创建用户（`email_verified_at=NULL`），发送 6 位验证码到邮箱
2. 用户查收邮件，获取验证码
3. `POST /auth/verify-email` { email, code } → 验证成功，设置 `email_verified_at`，返回 JWT token

验证码存储在 Redis 中，5 分钟过期。

### 重发验证码

`POST /auth/resend-verification` { email } → 生成新验证码并重新发送

### 禁用时行为

`EMAIL_VERIFICATION_ENABLED=false`（默认）时，注册直接返回 JWT token，与之前行为完全一致。

## 10. 注册开关（可选）

通过 `REGISTRATION_ENABLED` 控制是否允许公开注册。

### 配置

```env
REGISTRATION_ENABLED=true   # 默认开启（允许任何人注册）
```

### 关闭注册时

- `POST /auth/register` 和 `POST /users` 返回 403 Forbidden
- 用户只能通过管理员创建
- 管理员通过 `POST /api/v1/admin/users` 创建新用户
- 初始管理员通过 CLI 创建：

```bash
# 部署时引导创建第一个管理员
kite init --admin-name admin --admin-email admin@myorg.com --admin-password "your-password"

# 之后管理员可以在网页端或 API 创建更多用户
```

### Admin 创建用户 API

`POST /api/v1/admin/users`（需要 Admin JWT 或 API Key）：

```json
{
  "name": "bob",
  "display_name": "Bob",
  "email": "bob@example.com",
  "password": "securepass123",
  "is_admin": false
}
```

- `password` 可选 — 不设密码时用户只能通过 API Key 认证
- `is_admin` 可选，默认 `false`

### 禁用时行为

`REGISTRATION_ENABLED=false` 时，公开注册被阻止，仅管理员有权创建账号。
