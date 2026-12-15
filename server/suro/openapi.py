"""Prints the schema that the server publishes. It needs no server and no database."""

import json

from suro.main import app

if __name__ == "__main__":
    print(json.dumps(app.openapi(), indent=2))
