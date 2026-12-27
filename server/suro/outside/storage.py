"""Suro's own copy of each material."""

import asyncio
import contextlib
import os
import secrets
from pathlib import Path

lazy from google.api_core.exceptions import NotFound, PreconditionFailed
lazy from google.cloud import storage

from suro.database import refuse_inside_a_transaction


class LocalStorage:
    """A folder on this computer."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    async def save(self, name: str, data: bytes) -> str:
        refuse_inside_a_transaction()
        path = self.folder / _new_name(name)
        await asyncio.to_thread(self.folder.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(_write_new_file, path, data)
        return str(path)

    async def load(self, path: str) -> bytes:
        refuse_inside_a_transaction()
        return await asyncio.to_thread(Path(path).read_bytes)

    async def delete(self, path: str) -> None:
        refuse_inside_a_transaction()
        await asyncio.to_thread(Path(path).unlink, missing_ok=True)


class CloudStorage:
    """A private bucket on Google Cloud."""

    def __init__(self, bucket: str, client: storage.Client | None = None) -> None:
        self._name = bucket
        self._client = client

    def _bucket(self) -> storage.Bucket:
        # Made at the first use, because the client looks for its credentials when it is made.
        if self._client is None:
            self._client = storage.Client()
        return self._client.bucket(self._name)

    async def save(self, name: str, data: bytes) -> str:
        refuse_inside_a_transaction()
        path = _new_name(name)
        await asyncio.to_thread(self._upload, path, data)
        return path

    def _upload(self, path: str, data: bytes) -> None:
        # Generation 0 never overwrites a file, so the client can try again after a lost reply. The
        # name is new, so a file with it is the one of the first try.
        with contextlib.suppress(PreconditionFailed):
            self._bucket().blob(path).upload_from_string(
                data, content_type="application/octet-stream", if_generation_match=0
            )

    async def load(self, path: str) -> bytes:
        refuse_inside_a_transaction()
        return await asyncio.to_thread(lambda: self._bucket().blob(path).download_as_bytes())

    async def delete(self, path: str) -> None:
        refuse_inside_a_transaction()
        await asyncio.to_thread(self._delete, path)

    def _delete(self, path: str) -> None:
        with contextlib.suppress(NotFound):
            self._bucket().delete_blob(path)


def _new_name(name: str) -> str:
    # The random part keeps two databases that share the place apart.
    stem, suffix = os.path.splitext(name)
    return f"{stem}-{secrets.token_hex(8)}{suffix}"


def _write_new_file(path: Path, data: bytes) -> None:
    # Mode "x" never overwrites a file.
    with path.open("xb") as file:
        file.write(data)
