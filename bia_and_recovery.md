# Business impact analysis and recovery plan

**System:** Study.Space  
**Status:** Proposed recovery objectives; no institution-approved RTO/RPO or production backup schedule was supplied.

## 1. Service and business impact

Study.Space supports study-space availability, student check-in/check-out, reservations, user profiles, administrative account/role management, and audit review. A service interruption primarily affects awareness of space occupancy, ability to record active sessions, and access to administrative records. Incorrect restoration may lose recent check-ins or make encrypted fields unavailable if key material is missing.

| Service/data | Impact of outage or loss | Priority |
|---|---|---|
| Authentication and role checks | Users cannot safely access the application; unauthorized access is also possible if integrity is lost. | Critical |
| Check-ins, check-outs, and space occupancy | Occupancy may become stale or over-capacity decisions may be made. | High |
| User/profile information | Users lose access to account details; encrypted fields require `FIELD_KEY`. | High |
| Reservations and incidents | Scheduling/reporting is interrupted; incident history may be lost. | Medium-high |
| Audit log and audit head | Loss prevents reliable review of privileged/security actions. | Critical for investigations |
| UI assets and documentation | Temporary workarounds are possible; recovery can be performed from the project source. | Medium |

## 2. Proposed recovery objectives

These are planning targets for a small educational deployment, not measured service levels. The service owner and institution must approve or replace them.

| Objective | Proposed target | Current evidence |
|---|---:|---|
| Recovery Time Objective (RTO) | 24 hours | No timed recovery exercise or production hosting design supplied. |
| Recovery Point Objective (RPO) | 24 hours | No scheduled backup frequency or monitoring evidence supplied. |
| Maximum tolerable outage | 48 hours, subject to school operating needs | Proposed only; confirm with stakeholders. |
| Audit preservation | Preserve the latest independently verified audit state and backups | App chain verification exists; no external checkpoint service is evidenced. |

## 3. Backup and restore controls

### Implemented and tested

- `app/db.py` uses SQLite's backup API to create a database backup.
- Backup destination must differ from the live database.
- Restore helper requires a separate target and rejects using the configured application database as the restore target.
- `tests/test_backup.py::test_backup_restore_to_separate_database_preserves_rows_and_hash` verifies restoration of a test backup, row counts, audit head, and audit-chain validity.

This is a test of code behavior, not evidence that production backups are scheduled, encrypted, stored off-host, retained, monitored, or periodically restored.

### Required operational controls

1. Establish an approved backup interval and retention schedule based on the RPO and privacy retention policy.
2. Store copies in access-controlled, encrypted, separate/off-host storage; protect the DB backup and keys with separate access controls.
3. Back up `FIELD_KEY`, `AUDIT_KEY`, and `JWT_SECRET` through an approved secret-management process. Losing `FIELD_KEY` makes existing encrypted fields unreadable. Do not store keys beside an unprotected database copy.
4. Monitor job success and backup age; alert a named owner on failure.
5. Periodically restore to an isolated non-production database/host. Confirm schema compatibility, user/session records, check-ins, reservations, incidents, audit-chain validity, and ability to decrypt a known authorized test value.
6. Record restore date, backup identifier, elapsed time, data loss window, chain-verification result, operator, and remediation. Never overwrite the production DB during a test restore.

## 4. Recovery procedure

1. Declare the incident and appoint a recovery lead. Record the current host state and preserve forensic evidence when relevant.
2. Identify the last known-good backup and independently available keys. Verify backup provenance and integrity before use.
3. Restore into an isolated recovery target using the safe restore approach; do not point test restore commands at the configured production database.
4. Run schema/application checks and `app.audit.verify`/`verify_chain` against the restored data. Investigate an invalid chain rather than suppressing it.
5. Confirm key compatibility. If keys were rotated or exposed, follow a controlled key-rotation and re-encryption/revalidation plan before service.
6. Validate authentication, role matrix, check-in capacity, essential views, and audit access with designated test accounts.
7. Obtain owner/DPO approval before cutover. Communicate service status and any known data-loss interval.
8. After recovery, record actual RTO/RPO, gaps, and corrective actions.

## 5. Exercise record

| Date | Backup/source | Restore target | RTO measured | RPO measured | Audit valid | Result / evidence |
|---|---|---|---|---|---|---|
| Not supplied | Automated unit-test fixture | Separate temporary test DB | Not measured | Not measured | Yes, asserted by `tests/test_backup.py` | Code-level restore test only; attach fresh run output before submission. |

## 6. Recovery dependencies and gaps

- SQLite file and filesystem access; Python runtime and pinned application dependencies.
- Correct, separately protected environment secrets and a documented custodian.
- Tested compatible application version and schema migration procedure.
- A named service owner, recovery lead, communications contact, and alternate.
- No evidence supplied for high availability, replication, monitoring, production backup schedule, or physical disaster recovery.
