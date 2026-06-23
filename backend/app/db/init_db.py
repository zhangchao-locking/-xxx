"""Create tables for local development (Alembic can be added later)."""

from app.core.database import Base, engine
from app.models import (  # noqa: F401
    ai_segmentation_result,
    annotation_set,
    annotation_version,
    clinical_user,
    patient,
    report_document,
    report_template,
    series,
    study,
    research_dataset,
    research_dataset_member,
    research_experiment,
    research_literature_job,
    research_user,
    quantification_result,
    task,
)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    print("Database tables created.")


if __name__ == "__main__":
    init_db()