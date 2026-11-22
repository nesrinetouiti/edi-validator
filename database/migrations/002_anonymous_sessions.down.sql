-- Retour arrière de la migration 002 (à n'exécuter qu'après sauvegarde, voir
-- database/db.py::backup_database). Supprime les sessions anonymes et la colonne de
-- propriétaire ; les validations elles-mêmes sont conservées.
DROP INDEX IF EXISTS idx_sessions_idle;
DROP INDEX IF EXISTS idx_validations_owner;
ALTER TABLE validations DROP COLUMN owner_session_id;
DROP TABLE IF EXISTS sessions;
DELETE FROM schema_version WHERE version = 2;
