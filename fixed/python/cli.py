import base64
import json
import sys

from verify_webhook import verify_cashfree_webhook

i = json.load(sys.stdin)
try:
    verify_cashfree_webhook(base64.b64decode(i["body_b64"]), i["timestamp"], i["signature"], i["secret"])
except ValueError:
    sys.exit(1)
