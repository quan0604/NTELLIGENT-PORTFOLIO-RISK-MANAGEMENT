"""Exercise queued PDF/XLSX reports in the candidate's isolated PostgreSQL DB."""

from datetime import UTC, date, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import subprocess
import sys

from openpyxl import load_workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.models import Portfolio, ReportJob, User
from app.services.reports import create_job

engine = create_engine(os.environ["DATABASE_URL"])
now = datetime.now(UTC)
with Session(engine, expire_on_commit=False) as db:
    user = User(email="sec02-smoke@example.invalid", display_name="SEC-02 smoke", password_hash="unused")
    db.add(user)
    db.flush()
    portfolio = Portfolio(user_id=user.id, name="SEC-02 smoke", base_currency="USD", created_at=now, updated_at=now)
    db.add(portfolio)
    db.commit()
    jobs = [create_job(db, portfolio=portfolio, created_by=user.id, period_kind="custom",
                       period_start=date(2026, 11, 2), period_end=date(2026, 11, 11),
                       fmt=fmt, include_ai_summary=False, now=now).id for fmt in ("pdf", "xlsx")]
    subprocess.run([sys.executable, "-m", "app.worker", "--once", "--job", "build-reports"], check=True)
    db.expire_all()
    for job_id in jobs:
        job = db.get(ReportJob, job_id)
        assert job and job.status == "done", (job.status, job.error_code) if job else "missing job"
        content = (Path("/data/reports") / job.file_path).read_bytes()
        assert sha256(content).hexdigest() == job.file_sha256
        if job.format == "pdf":
            assert content.startswith(b"%PDF")
        else:
            assert load_workbook(BytesIO(content)).active is not None
        print(f"QUEUED_{job.format.upper()}=PASS")
engine.dispose()
