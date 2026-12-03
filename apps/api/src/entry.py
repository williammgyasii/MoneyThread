from workers import asgi

from moneythread.app import create_app

Default = asgi.entrypoint(create_app())
