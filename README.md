# Study.Space.Secured app

## Local setup

Run every command from the project root with the virtual environment active.

1. Create and activate a virtual environment, then install `requirements.txt`:
   - Windows PowerShell: `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1`
   - `python -m pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and replace all example values with generated secrets. `JWT_SECRET` and `AUDIT_KEY` must each be at least 32 bytes; `FIELD_KEY` must be a Fernet key. The app rejects example JWT/audit values. Do not commit `.env`.
3. Initialize the SQLite schema and create an initial administrator with `python -m data.seed_demo`. The script prompts for passwords; it never creates a default admin password.
4. Start the Flet app with `flet run main.py`.

The database, JWT signing key, audit HMAC key, and incident encryption key are required at startup. JSON records are not imported or used. The bundled password blocklist is a curated local subset informed by [SecLists Common-Credentials](https://github.com/danielmiessler/SecLists/tree/master/Passwords/Common-Credentials); it is not a complete compromised-password feed.

Run tests with `pytest`.

For a clean setup, remove the configured development database before seeding. To demo every role, use the seeded Admin and Member, register a Guest, and have Admin assign Auditor to a separate account. Auditor is exclusive and cannot hold another role.

## Study-space features

- Students can start one focus session at a time by selecting an open space with remaining capacity. Capacity is rechecked transactionally when checking in.
- The dashboard shows space status and aggregate occupancy. Students see only their own active session; the administrator dashboard includes the active-session feed and system, RBAC, and audit-chain indicators.
- Admins manage spaces from **Settings** and can set a name, capacity, Open/Maintenance status, location, and amenities. Existing session history is retained when a space is put into maintenance.
- Admins can issue single-use invitation codes from **User Management**. Codes expire after seven days, are stored as hashes, and can optionally be bound to an email address. A recipient enters the code on the sign-up screen. The code is shown only once, so share it securely.
- Weekly occupancy is available to Admin and Auditor roles and shows hourly peak counts without student identities. Student ID, department, phone, and bio are encrypted at rest with `FIELD_KEY`.
- Deactivating an account revokes its sessions and closes any active check-in; the account and its history remain available for audit.

Schema initialization adds the new profile and check-in columns to an existing SQLite database. Back up the database before upgrading.

## Sign-in and account administration

- The login screen includes **Continue as Guest**, which creates a unique Guest account and starts a normal authenticated session without asking for credentials.
- Admin user-management rows preserve the user's current role in the role selector. **Assign** replaces that user's role; **Revoke** removes the selected role. Auditor is exclusive and cannot keep or gain additional roles.

## Submission documents

- [RBAC gate checks (G1-G8)](rbac_gate_check.md)
- [Security design](security_design.md)
- [Threat model and risk register](threat_model_and_risks.md)
- [Policy and privacy compliance](policy_and_compliance.md)
- [Business impact analysis and recovery](bia_and_recovery.md)
- [Test and penetration-test report](test_and_pentest_report.md)
- [Development log](dev_log.md)
- [Contribution and AI-use statement](contribution_and_ai_statement.md)

The contribution statement, milestone dates, peer-review record, and operational recovery targets contain explicit completion notes where source evidence was unavailable. Replace those with team and institutional records before submission.
