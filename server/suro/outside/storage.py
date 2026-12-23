"""Suro's own copy of each material."""

import asyncio
import os
import secrets
from pathlib import Path

from suro.database import refuse_inside_a_transaction


class LocalStorage:
    """A folder on this computer. Cloud storage replaces it later."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    async def save(self, name: str, data: bytes) -> str:
        refuse_inside_a_transaction()
        # The random part keeps two databases that share the folder apart.
        stem, suffix = os.path.splitext(name)
        path = self.folder / f"{stem}-{secrets.token_hex(8)}{suffix}"
        await asyncio.to_thread(self.folder.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(_write_new_file, path, data)
        return str(path)

    async def load(self, path: str) -> bytes:
        refuse_inside_a_transaction()
        return await asyncio.to_thread(Path(path).read_bytes)

    async def delete(self, path: str) -> None:
        refuse_inside_a_transaction()
        await asyncio.to_thread(Path(path).unlink, missing_ok=True)


def _write_new_file(path: Path, data: bytes) -> None:
    # Mode "x" never overwrites a file.
    with path.open("xb") as file:
        file.write(data)
