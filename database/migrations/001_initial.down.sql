-- Retour arrière de la migration 001 (destructif : à n'exécuter qu'après sauvegarde,
-- voir database/db.py::backup_database). Supprime le schéma version 1.
DROP INDEX IF EXISTS idx_errors_report;
DROP INDEX IF EXISTS idx_reports_created;
DROP INDEX IF EXISTS idx_reports_document_type;
DROP INDEX IF EXISTS idx_reports_compliance;
DROP INDEX IF EXISTS idx_reports_profile;
DROP INDEX IF EXISTS idx_validations_parent;
DROP INDEX IF EXISTS idx_validations_family;
DROP INDEX IF EXISTS idx_validations_source_sha256;
DROP TABLE IF EXISTS anomaly_results;
DROP TABLE IF EXISTS errors;
DROP TABLE IF EXISTS reports;
DROP TABLE IF EXISTS validations;
DELETE FROM schema_version WHERE version = 1;
