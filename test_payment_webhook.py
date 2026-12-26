import time
import json
import hmac
import hashlib
import requests

secret = "whsec_aiopen_r2_test"
timestamp = str(int(time.time()))

payload = {
    "payment_id": "pay_test_003",
    "order_id": 3,
    "amount": "320.00",
    "status": "SUCCESS"
}

raw_body = json.dumps(payload, separators=(",", ":")).encode()
signed_payload = timestamp.encode() + b"." + raw_body

signature = hmac.new(
    secret.encode(),
    signed_payload,
    hashlib.sha256
).hexdigest()

response = requests.post(
    "http://127.0.0.1:8000/api/payments/webhook",
    data=raw_body,
    headers={
        "Content-Type": "application/json",
        "Payment-Signature": f"t={timestamp},v1={signature}"
    }
)

print(response.status_code)
print(response.text)