import json


def log(event: str, **fields) -> None:
    # Workers Logs indexes JSON lines written to stdout.
    print(json.dumps({"event": event, **fields}))
