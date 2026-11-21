-- EDI Validator — schéma SQLite, version 1.
-- Appliqué dans une transaction par database/db.py ; jamais modifié après publication :
-- toute évolution passe par une nouvelle migration numérotée.
-- Retour arrière documenté : database/migrations/001_initial.down.sql.

CREATE TABLE validations (
    id                   TEXT PRIMARY KEY,
    created_at           TEXT NOT NULL,
    source_filename      TEXT NOT NULL,
    source_sha256        TEXT NOT NULL CHECK (length(source_sha256) = 64),
    family_id            TEXT NOT NULL,
    relation             TEXT NOT NULL CHECK (relation IN ('ORIGINAL', 'CORRECTION_CANDIDATE')),
    parent_validation_id TEXT REFERENCES validations(id) ON DELETE RESTRICT,
    correction_run_id    TEXT,
    CHECK ((relation = 'ORIGINAL') = (parent_validation_id IS NULL))
);

CREATE TABLE reports (
    id                TEXT PRIMARY KEY,
    validation_id     TEXT NOT NULL UNIQUE REFERENCES validations(id) ON DELETE CASCADE,
    created_at        TEXT NOT NULL,
    report_version    TEXT NOT NULL,
    report_sha256     TEXT NOT NULL CHECK (length(report_sha256) = 64),
    report_json       TEXT NOT NULL,
    facture_id        TEXT,
    profile_id        TEXT,
    document_type     TEXT,
    syntax            TEXT,
    processing_status TEXT,
    compliance_status TEXT,
    validation_level  TEXT,
    statut            TEXT,
    code_statut       INTEGER,
    nb_erreurs        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE errors (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id TEXT NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    position  INTEGER NOT NULL,
    code      TEXT,
    regle     TEXT,
    niveau    TEXT,
    chemin    TEXT,
    message   TEXT,
    UNIQUE (report_id, position)
);

-- Un seul résultat statistique par rapport : pas de double enregistrement IA.
CREATE TABLE anomaly_results (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id      TEXT NOT NULL UNIQUE REFERENCES reports(id) ON DELETE CASCADE,
    available      INTEGER NOT NULL CHECK (available IN (0, 1)),
    score          REAL,
    is_suspect     INTEGER CHECK (is_suspect IN (0, 1)),
    model_version  TEXT,
    reason         TEXT,
    final_severity TEXT CHECK (final_severity IN ('HIGH', 'MEDIUM', 'REVIEW', 'LOW'))
);

CREATE INDEX idx_validations_source_sha256 ON validations(source_sha256);
CREATE INDEX idx_validations_family ON validations(family_id);
CREATE INDEX idx_validations_parent ON validations(parent_validation_id);
CREATE INDEX idx_reports_profile ON reports(profile_id);
CREATE INDEX idx_reports_compliance ON reports(compliance_status);
CREATE INDEX idx_reports_document_type ON reports(document_type);
CREATE INDEX idx_reports_created ON reports(created_at);
CREATE INDEX idx_errors_report ON errors(report_id);
