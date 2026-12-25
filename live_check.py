"""Read-only acceptance test for a running Krikbuzz server with aligned clocks."""

import argparse
import asyncio
from math import ceil
import time

from aiohttp import ClientSession, ClientTimeout


async def check(base):
    async with ClientSession(timeout=ClientTimeout(total=12)) as http:
        async def latest():
            async with http.get(base + "/api/matches") as response:
                response.raise_for_status()
                matches = (await response.json())["matches"]
                return next(m["latest"]["seq"] for m in matches if m["id"] == "demo")

        async def connect(seq):
            return await http.ws_connect(base + "/ws?matchId=demo&since=" + str(seq))

        async def collect(ws, after, boundary, count):
            delays = []
            while len(delays) < count:
                event = await ws.receive_json(timeout=6)
                if event["type"] != "ball":
                    continue
                after += 1
                assert event["seq"] == after, (after, event["seq"])
                if after > boundary:
                    delays.append(time.time() * 1000 - event["ts"])
            return delays

        start = await latest()
        clients = await asyncio.gather(*(connect(start) for _ in range(50)))
        try:
            boundary = await latest()
            results = await asyncio.gather(*(collect(ws, start, boundary, 4) for ws in clients))
            delays = sorted(ms for series in results for ms in series)
            print(f"50 clients, {len(delays)} receptions, p95 {delays[ceil(len(delays)*.95)-1]:.1f} ms, "
                  f"worst {max(delays):.1f} ms")
            assert min(delays) >= -50, "Check that the client and server clocks agree"
            assert max(delays) < 1000, "At least one ball arrived outside the one-second budget"
            await clients[0].close()
            since = boundary + 4
            await collect(clients[1], since, since, 2)
            async with http.get(base + "/api/matches/demo/balls?since=" + str(since)) as response:
                response.raise_for_status()
                missed = (await response.json())["balls"]
            assert len(missed) >= 2
            clients[0] = await connect(since)
            for expected in missed:
                while (event := await clients[0].receive_json(timeout=5))["type"] != "ball":
                    pass
                assert event["seq"] == expected["seq"] == since + 1
                for key in ("game", "innings", "result", "runs", "wickets", "legal"):
                    assert event[key] == expected[key], key
                since += 1
            await collect(clients[0], since, since, 1)
            print(f"Replayed {len(missed)} missed balls in order and received the next ball")
        finally:
            await asyncio.gather(*(ws.close() for ws in clients))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8090")
    asyncio.run(check(parser.parse_args().url.rstrip("/")))
