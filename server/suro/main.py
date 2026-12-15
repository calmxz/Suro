"""The app that `uvicorn suro.main:app` starts."""

from suro.app import create_app
from suro.database import Database
from suro.outside import OutsideServices, ScriptedAi, SystemClock
from suro.settings import database_url, web_origin

# The AI is scripted until the first ticket that calls a model, so a start costs nothing.
app = create_app(
    Database(database_url()),
    OutsideServices(ai=ScriptedAi(), clock=SystemClock()),
    web_origin=web_origin(),
)
