from workers import asgi

from moneythread.app import create_app
from moneythread.scheduled import run_scheduled_sync


class Default(asgi.entrypoint(create_app())):
    async def scheduled(self, controller, env, ctx):
        # The runtime passes (controller, env, ctx), but only self.env carries the secrets.
        await run_scheduled_sync(self.env)
