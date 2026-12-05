"""Plain Postgres on 127.0.0.1 in front of a TLS-only Postgres (Neon), for wrangler's local Hyperdrive.

Python Workers can't open TLS to the database themselves, and wrangler's local Hyperdrive only adds TLS for
JavaScript drivers, so the Worker talks plain Postgres to this proxy and the proxy talks TLS to Neon.

    uv run python scripts/pg_tls_proxy.py <neon-host> <local-port>

Listens on 127.0.0.1 only: nothing off this laptop can reach it.
"""

import asyncio
import ssl
import struct
import sys

SSL_REQUEST = struct.pack("!ii", 8, 80877103)
AUTH_SASL = 10


async def pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    finally:
        writer.close()


def without_channel_binding(body: bytes) -> bytes:
    """Neon offers SCRAM-SHA-256-PLUS because its leg is TLS. A client on the plain leg can't bind to that TLS,
    and declining an offered PLUS reads as a downgrade attack, so the offer reaches the client without it."""
    mechanisms = [m for m in body[4:].split(b"\0") if m and not m.endswith(b"-PLUS")]
    return struct.pack("!i", AUTH_SASL) + b"".join(m + b"\0" for m in mechanisms) + b"\0"


async def pass_login_offer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    kind = await reader.readexactly(1)
    length = struct.unpack("!i", await reader.readexactly(4))[0]
    body = await reader.readexactly(length - 4)
    if kind == b"R" and struct.unpack("!i", body[:4])[0] == AUTH_SASL:
        body = without_channel_binding(body)
    writer.write(kind + struct.pack("!i", len(body) + 4) + body)
    await writer.drain()


async def serve(host: str, port: int) -> None:
    context = ssl.create_default_context()

    async def handle(client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter) -> None:
        # pg8000 asks for TLS first; the answer is no (the leg to Neon is the TLS one), as Hyperdrive answers.
        first = await client_reader.readexactly(8)
        if first == SSL_REQUEST:
            client_writer.write(b"N")
            await client_writer.drain()
            first = b""
        reader, writer = await asyncio.open_connection(host, 5432)
        writer.write(SSL_REQUEST)
        await writer.drain()
        if await reader.readexactly(1) != b"S":
            client_writer.close()
            writer.close()
            return
        await writer.start_tls(context, server_hostname=host)
        writer.write(first)
        to_server = asyncio.create_task(pipe(client_reader, writer))
        try:
            await pass_login_offer(reader, client_writer)
            await pipe(reader, client_writer)
        finally:
            to_server.cancel()

    server = await asyncio.start_server(handle, "127.0.0.1", port)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(serve(sys.argv[1], int(sys.argv[2])))
