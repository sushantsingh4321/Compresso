# Deployment

Production deployment on AWS (CloudFront, ECS Fargate, RDS PostgreSQL, ElastiCache, S3,
Secrets Manager, KMS) is Phase 7 and is **not implemented yet**. `infrastructure/terraform` and
`infrastructure/aws` are intentionally empty.

What exists now:
- `infrastructure/docker/api.Dockerfile` and `web.Dockerfile` (non-root runtime images).
- `docker-compose.yml` for local development (PostgreSQL, Redis, API, web).
- Health endpoints for load balancers: `GET /api/v1/health/live` (process) and
  `GET /api/v1/health/ready` (database reachable; 503 otherwise).
