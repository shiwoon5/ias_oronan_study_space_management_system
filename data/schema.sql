PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    email TEXT NOT NULL DEFAULT '',
    student_id_enc TEXT NOT NULL DEFAULT '',
    department_enc TEXT NOT NULL DEFAULT '',
    phone_enc TEXT NOT NULL DEFAULT '',
    bio_enc TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    failed_count INTEGER NOT NULL DEFAULT 0 CHECK (failed_count >= 0),
    locked_until TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS user_roles (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE IF NOT EXISTS role_permissions (
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id INTEGER NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    stamp TEXT NOT NULL,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    outcome TEXT NOT NULL,
    prev_hash TEXT NOT NULL,
    entry_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_head (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    entry_count INTEGER NOT NULL,
    head_hash TEXT NOT NULL,
    head_mac TEXT NOT NULL DEFAULT ''
);

INSERT OR IGNORE INTO audit_head (id, entry_count, head_hash) VALUES (1, 0, '');

CREATE TABLE IF NOT EXISTS auth_sessions (
    jti TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0 CHECK (revoked IN (0, 1))
);

CREATE TABLE IF NOT EXISTS check_ins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    space_id INTEGER REFERENCES study_spaces(id) ON DELETE SET NULL,
    checked_in_at TEXT NOT NULL,
    checked_out_at TEXT
);

CREATE TABLE IF NOT EXISTS study_spaces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Maintenance')),
    location TEXT NOT NULL DEFAULT '',
    amenities TEXT NOT NULL DEFAULT '',
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS invites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL DEFAULT '',
    role_id INTEGER NOT NULL REFERENCES roles(id),
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    used_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    revoked_at TEXT
);

CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    room TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled'))
);

CREATE TABLE IF NOT EXISTS incident_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    narrative TEXT NOT NULL,
    resolved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_check_ins_owner ON check_ins(owner_id, checked_in_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_checkin_per_user
    ON check_ins(owner_id) WHERE checked_out_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_reservations_owner ON reservations(owner_id, starts_at);
CREATE INDEX IF NOT EXISTS idx_audit_log_stamp ON audit_log(stamp);

INSERT OR IGNORE INTO roles (name) VALUES
    ('Guest'), ('Member'), ('Admin'), ('Auditor');

INSERT OR IGNORE INTO permissions (name) VALUES
    ('users:read'), ('users:create'), ('users:update'), ('users:deactivate'), ('users:assign_role'),
    ('users:invite'),
    ('checkins:create'), ('checkins:read_own'), ('checkins:read_all'), ('checkins:checkout_own'), ('checkins:checkout_any'),
    ('spaces:read'), ('spaces:manage'), ('calendar:read'),
    ('reservations:create'), ('reservations:read_own'), ('reservations:read_all'), ('reservations:cancel_own'), ('reservations:cancel_any'),
    ('incidents:create'), ('incidents:read'), ('incidents:resolve'),
    ('audit:read'), ('audit:verify');

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p WHERE r.name = 'Admin';

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name IN (
    'checkins:create', 'checkins:read_own', 'checkins:checkout_own',
    'reservations:create', 'reservations:read_own', 'reservations:cancel_own',
    'users:update', 'spaces:read'
) WHERE r.name = 'Guest';

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name IN (
    'checkins:create', 'checkins:read_own', 'checkins:checkout_own',
    'reservations:create', 'reservations:read_own', 'reservations:cancel_own',
    'incidents:create', 'users:update', 'spaces:read'
) WHERE r.name = 'Member';

INSERT OR IGNORE INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name IN (
    'checkins:read_all', 'reservations:read_all', 'incidents:read',
    'audit:read', 'audit:verify', 'spaces:read', 'calendar:read'
) WHERE r.name = 'Auditor';
