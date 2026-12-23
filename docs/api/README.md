# API reference

The reference is generated from the running code: `/api/docs` (Swagger UI) and
`/api/openapi.json`. A snapshot is committed at `packages/shared-contracts/openapi.json`.

Endpoints in Phase 0: `GET /api/v1/health/live`, `GET /api/v1/health/ready`,
`POST /api/v1/auth/signup`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`,
`GET /api/v1/auth/me`.

Phase 1 adds `GET /api/v1/models` (public: models, tokenizers, availability) and
`POST /api/v1/analyze` (signed-in users: per-model counts, tokens, word attribution,
expensive words, repeated phrases). Offsets are UTF-16 code units.
