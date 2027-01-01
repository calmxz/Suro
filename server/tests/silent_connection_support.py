"""A proxy between Suro and Postgres whose connection can go silent, as in a lost network."""

import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from sqlalchemy.engine import make_url

COMMIT = b"COMMIT;"
CLAIM = b"UPDATE learner"
# The code of Postgres for a request that stops the command of another connection.
_CANCEL = (80877102).to_bytes(4)


@dataclass
class Silence:
    """The first connection that sends these bytes goes silent, in both directions."""

    at: bytes
    # Postgres still gets the bytes, and only its answer is lost.
    arrives: bool
    # Postgres does not learn that Suro closed the connection or stopped the command.
    hides_close: bool
    # Runs when the connection is silent.
    then: Callable[[], Awaitable[None]] | None = None
    began: asyncio.Event = field(default_factory=asyncio.Event)


class Proxy:
    def __init__(self, url: str) -> None:
        self._url = make_url(url)
        self.url = url
        self.silence: Silence | None = None
        # Seconds that each answer of Postgres takes longer.
        self.delay = 0.0
        self._tasks: set[asyncio.Task[None]] = set()
        self._opened = self._frozen = 0

    def freeze(self) -> None:
        """Each connection that is open now goes silent, as in a network that dropped them."""
        self._frozen = self._opened

    async def _connect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        assert task is not None
        self._tasks.add(task)
        number, self._opened = self._opened, self._opened + 1
        up_reader, up_writer = await asyncio.open_connection(self._url.host, self._url.port or 5432)
        silence: Silence | None = None

        async def answers() -> None:
            while data := await up_reader.read(65536):
                await asyncio.sleep(self.delay)
                if silence is None and number >= self._frozen:
                    writer.write(data)
                    await writer.drain()
            if silence is None:
                writer.close()

        back = asyncio.create_task(answers())
        try:
            while data := await reader.read(65536):
                if silence is not None or number < self._frozen:
                    continue
                wanted = self.silence
                if wanted is not None and wanted.began.is_set() and wanted.hides_close:
                    if data[4:8] == _CANCEL:
                        silence = wanted
                        continue
                elif wanted is not None and not wanted.began.is_set() and wanted.at in data:
                    silence = wanted
                    wanted.began.set()
                    if wanted.arrives:
                        up_writer.write(data)
                        await up_writer.drain()
                    if wanted.then is not None:
                        await wanted.then()
                    continue
                up_writer.write(data)
                await up_writer.drain()
            if silence is not None and silence.hides_close:
                await asyncio.Event().wait()
        except OSError:
            pass
        finally:
            back.cancel()
            await asyncio.gather(back, return_exceptions=True)
            up_writer.close()
            writer.close()

    @asynccontextmanager
    async def open(self) -> AsyncGenerator[None]:
        server = await asyncio.start_server(self._connect, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        proxied = self._url.set(host="127.0.0.1", port=port)
        self.url = proxied.render_as_string(hide_password=False)
        try:
            yield
        finally:
            server.close()
            for task in self._tasks:
                task.cancel()
            await asyncio.gather(*self._tasks, return_exceptions=True)
