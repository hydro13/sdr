"""Starting and stopping decoders in the web server."""

import asyncio

import sdr_web_server as server
from src.claude_sdr.parsers.adsb import ADSBParser


def test_quick_starts_leave_one_decoder(monkeypatch):
    running = set()

    class Decoder:
        def __init__(self):
            self.stopped = asyncio.Event()

        async def run(self, url, on_decoded):
            running.add(self)
            await self.stopped.wait()
            running.discard(self)

        async def stop(self):
            self.stopped.set()

    async def scenario():
        monkeypatch.setattr(server, 'decoder_lock', asyncio.Lock())
        await asyncio.gather(*(server.start_gateway_decoder('adsb') for _ in range(3)))
        await asyncio.sleep(0.01)
        assert len(running) == 1 and server.adsb_decoder in running
        await server.stop_gateway_decoder()
        assert not running and server.active_decoder is None

    monkeypatch.setattr(server, 'ADSBDecoder', Decoder)
    monkeypatch.setattr(server, 'parser', ADSBParser())
    asyncio.run(scenario())
