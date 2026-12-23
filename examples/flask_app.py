import os
import sys
from pathlib import Path

from flask import Flask, request

sys.path.insert(0, str(Path(__file__).parents[1] / "fixed/python"))
from verify_webhook import verify_cashfree_webhook

app = Flask(__name__)


@app.post("/webhook")
def webhook():
    try:
        event = verify_cashfree_webhook(
            request.get_data(),
            request.headers.get("x-webhook-timestamp", ""),
            request.headers.get("x-webhook-signature", ""),
            os.environ["CASHFREE_CLIENT_SECRET"],
        )
    except ValueError:
        return "invalid signature", 401
    app.logger.info("verified %s", event["type"])
    return "", 200
