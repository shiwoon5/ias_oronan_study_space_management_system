# Threat model and risk register

**System:** Study.Space  
**Scope:** Flet study-space application, local SQLite database, authentication/session services, administrative functions, and backups. This is a design-level model based on the checked project files, not a penetration-test result.

## Scenario and security objectives

Students use the application to view spaces, manage their own focus sessions and reservations, and update profile information. Admins manage accounts, roles, invitations, spaces, and incidents. Auditors can inspect the audit log and permitted reporting data. The principal security objectives are confidentiality of personal information and incident narratives, integrity of roles/session/audit records, and availability of check-in and study-space functions.

## Data-flow diagram

```text
 [Student / Guest / Admin / Auditor]
                 |
                 | credentials, profile edits, check-in actions,
                 | administration requests, read-only queries
                 v
 +-----------------------------------------+
 | Flet UI and application entry points    |
 | main.py, views/, layouts.py              |
 +-----------------------------------------+
                 |
                 | authenticated request context
                 v
 +-----------------------------------------+
 | Authentication + service authorization  |
 | app/auth.py, app/rbac.py, app/services/  |
 +-----------------------------------------+
                 |
                 | parameterized SQL, encrypted values,
                 | audit append and verification
                 v
 +-----------------------------------------+
 | SQLite database                         |
 | users, roles, sessions, check-ins,       |
 | spaces, reservations, incidents, audit  |
 +-----------------------------------------+
                 |
                 | SQLite backup API
                 v
 [Backup file / restore test target]

 Application configuration (.env / deployment environment)
 provides JWT_SECRET, AUDIT_KEY, FIELD_KEY, DATABASE_PATH.
 ```

## Trust boundaries

1. **User device to application:** credentials, profile values, and actions are untrusted input. Transport encryption is provided by the deployment environment, if configured; the application source alone does not demonstrate TLS.
2. **UI to service layer:** UI visibility is not an authorization boundary. Services perform permission checks and must remain the enforcement point.
3. **Application process to SQLite file:** the process and its host filesystem can read application data and keys. SQLite is not encrypted as a whole by the application.
4. **Application process to secret configuration:** compromise or disclosure of JWT, audit, or field-encryption keys can undermine corresponding protections.
5. **Primary database to backup destination:** backup access is a separate trust boundary. The source includes backup/restore functions but no demonstrated schedule, off-host storage, encryption at rest for backup files, or recovery-point monitoring.

## Assets and classification

| Asset | Classification | Notes |
|---|---|---|
| Student ID, phone, bio, department | Confidential personal information | Encrypted field-by-field with Fernet using `FIELD_KEY`. |
| Incident narrative | Restricted/confidential; may contain sensitive personal information | Encrypted with Fernet; access is permission-gated and read attempts are audited. User-submitted content may contain more sensitive details than intended. |
| Username, email, account status, role | Confidential personal information / authorization data | Email is not field-encrypted in the schema; account state drives permissions. |
| Password hashes and active session identifiers | Restricted authentication data | Passwords use bcrypt; session records contain revocable JWT identifiers, not raw passwords. |
| Check-in/reservation history | Confidential behavioral/occupancy data | Connects a user to places and times; student calendar reports are aggregate-only. |
| Audit events and audit-chain head | Restricted security records | HMAC-linked records; key held outside the database. Chain protection does not independently prevent replay of a complete old database snapshot. |
| Study-space names, capacity, status, amenities | Internal operational information | Changes affect capacity and availability. |
| JWT_SECRET, AUDIT_KEY, FIELD_KEY | Secret key material | Must be separately protected and backed up; losing `FIELD_KEY` prevents decryption. |

## STRIDE analysis

| STRIDE category | Scenario | Existing controls | Residual concern |
|---|---|---|---|
| Spoofing | Attacker guesses/reuses a user's password or steals a session token. | bcrypt password hashing; generic login error; five-failure, 15-minute lockout; 20-minute JWT expiry; database revocation and active-account checks. | No MFA is evidenced; deployment, device, and token-storage security remain important. |
| Tampering | User changes a request to modify another user's session or role. | Service-layer RBAC, ownership checks, transactional capacity enforcement, self-escalation/last-Admin protections. | Keep authorization checks in every service path; UI-only checks are insufficient. |
| Repudiation | Privileged user denies a role change or record operation. | HMAC-chained audit records, authenticated head/count, action logging. | Local database administrator can still deny availability; complete historic snapshot replay needs an external monotonic checkpoint. |
| Information disclosure | Unauthorized user reads profile data, incident narrative, or another user's activity. | Role checks, encrypted profile/incident fields, aggregate-only student calendar, masked email display. | Username/email and operational metadata are not encrypted; host and backup access must be controlled. |
| Denial of service | Repeated login attempts or resource-heavy/oversized submissions disrupt service. | Login lockout; server-side field size validation; SQLite timeout; transactional checks. | Single SQLite instance is a limited availability architecture; no rate-limit service, capacity/load test, or monitored recovery target is evidenced. |
| Elevation of privilege | Member assigns self Admin or Auditor gains write access. | Current-role-based permission resolution, exclusive Auditor role, Admin-only assignment, self-escalation restriction, read-only Auditor permissions. | Admin credential compromise remains high impact; no MFA or independent approval workflow is evidenced. |

## Scored risk register

Scale: likelihood (L) and impact (I) are 1-5; score = L × I. Scores are qualitative design estimates, not measured incident probabilities. Residual scores reflect controls described in source; owners and acceptance decisions must be assigned by the institution.

| ID | Risk | Inherent (L×I) | Existing mitigation | Residual (L×I) | Follow-up |
|---|---|---:|---|---:|---|
| R1 | Compromised Admin password permits account/role/space changes. | 4×5=20 | bcrypt, lockout, generic errors, reauthentication on sensitive actions. | 3×5=15 | Require MFA or managed institutional identity before production; review Admin roster. |
| R2 | Stolen JWT enables actions until expiry or revocation. | 3×4=12 | 20-minute expiry; server-side `jti` revocation; active-user check. | 2×4=8 | Secure token storage and TLS at deployment; test revocation on every exit path. |
| R3 | Lost/disclosed `FIELD_KEY` exposes encrypted profiles and incidents. | 3×5=15 | Key is environment-provided, not stored in DB; encrypted values. | 2×5=10 | Restrict secret access, rotate with migration plan, securely back up key separately. |
| R4 | DB or backup copied by unauthorized person exposes non-encrypted data and metadata. | 3×5=15 | Sensitive fields encrypted selectively; operational recommendations in this model. | 3×5=15 | Encrypt storage/backups at platform level; least-privilege filesystem ACLs and access review. |
| R5 | Privileged database operator replays a complete older DB snapshot, hiding later events. | 2×5=10 | HMAC chain/head detects edits and truncation. | 2×5=10 | Send signed checkpoints/log copies to an independently controlled system. |
| R6 | Incorrect permission mapping allows cross-user access or role misuse. | 3×5=15 | Explicit role matrix, service-level checks, ownership and regression tests. | 2×4=8 | Re-run authorization tests after every permission/schema change; peer review. |
| R7 | Malicious or mistaken role assignment removes operational separation. | 3×4=12 | Auditor exclusivity, no self-escalation, last-Admin guard, audit logging. | 2×4=8 | Add independent approval for production role changes; periodically recertify access. |
| R8 | SQLite file corruption or host loss makes service unavailable and loses recent records. | 3×4=12 | SQLite backup API and separate-target restore test. | 3×4=12 | Schedule protected backups, off-host copy, monitor failures, conduct timed restore. |
| R9 | Incident narrative contains unnecessary highly sensitive information. | 3×5=15 | Encryption, read permissions, read-event logging, size validation. | 2×5=10 | Warn users not to submit unnecessary sensitive data; define retention and access review. |
| R10 | Guest account creation accumulates persistent accounts or is abused. | 3×3=9 | Guest receives limited permissions and normal authenticated account handling. | 3×3=9 | Define guest expiry/cleanup and abuse controls before public deployment. |
| R11 | No demonstrated TLS/security headers in deployment causes interception or browser risks. | 3×5=15 | Not established by application-level evidence. | 3×5=15 | Deploy behind approved HTTPS endpoint; verify TLS and headers in deployment test. |
| R12 | Unavailable or stale dependencies expose the application to known defects. | 3×4=12 | Existing `pip-audit` report found no known vulnerabilities at scan time. | 2×4=8 | Re-run dependency audit against final lock/requirements and update regularly. |

## Assumptions and limitations

- This is a local SQLite/Flet application. No cloud provider, production topology, TLS termination, or operational monitoring was supplied for this assessment.
- The database file and all secrets require separate operating-system/deployment controls.
- Risk scores are a working register and require owner, review date, treatment decision, and institutional sign-off.
- The only security test evidence provided is in the repository's automated tests and scanner reports; this document does not claim an external penetration test.
