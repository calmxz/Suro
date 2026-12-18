"""The app that `uvicorn suro.main:app` starts. It calls the real AI, so a material costs money."""

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices, SystemClock
from suro.outside.anthropic import AnthropicAi
from suro.outside.storage import LocalStorage
from suro.settings import (
    allowed_hosts,
    database_url,
    material_folder,
    tutor_advisor,
    tutor_two_calls,
    web_origin,
)
from suro.tutor import TutorForm

app = create_app(
    Database(database_url()),
    OutsideServices(ai=AnthropicAi(), clock=SystemClock(), storage=LocalStorage(material_folder())),
    web_origin=web_origin(),
    allowed_hosts=allowed_hosts(),
    tutor_form=TutorForm(advisor=tutor_advisor(), two_calls=tutor_two_calls()),
)
