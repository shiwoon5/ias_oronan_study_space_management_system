# IT security policy and privacy compliance

**Document status:** Draft for institutional review; not an approved organizational policy.  
**System:** Study.Space, an educational study-space and focus-session application.

## 1. Purpose, scope, and ownership

This draft sets minimum safeguards for development, demonstration, and any approved operation of Study.Space. It applies to students, Guests, Admins, Auditors, developers, and anyone with access to the application, database, backups, or secrets. The institution must identify the Personal Information Controller (PIC), any Personal Information Processor (PIP), system owner, Data Protection Officer (DPO), and incident contact before production use.

## 2. Information security policy

### Access control

- Each person must use an individual account; credentials must not be shared.
- Grant only the role and permissions required for the person's task. Admin access is limited to authorized operators; Auditor is read-only and separate from operational roles.
- Authorization is enforced by services, not by hiding UI controls. Use the least-privilege role matrix in `security_design.md`.
- Admins must not approve or perform their own privilege escalation. Access should be reviewed at onboarding, role change, and departure; the frequency must be set by the institution.
- Deactivate accounts promptly when access is no longer required. Deactivation revokes sessions and retains records for audit; it is not data erasure.

### Authentication and secrets

- Use unique passwords meeting the implemented minimum length and blocklist checks. Do not reuse institutional or personal passwords.
- Do not place `.env`, JWT signing keys, audit keys, field-encryption keys, credentials, or real personal data in source control or shared screenshots.
- Restrict secret access to named administrators and protect key backups separately from the database.
- The application has no evidenced MFA. Do not treat password-only login as adequate for a high-risk production deployment without an approved risk decision.

### Data handling

- Collect only information necessary for the stated educational and study-space purposes. Avoid putting sensitive personal information in incident narratives unless essential.
- Limit access to identifiable activity records. Students receive their own detailed session data; student calendar views are aggregate-only. Administrative access must be authorized and auditable.
- Profile fields and incident narratives are encrypted at the application field level. This does not encrypt the entire SQLite database, its backups, or other personal data such as email.
- Use approved encrypted transport and storage at deployment. The application source alone does not prove TLS or host-level encryption.
- Establish retention periods, secure deletion procedures, and data-subject request handling before collecting live student data. No retention schedule is currently evidenced in this project.

### Audit and monitoring

- Preserve audit records and `AUDIT_KEY`; restrict database write access. Verify the audit chain after suspected tampering or restore.
- HMAC chaining detects certain edits/truncations but does not stop a privileged actor from replacing a complete old database snapshot. Export independent checkpoints to a separately controlled system for production.
- Investigate denied access, unexpected role changes, chain verification failures, lost devices, exposed keys, and abnormal account activity.

### Secure development and change management

- Review permission changes and schema migrations; add regression tests for role boundaries and ownership rules.
- Run the project test suite and dependency/static scans against the final submitted version. Record tool versions, date, revision identifier, result, and unresolved findings.
- Do not describe automated tests or scanners as an independent penetration test.
- Back up the database before schema upgrades and verify a restore to a non-production target.

## 3. Data Privacy Act of 2012 mapping

This project appears designed for Philippine educational use, but applicability, legal basis, retention, and notification decisions must be confirmed by the institution's DPO/legal counsel. This is a technical mapping, not legal advice.

| Requirement area | Relevant framework | Project alignment / gap |
|---|---|---|
| Transparency, legitimate purpose, proportionality | Republic Act No. 10173 (Data Privacy Act, especially Section 11) and its IRR | The product has an educational/study-space purpose. A privacy notice, defined purpose, collection justification, and user-facing notice are not evidenced here and must be prepared by the PIC. |
| Lawful processing | DPA Section 12 (personal information) and Section 13 where sensitive personal information is involved | The school must determine and document the appropriate lawful basis and any additional conditions for sensitive personal information. Do not assume consent is the only or correct basis. |
| Data-subject rights | DPA Section 16 and applicable IRR provisions | Provide a documented contact and operational process for access, correction, objection, erasure/blocking where applicable, and complaints. App support for fulfilling these requests is not fully evidenced; account deactivation retains history. |
| Organizational, physical, and technical safeguards | DPA Section 20 and IRR security provisions | Code includes role checks, bcrypt, encrypted selected fields, audit controls, and validation. Host security, TLS, physical controls, staff training, risk assessment, and an approved privacy/security program remain institutional responsibilities. |
| Accountability and processor relationships | DPA Sections 14 and 21, as applicable | Identify PIC/PIP, authorized personnel, vendor/subprocessor relationships, and data-processing agreements where applicable. These are deployment/organization records not present in the codebase. |
| Breach management and notification | DPA Section 20(f), IRR Section 38 and applicable NPC rules/circulars | Maintain a breach register, assess risk, preserve evidence, and notify the NPC and affected data subjects within the applicable 72-hour period when the legal notification threshold is met. The DPO/legal counsel must determine reportability and execute notification; the app does not automate it. |

Official references:

- [Republic Act No. 10173 (Data Privacy Act of 2012), National Privacy Commission](https://privacy.gov.ph/data-privacy-act/)
- [Implementing Rules and Regulations of the Data Privacy Act, National Privacy Commission](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-2012/)
- [NPC Circular No. 16-03: Personal Data Breach Management](https://privacy.gov.ph/wp-content/uploads/2022/01/Circular-2016-03.pdf)

The applicable text and regulatory guidance should be checked by the institution at approval time.

## 4. Breach response procedure

1. **Report immediately:** Any user or operator who suspects disclosure, loss, alteration, unauthorized access, key exposure, or audit-chain failure contacts the designated incident lead/DPO through a published channel.
2. **Triage and contain:** Record when the event was discovered; preserve logs and relevant copies; restrict compromised accounts; revoke affected sessions; isolate affected hosts or backups where safe. Do not destroy evidence or make unverified public statements.
3. **Assess:** Identify information and data subjects affected, likely access/acquisition, scope, cause, consequences, and whether the legal notification criteria are met. The DPO/legal counsel makes the notification decision.
4. **Notify when required:** Where notification is required, the PIC must notify the NPC and affected data subjects within the applicable 72-hour period from knowledge or reasonable belief. Follow current NPC rules, including required content and any justified delay procedure.
5. **Recover:** Restore only from a verified clean backup into a controlled environment first; rotate exposed secrets using a planned data re-encryption/validation procedure; revalidate access and audit integrity before returning service.
6. **Document and improve:** Maintain a breach record, actions, decisions, notifications, impact, evidence custody, and corrective actions. Review controls, update risk register, and inform affected stakeholders as required.

**Unfilled operational fields:** incident lead/DPO name, phone/email, deputy, after-hours escalation, notification approver, regulator contact process, and approved retention period.
