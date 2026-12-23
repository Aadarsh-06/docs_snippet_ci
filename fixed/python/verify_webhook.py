import base64
import hashlib
import hmac
import json


def verify_cashfree_webhook(raw_body: bytes, timestamp: str, signature: str, secret: str) -> dict:
    """Return the parsed event, or raise ValueError if the signature is wrong.

    raw_body must be the exact bytes received. Do not parse and re-serialise it first.
    """
    digest = hmac.new(secret.encode(), timestamp.encode() + raw_body, hashlib.sha256).digest()
    expected = base64.b64encode(digest)
    if not hmac.compare_digest(expected, signature.encode()):
        raise ValueError("Webhook signature does not match")
    return json.loads(raw_body)
