"""Idempotent startup bootstrapping (sample files & optional env-configured demo account)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.db.models import Dataset, User
from app.services.data_generator import generate_synthetic_sales_df, save_sample_files
from app.services.data_pipeline import import_dataframe_to_dataset, map_and_clean_dataframe
from app.services.ml_pipeline import train_kmeans_model

logger = get_logger("retailiq.bootstrap")

DEMO_DATASET_NAME = "Synthetic T-Shirt Multi-Brand Demo (2025–2026)"
DEMO_DATASET_DESC = (
    "SYNTHETIC DEMONSTRATION DATA ONLY — 18,000+ generated e-commerce T-shirt records across "
    "10 brands, 20 Indian cities, and 2,400+ customers for analytics and K-Means clustering evaluation. "
    "Does NOT represent real sales figures from any named brand."
)


def seed_demo_dataset_for_user(db: Session, user: User, set_active: bool = True) -> Dataset:
    """Populate a user's isolated workspace with the synthetic demonstration dataset + trained K-Means model."""
    settings = get_settings()
    csv_path, _ = save_sample_files(settings.samples_dir)
    import pandas as pd

    if csv_path.exists():
        raw_df = pd.read_csv(csv_path)
    else:
        raw_df = generate_synthetic_sales_df(n_customers=2400, target_rows=18500, seed=42)

    clean_df, q_report = map_and_clean_dataframe(raw_df)
    dataset = Dataset(
        owner_id=user.id,
        name=DEMO_DATASET_NAME,
        description=DEMO_DATASET_DESC,
        source_filename="retailiq_demo_tshirt_sales.csv",
        is_synthetic=True,
        status="pending",
        currency="INR",
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    dataset = import_dataframe_to_dataset(db, dataset, clean_df, q_report)

    if set_active or not user.active_dataset_id:
        user.active_dataset_id = dataset.id
        db.commit()

    # Train default K-Means model automatically
    try:
        train_kmeans_model(
            db=db,
            dataset=dataset,
            owner_id=user.id,
            k_mode="auto",
            max_k=8,
            outlier_method="winsorize_iqr",
            random_state=42,
            n_init=20,
        )
    except Exception as exc:
        logger.warning("Auto-training default K-Means model failed for %s: %s", dataset.id, exc)

    return dataset


def bootstrap_application(db: Session) -> None:
    """Run safe, idempotent first-run setup."""
    settings = get_settings()
    try:
        save_sample_files(settings.samples_dir)
        logger.info("Sample CSV/XLSX demonstration datasets ready.")
    except Exception as exc:
        logger.warning("Failed to prepare sample files: %s", exc)

    # Seed pre-configured demo user ONLY when explicitly supplied via environment variables (no hardcoded passwords!)
    if settings.seed_demo_data and settings.demo_user_email and settings.demo_user_password:
        email = settings.demo_user_email.strip().lower()
        existing = db.query(User).filter(User.email == email).first()
        if not existing:
            user = User(
                email=email,
                full_name=settings.demo_user_name,
                password_hash=hash_password(settings.demo_user_password),
                role="admin",
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            seed_demo_dataset_for_user(db, user, set_active=True)
            logger.info("Seeded env-configured demo account and synthetic dataset for %s", email)
        elif not db.query(Dataset.id).filter(Dataset.owner_id == existing.id).first():
            seed_demo_dataset_for_user(db, existing, set_active=True)
