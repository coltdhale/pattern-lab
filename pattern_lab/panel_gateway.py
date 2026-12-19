"""Fixed-destination TCP ingress for the loopback-published lab panel.

The learner stays on an internal Docker network. This small relay supports
HTTP and WebSocket traffic without interpreting client-supplied destinations.
"""
import asyncio


async def relay(reader, writer):
    while data := await reader.read(32 * 1024):
        writer.write(data)
        await asyncio.wait_for(writer.drain(), timeout=30)


async def serve():
    slots = asyncio.Semaphore(32)

    async def handle(reader, writer):
        upstream = None
        if slots.locked():
            writer.close()
            await writer.wait_closed()
            return
        async with slots:
            try:
                upstream_reader, upstream = await asyncio.wait_for(
                    asyncio.open_connection('pattern-lab', 8000), timeout=5)
                tasks = [
                    asyncio.create_task(relay(reader, upstream)),
                    asyncio.create_task(relay(upstream_reader, writer)),
                ]
                try:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
            except (OSError, TimeoutError):
                pass
            finally:
                for connection in (upstream, writer):
                    if connection is not None:
                        connection.close()
                        try:
                            await connection.wait_closed()
                        except OSError:
                            pass

    server = await asyncio.start_server(handle, '0.0.0.0', 8000, limit=64 * 1024)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(serve())
