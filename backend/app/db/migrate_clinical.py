"""Additive schema updates for clinical 3B tables (existing DBs). Does not change connection config."""

from sqlalchemy import text

from app.core.database import engine


def migrate() -> None:
    stmts = [
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS series_instance_uid VARCHAR(128)",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS model_type VARCHAR(64)",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS payload_json TEXT",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS result_json TEXT",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS error_message VARCHAR(2048)",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS progress INTEGER DEFAULT 0",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW()",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW()",
        "ALTER TABLE task ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ",
    ]
    with engine.begin() as conn:
        for s in stmts:
            conn.execute(text(s))
        # legacy column `payload` -> payload_json if present
        conn.execute(
            text(
                """
                DO $$
                BEGIN
                  IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name='task' AND column_name='payload'
                  ) AND EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name='task' AND column_name='payload_json'
                  ) THEN
                    UPDATE task SET payload_json = payload WHERE payload_json IS NULL AND payload IS NOT NULL;
                  END IF;
                END $$;
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS annotation_external_session (
                    id SERIAL PRIMARY KEY,
                    external_system VARCHAR(32) NOT NULL DEFAULT 'labelstudio',
                    study_instance_uid VARCHAR(128) NOT NULL,
                    series_instance_uid VARCHAR(128),
                    annotation_set_id INTEGER REFERENCES annotation_set(id),
                    annotation_version_id INTEGER REFERENCES annotation_version(id),
                    prelabel_version_id INTEGER,
                    source_page VARCHAR(64) NOT NULL DEFAULT 'clinical_workbench',
                    status VARCHAR(32) NOT NULL DEFAULT 'launched',
                    launch_url VARCHAR(2048),
                    context_json TEXT,
                    created_by_user_id INTEGER REFERENCES clinical_user(id),
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                )
                """
            )
        )
        conn.execute(
            text(
                "ALTER TABLE annotation_external_session "
                "ADD COLUMN IF NOT EXISTS imported_version_id INTEGER"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE annotation_external_session "
                "ADD COLUMN IF NOT EXISTS last_error VARCHAR(2048)"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE annotation_external_session "
                "ADD COLUMN IF NOT EXISTS prelabel_payload_json TEXT"
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS patient_sync_log (
                    id SERIAL PRIMARY KEY,
                    report_id INTEGER NOT NULL REFERENCES report_document(id),
                    action VARCHAR(32) NOT NULL,
                    status VARCHAR(32) NOT NULL DEFAULT 'pending',
                    payload_json TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
                """
            )
        )
        conn.execute(text("ALTER TABLE series ADD COLUMN IF NOT EXISTS source_type VARCHAR(64)"))
        conn.execute(text("ALTER TABLE series ADD COLUMN IF NOT EXISTS native_image_path VARCHAR(1024)"))
        conn.execute(text("ALTER TABLE series ADD COLUMN IF NOT EXISTS image_width INTEGER"))
        conn.execute(text("ALTER TABLE series ADD COLUMN IF NOT EXISTS image_height INTEGER"))
    print("Clinical schema migration applied.")


if __name__ == "__main__":
    from app.db import init_db

    init_db.init_db()
    migrate()