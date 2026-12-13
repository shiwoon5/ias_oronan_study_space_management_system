# Security design

**System:** Study.Space, a Flet application for study-space management and student focus sessions.

## Scenario and security objectives

Students and Guests authenticate to view spaces, check in/out, make reservations, and manage their own permitted profile information. Admins manage accounts, invitations, roles, study spaces, and operational records. Auditors can read designated records and verify audit integrity without operational write permissions.

Security objectives are confidentiality of personal and incident data, integrity of authorization and study-space records, accountability for security-relevant actions, and availability of the check-in service. UI visibility is not treated as an access control; service-layer permission checks are authoritative.

## Architecture and data flows

- **UI:** Flet app entry points and view modules render screens and collect input.
- **Authentication:** `app/auth.py` verifies bcrypt password hashes, applies generic login errors and lockout, issues short-lived HS256 JWTs, and validates revocable `jti` sessions against SQLite.
- **Authorization:** `app/rbac.py` and services resolve active user roles and permission identifiers (`resource:action`). Unknown permissions fail closed. Services independently enforce permissions and object ownership.
- **Persistence:** SQLite stores accounts, roles, permissions, sessions, spaces, check-ins, reservations, incidents, invitations, and audit events. Schema constraints and transactions protect important invariants such as one active check-in per user.
- **Encryption and audit:** Fernet protects selected profile fields and incident narratives using `FIELD_KEY`. HMAC-linked audit events and an authenticated head use `AUDIT_KEY`.
- **Configuration:** `DATABASE_PATH`, `JWT_SECRET`, `AUDIT_KEY`, and `FIELD_KEY` are provided through environment configuration; example JWT/audit secrets are rejected.
- **Backup:** `app/db.py` provides SQLite backup and test-target restore helpers. Production scheduling and off-host handling are outside the demonstrated app behavior.

Transport encryption, host-level file encryption, secret-manager integration, MFA, and production monitoring are not established by this application source and must be configured and verified by the deployment owner.

## Data classification and handling

| Data | Classification | Control |
|---|---|---|
| Student ID, department, phone, bio | Confidential personal information | Fernet-encrypted at rest in dedicated fields; key outside database. |
| Incident narratives | Restricted confidential data; may contain sensitive personal information | Fernet-encrypted; only authorized readers may read; reads are audit-logged; size limits enforced. |
| Usernames, email, account state, roles | Confidential personal/authorization data | Access controlled; email is not field-encrypted in the schema. |
| Passwords and session tokens | Restricted authentication data | bcrypt password hashes; JWT session IDs are revocable in the database; no plaintext password storage. |
| Check-in and reservation history | Confidential behavioral data | Owner-scoped access; authorized Admin/Auditor permissions for broader views; student occupancy calendar is aggregate-only. |
| Audit records and keys | Restricted security data | HMAC chain/head; secrets must be independently controlled. |
| Space name, capacity, status, location, amenities | Internal operational data | Admin-only management; validation and capacity-aware check-in. |

Data minimization, user notice, retention/deletion periods, and access-request procedures must be defined by the institution before using real student data.

## Permission matrix

The matrix lists the permissions seeded by `data/schema.sql`. Member is presented as Student in the interface. An Admin is granted all listed permissions in the current schema; Auditor is a standalone role with read-only permissions. The matrix must be reviewed if permission seeds change.

| Permission | Guest | Member / Student | Admin | Auditor |
|---|:---:|:---:|:---:|:---:|
| `users:read` | — | — | Yes | — |
| `users:create` | — | — | Yes | — |
| `users:update` | Yes | Yes | Yes | — |
| `users:deactivate` | — | — | Yes | — |
| `users:assign_role` | — | — | Yes | — |
| `users:invite` | — | — | Yes | — |
| `checkins:create` | Yes | Yes | Yes | — |
| `checkins:read_own` | Yes | Yes | Yes | — |
| `checkins:read_all` | — | — | Yes | Yes |
| `checkins:checkout_own` | Yes | Yes | Yes | — |
| `checkins:checkout_any` | — | — | Yes | — |
| `spaces:read` | Yes | Yes | Yes | Yes |
| `spaces:manage` | — | — | Yes | — |
| `calendar:read` | — | — | Yes | Yes |
| `reservations:create` | Yes | Yes | Yes | — |
| `reservations:read_own` | Yes | Yes | Yes | — |
| `reservations:read_all` | — | — | Yes | Yes |
| `reservations:cancel_own` | Yes | Yes | Yes | — |
| `reservations:cancel_any` | — | — | Yes | — |
| `incidents:create` | — | Yes | Yes | — |
| `incidents:read` | — | — | Yes | Yes |
| `incidents:resolve` | — | — | Yes | — |
| `audit:read` | — | — | Yes | Yes |
| `audit:verify` | — | — | Yes | Yes |

Additional constraints: Auditor cannot be combined with another role; self-role escalation is blocked; the last active Admin cannot be removed; incident reporters cannot resolve their own report; object ownership is checked by services.

## Authentication and session controls

- Passwords use bcrypt and are validated for minimum length, maximum bcrypt input size, common-password blocklist, and username inclusion.
- Login uses a generic error for unknown, inactive, locked, or incorrect-password accounts. Unknown usernames use a dummy bcrypt verification. Five failed attempts trigger a 15-minute lockout.
- JWTs are signed with HS256, include subject, `jti`, issue/expiry times, and expire after 20 minutes. Validation checks the algorithm, required claims, database revocation state, expiry, and active account.
- Logout revokes the token identifier; account deactivation revokes sessions.
- Guest sign-in creates a normal authenticated Guest account. It is not automatically disposable; guest expiry/deletion policy is an unresolved operational decision.
- MFA and institutional SSO are not currently evidenced.

## Encryption and audit controls

- Fernet field encryption is used for student ID, department, phone, bio, and incident narrative. Loss of `FIELD_KEY` makes existing values unavailable; key rotation requires a controlled decrypt/re-encrypt migration.
- Password hashes are bcrypt; the database is not encrypted wholesale by this code. Email, usernames, session metadata, and activity history may remain visible in the SQLite file.
- Each audit event HMAC-links to the prior event. `audit_head` authenticates the head count and hash with `AUDIT_KEY`; writes serialize before reading/updating the head.
- Audit verification detects edits and truncation but cannot independently detect replay of a complete earlier DB snapshot. Production use should export independently controlled checkpoints.
- Secrets must be protected outside source control and backed up under separate access controls.

## Availability and recovery

Check-in validates active user status, space status, capacity, and current sessions transactionally. Database backup and separate test-target restore functions exist, with a test that checks rows and audit-chain validity. No production backup interval, RTO/RPO, off-host backup, restore timing, or monitoring has been supplied; see `bia_and_recovery.md`.
