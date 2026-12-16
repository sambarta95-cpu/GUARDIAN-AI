import asyncio
import os
import uvicorn

from api.app import app
from bot.main import main as run_bot


async def start_all() -> None:
    port = int(os.environ.get("PORT", "8000"))
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    server = uvicorn.Server(config)
    await asyncio.gather(
        server.serve(),
        run_bot(),
    )


if __name__ == "__main__":
    asyncio.run(start_all())
