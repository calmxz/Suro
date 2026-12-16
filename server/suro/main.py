"""The app that `uvicorn suro.main:app` starts. It calls the real AI, so a material costs money."""

from suro.app import create_app
from suro.database import Database
from suro.outside import AnthropicAi, LocalStorage, OutsideServices, SystemClock
from suro.settings import allowed_hosts, database_url, material_folder, web_origin

app = create_app(
    Database(database_url()),
    OutsideServices(ai=AnthropicAi(), clock=SystemClock(), storage=LocalStorage(material_folder())),
    web_origin=web_origin(),
    allowed_hosts=allowed_hosts(),
)
