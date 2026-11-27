# Consent, Retention & Privacy Operations Plan

> **Legal Notice:** This is an engineering and operational plan, NOT legal advice or certification of compliance with India's Digital Personal Data Protection (DPDP) Act/Rules. Obtain qualified legal review before collecting or processing real youth athlete data.

## 1. Separate Consent Scopes
Record each scope separately via `POST /athletes/{id}/consents`:
- `assessment`: Standardised training video processing & coach feedback.
- `research`: De-identified validation (Bland-Altman, ICC, abstention curve).
- `demo`: Explicit permission for public demonstration (default: OFF).

## 2. Retention Schedule (Default Targets — Confirm with Legal Counsel)
| Asset | Storage | Default Retention | Deletion Mechanism |
|---|---|---|---|
| Raw original video | Access-controlled local / S3 | 30 days (or immediate upon withdrawal) | `DELETE /athletes/{id}/media-retention` |
| Annotated skeleton video | Access-controlled local / S3 | 90 days (prefer `skeleton_only=true`) | `DELETE /athletes/{id}/media-retention` |
| Frame-level landmarks (Parquet) | Local / S3 | 1 year (optional purge via `include_landmarks=true`) | `DELETE /athletes/{id}/media-retention?include_landmarks=true` |
| Structured metrics & flags | PostgreSQL | Duration of active coaching relationship | DB erasure workflow |
| Audit events | PostgreSQL | Retained for accountability | Immutable audit log |

## 3. Youth & DPDP Pre-Collection Checklist
- [ ] Legal review of DPDP Act/Rules applicability, verifiable parental consent, and children's-data rules completed
- [ ] Hosted LLM provider terms, retention, and training opt-out verified (or `LLM_PROVIDER=template` / local Ollama enforced)
- [ ] Strong 32+ byte `JWT_SECRET` set and `ENV=production` enabled
- [ ] HTTPS active via Caddy/TLS and encrypted S3 bucket configured
