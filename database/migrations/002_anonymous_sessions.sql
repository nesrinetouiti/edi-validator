-- EDI Validator — schéma SQLite, version 2 : sessions anonymes et propriétaire des validations.
-- Additive : aucune donnée existante n'est modifiée. Les validations antérieures gardent un
-- propriétaire NULL (« sans propriétaire ») : en mode public elles ne sont jamais exposées,
-- ni attribuées, ni supprimées automatiquement. Le jeton de session n'est jamais stocké :
-- seule son empreinte SHA-256 l'est. Retour arrière : 002_anonymous_sessions.down.sql.

CREATE TABLE sessions (
    id                  TEXT PRIMARY KEY CHECK (length(id) = 32),
    token_sha256        TEXT NOT NULL UNIQUE CHECK (length(token_sha256) = 64),
    csrf_token          TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    last_seen_at        TEXT NOT NULL,
    idle_expires_at     TEXT NOT NULL,
    absolute_expires_at TEXT NOT NULL,
    rotated_at          TEXT,
    revoked_at          TEXT
);

ALTER TABLE validations ADD COLUMN owner_session_id TEXT;

CREATE INDEX idx_validations_owner ON validations(owner_session_id);
CREATE INDEX idx_sessions_idle ON sessions(idle_expires_at);
