# Security Checklist — Drone Security Monitoring Platform

## Authentication & Authorization

- [x] JWT-based authentication (HS256 default, RS256 configurable)
- [x] Role-based access control (admin / operator)
- [x] Password hashing with bcrypt (passlib)
- [x] Access + Refresh token separation
- [ ] **JWT key rotation**: Implement key rotation strategy
  - Store keys in secrets manager (AWS Secrets Manager, Vault)
  - Support simultaneous validation of old + new keys during rotation
  - Automate rotation via CI/CD pipeline
- [ ] **Refresh token revocation**: Implement token blacklist in Redis
- [ ] **OAuth2/OIDC**: Consider for enterprise SSO integration

## Secrets Management

- [x] All secrets loaded from environment variables
- [x] `.env.example` template (never commit real `.env`)
- [ ] **Production**: Use Kubernetes Secrets or external vault
- [ ] **Rotate secrets regularly**: JWT keys, DB passwords, S3 keys
- [ ] **Audit secret access**: Log when secrets are accessed

## Input Validation

- [x] Pydantic schema validation on all endpoints
- [x] GPS coordinate range validation (-90/90, -180/180)
- [x] Detection confidence range (0-1)
- [x] Battery level range (0-100)
- [x] Max 200 detections per payload
- [x] File upload size limit (100MB)
- [ ] **SQL injection**: Covered by SQLAlchemy parameterized queries
- [ ] **Request body size**: Set at Nginx layer (client_max_body_size)

## Rate Limiting

- [x] Redis-backed per-IP rate limiting
- [x] Configurable limits (per-minute, burst)
- [x] Stricter rate limit on auth endpoints (Nginx: 10r/m)
- [x] Health/metrics endpoints excluded from rate limiting

## Network Security

- [x] CORS configuration (restricted origins)
- [x] TLS termination at Nginx/Traefik proxy layer
- [x] WebSocket upgrade only on /ws/ path
- [ ] **mTLS**: Consider for drone-to-API communication
- [ ] **API Gateway**: Consider for production (Kong, AWS API Gateway)
- [ ] **VPN**: Internal services on private network

## Data Protection

- [x] S3 signed URLs with expiry for media access
- [x] JSONB fields for flexible metadata storage
- [ ] **Encryption at rest**: Enable on PostgreSQL and S3
- [ ] **PII handling**: Implement data retention policies
- [ ] **Backup encryption**: Encrypt database backups

## Audit & Monitoring

- [x] Structured JSON logging (structlog)
- [x] Audit middleware for mutation operations
- [x] AuditLog model in database
- [x] Prometheus metrics for alerts and telemetry
- [x] Sentry error tracking integration
- [ ] **SIEM integration**: Forward logs to centralized SIEM
- [ ] **Alert on anomalies**: Unusual login patterns, rate limit triggers

## Infrastructure

- [x] Non-root Docker user
- [x] Multi-stage Docker build (minimal attack surface)
- [x] Health checks in Docker and Kubernetes
- [x] Resource limits in Kubernetes manifests
- [ ] **Image scanning**: Add Trivy/Snyk to CI pipeline
- [ ] **Network policies**: Restrict pod-to-pod communication
- [ ] **Pod security standards**: Enforce restricted profile

## Dependency Security

- [ ] **Regular updates**: Use Dependabot / Renovate
- [ ] **Vulnerability scanning**: `pip-audit` in CI
- [ ] **Lock file**: Use `pip-compile` for reproducible builds
- [ ] **Minimal dependencies**: Review and remove unused packages
