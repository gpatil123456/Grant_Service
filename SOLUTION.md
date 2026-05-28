# Solution Notes
- **Actor Identity**: Passed via `X-User-ID` header to authorize creation and revocation.
- **Concurrency**: Handled via transaction block checks. In a production clustered app, `SELECT FOR UPDATE` or a partial index would be used.
- **Expiry Rules**: Enforced at the API boundary via Pydantic (`expires_at >= now + 1 min`) and normalized to UTC.
- **Soft Revocation**: Historical/inactive grants are preserved; revocation simply sets `revoked_at`.
- **Database Schema**: Wrapped in Postgres schema `grants_svc` and versioned using async Alembic migrations.
- **Tradeoffs / Gaps**: No cryptographically signed auth (e.g., JWT) is present; trust is placed on client-supplied headers.
