"""The app that `uvicorn suro.main:app` starts. It calls the real AI, so a material costs money."""

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices, SystemClock
from suro.outside.access import CloudflareAccess, ScheduledJob
from suro.outside.anthropic import AnthropicAi, load_libraries
from suro.outside.ocr import OcrService
from suro.outside.storage import CloudStorage, LocalStorage
from suro.settings import (
    access,
    allowed_hosts,
    database_url,
    job_account,
    keyless,
    material_bucket,
    material_folder,
    ocr_url,
    tutor_advisor,
    web_origin,
)
from suro.tutor.tutor import TutorForm

bucket = material_bucket()
access_settings = access()
account = job_account()
outside = OutsideServices(
    ai=AnthropicAi(keyless=keyless()),
    clock=SystemClock(),
    storage=CloudStorage(bucket) if bucket else LocalStorage(material_folder()),
    # Only this computer has an address with no TLS, and no service account.
    ocr=OcrService(ocr_url(), signed=ocr_url().startswith("https://")),
    access=(
        CloudflareAccess(access_settings.team, access_settings.audience)
        if access_settings
        else None
    ),
    job=ScheduledJob(account) if account else None,
    after_start=load_libraries,
)
app = create_app(
    Database(database_url()),
    outside,
    web_origin=web_origin(),
    allowed_hosts=allowed_hosts(),
    tutor_form=TutorForm(advisor=tutor_advisor()),
)
