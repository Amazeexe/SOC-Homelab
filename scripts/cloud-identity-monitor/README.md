# Entra ID Identity Monitor

[Project documentation and validation](../../docs/cloud-identity-monitoring.md) · [Homelab overview](../../README.MD)

Two manually executed Python scripts monitor changes to an authorized Entra test tenant and forward structured identity events to Elasticsearch. These source files reproduce the deployed lab logic as supplied, including the historical test-event exclusion; they are not a production-ready service.

## Components

- [main.py](main.py): acquire a Microsoft Graph application token, retrieve users, compare snapshots by object ID, and append JSONL events.
- [send_events.py](send_events.py): send events through the Elasticsearch create-document API using deterministic SHA-256 IDs and TLS verification.
- [requirements.txt](requirements.txt): the three directly imported third-party packages at their observed installed versions (not a complete dependency lock).
- [.env.example](.env.example) and [api-key.example.json](api-key.example.json): placeholder-only configuration examples.
- [Identity index mapping](../../configs/sanitized/identity-events-mapping.json): observed mapping in create-index request-body form.
- [Indexed event evidence](../../configs/sanitized/identity-events-validation.json): selected non-identifying fields from three observed documents.

## Configuration and execution

Use an authorized test tenant, an application registration with read-only Graph application permissions sufficient to retrieve the selected user properties, and administrator consent where required. The exact granted permissions must be verified in the tenant; do not grant directory write access for this monitor.

Create a virtual environment and install the direct dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
chmod 600 .env
```

Populate the local .env with the tenant ID, client ID and client secret. Keep it private. Provision the Elasticsearch index with the supplied mapping before forwarding, and create a narrowly scoped API key authorized to create documents in that index. Store the key ID and secret in the JSON structure shown in api-key.example.json, at the executing user's home directory as zmh-identity-api-key.json, with owner-only permissions. The configured Elasticsearch URL, index name and CA bundle path in send_events.py are lab-specific; adapt them to the deployment and retain TLS verification.

Run from the project directory as the dedicated application user:

```bash
umask 077
.venv/bin/python main.py
# On a later run after an authorized test directory change:
.venv/bin/python main.py
# Once identity_events.jsonl exists:
.venv/bin/python send_events.py
```

The first successful run establishes a baseline and does not label existing accounts as newly created. Subsequent runs append detected state changes. The sender treats HTTP 201 as newly created and HTTP 409 as an existing document; a repeated send of the same serialized event yields the same document ID. No cron job or systemd service is configured in the documented deployment.

## Limitations and safe handling

The snapshot monitor stops if Graph reports additional pages rather than saving a partial directory. It does not currently implement pagination, account deletion detection, audit attribution, atomic snapshot replacement, or continuous scheduling. Changes between polls may be missed. The event sender reads the whole local log and has a historical exclusion for one mislabeled test event; a configurable exclusion or explicit correction workflow is future work.

The scripts print or store user identifiers and directory attributes. Restrict access to local state, logs and console output; review retention and permissions. The repository excludes runtime JSON/JSONL records, credentials, tokens and actual directory data. The expanded .gitignore is a repository safeguard, not encryption or a change to the deployed container. Never commit secrets or use force-add to bypass it.

Source code and dependency pins are supplied from the lab; installation, live Graph authentication and re-execution were not performed as part of this documentation update.
