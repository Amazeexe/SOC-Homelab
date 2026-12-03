import json
import hashlib
import base64
import requests
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
EVENT_LOG = BASE_DIR / "identity_events.jsonl"

KEY_FILE = Path.home() / "zmh-identity-api-key.json"
CA_FILE = "/etc/ssl/homelab/homelab-ca-chain.pem"

ELASTIC_URL = "https://192.168.40.10:9200"
INDEX_NAME = "zmh-identity-events"

# Exclude our known mislabeled test event
EXCLUDED_TIMESTAMPS = {
    "2026-11-22T02:57:33.120219+00:00"
}

# Load the restricted Elasticsearch API key
with open(KEY_FILE, "r", encoding="utf-8") as file:
    credentials = json.load(file)

key_pair = f"{credentials['id']}:{credentials['api_key']}"

encoded_key = base64.b64encode(
    key_pair.encode("utf-8")
).decode("ascii")

headers = {
    "Authorization": f"ApiKey {encoded_key}",
    "Content-Type": "application/json"
}

created = 0
duplicates = 0
skipped = 0

# Read each event from the local JSONL file
with open(EVENT_LOG, "r", encoding="utf-8") as file:
    for line_number, line in enumerate(file, start=1):
        if not line.strip():
            continue

        event = json.loads(line)

        if event["timestamp"] in EXCLUDED_TIMESTAMPS:
            print(f"[SKIP] Mislabeled event on line {line_number}")
            skipped += 1
            continue

        # Generate a consistent ID for each event
        event_json = json.dumps(event, sort_keys=True)

        document_id = hashlib.sha256(
            event_json.encode("utf-8")
        ).hexdigest()

        # Create the Elasticsearch document
        document = {
            **event,
            "@timestamp": event["timestamp"]
        }

        url = f"{ELASTIC_URL}/{INDEX_NAME}/_create/{document_id}"

        try:
            response = requests.put(
                url,
                headers=headers,
                json=document,
                params={"refresh": "wait_for"},
                verify=CA_FILE,
                timeout=30
            )
        except requests.exceptions.RequestException as error:
            print(f"[ERROR] Connection failed: {error}")
            raise SystemExit(1)

        if response.status_code == 201:
            print(f"[SENT] {event['event_type']}")
            created += 1

        elif response.status_code == 409:
            print(f"[EXISTS] {event['event_type']}")
            duplicates += 1

        else:
            print(f"[ERROR] HTTP {response.status_code}")
            print(response.text[:500])
            raise SystemExit(1)

print("-----------------------------")
print(f"[+] New documents: {created}")
print(f"[+] Already indexed: {duplicates}")
print(f"[+] Excluded events: {skipped}")
