"""The app that `uvicorn suro.main:app` starts. It calls the real AI, so a material costs money."""

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices, SystemClock
from suro.outside.access import CloudflareAccess, ScheduledJob
from suro.outside.anthropic import AnthropicAi, load_libraries
from suro.outside.storage import CloudStorage, LocalStorage
from suro.settings import (
    access,
    allowed_hosts,
    database_url,
    job_account,
    material_bucket,
    material_folder,
    tutor_advisor,
    web_origin,
)
from suro.tutor.tutor import TutorForm

bucket = material_bucket()
team = access()
account = job_account()
app = create_app(
    Database(database_url()),
    OutsideServices(
        ai=AnthropicAi(),
        clock=SystemClock(),
        storage=CloudStorage(bucket) if bucket else LocalStorage(material_folder()),
        access=CloudflareAccess(*team) if team else None,
        job=ScheduledJob(account) if account else None,
        after_start=load_libraries,
    ),
    web_origin=web_origin(),
    allowed_hosts=allowed_hosts(),
    tutor_form=TutorForm(advisor=tutor_advisor()),
)
