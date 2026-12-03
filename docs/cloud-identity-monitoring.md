# Cloud Identity Monitoring — Microsoft Entra ID

[← Back to main README](../README.MD) · [Documentation index](README.md) · [Python source and usage](../scripts/cloud-identity-monitor/README.md)

A Python-based identity monitor extends the lab beyond on-premises Active Directory into a Microsoft Entra ID test tenant. It integrates Microsoft Graph directory-state monitoring with Elasticsearch, using two manually executed scripts on an Ubuntu LXC in the security-services VLAN.

## Architecture

```text
Entra application registration / MSAL client-credentials authentication
    -> Microsoft Graph v1.0 /users
    -> main.py (compare current and previous snapshots by object ID)
    -> identity_events.jsonl (structured UTC-timestamped events)
    -> send_events.py (API key, SHA-256 document ID, HTTPS)
    -> Elasticsearch / zmh-identity-events
    -> Kibana queries and future detection rules
```

The monitor requests a Microsoft Graph token using the .default scope and selects id, displayName, userPrincipalName, accountEnabled and userType. It establishes a baseline on the first successful run and compares later directory states by stable object ID. It does not save a partial snapshot if Graph returns an additional-page link.

## Implemented behavior

| Event type | Detection logic | Indexed evidence |
|---|---|---|
| user_created | ID present now but absent from prior snapshot | Implemented; no matching document in supplied search |
| account_disabled | accountEnabled changes from true to false | 2 observed documents |
| account_enabled | accountEnabled changes from false to true | 1 observed document |

Each detected change is appended to a local JSONL file with a UTC observation timestamp. This is state-change monitoring, not the Entra audit log: the timestamp is when the monitor observed the change, not necessarily when the administrator performed it. The monitor cannot independently identify the actor, determine authorization, or establish malicious intent.

## Secure forwarding and duplicate handling

The sender reads the event log, excludes one known mislabeled historical test event, sorts the event's JSON keys and calculates a SHA-256 document ID. It sends a PUT to Elasticsearch's _create endpoint with that ID and maps the event timestamp to @timestamp. HTTP 201 counts as a new document; HTTP 409 counts as an existing document. This implements idempotent delivery for identical serialized events, not deduplication of all semantically equivalent identity changes.

The sender loads its restricted Elasticsearch API key from a separate file in the application user's home directory, constructs the API key Authorization header, and verifies TLS using the internal CA bundle. The Graph credentials are loaded from a local .env file observed with 0600 permissions. No actual credentials, directory snapshots, user-identifying events or API key file are published.

## Troubleshooting and validation

Initial Graph requests returned HTTP 403. Application permissions and administrator consent were corrected, after which directory retrieval worked. Earlier controlled account creation and disablement exercises validated the state-change approach. A valid access token alone does not guarantee that the application is authorized to read a resource.

Elasticsearch returned three documents and no shard failures. The mapping confirms event_type is a keyword field directly, not a text field with a keyword subfield. The original event_type.keyword aggregation therefore returned no buckets; a source-filtered search confirmed the three recorded event types.

| Observed event type | Observation timestamp (UTC) |
|---|---|
| account_disabled | 2026-11-22 02:54:46.270894 |
| account_disabled | 2026-11-22 02:59:43.740319 |
| account_enabled | 2026-11-22 03:00:13.253317 |

This is evidence of successful SIEM ingestion of disablement and re-enablement events; it does not validate an indexed account-creation event, a Security detection alert, or duplicate-replay behavior. The source contains the corresponding logic, but those results require separate evidence.

- [Python project and dependency versions](../scripts/cloud-identity-monitor/README.md)
- [Elasticsearch index mapping](../configs/sanitized/identity-events-mapping.json)
- [Selected observed indexed fields](../configs/sanitized/identity-events-validation.json)

## Operational limitations and next steps

The scripts run manually; neither automated cron nor a matching systemd service is configured. The implementation is a small-tenant proof of concept. Future work includes Graph pagination, deleted-account detection, protected and atomic state writes, scheduling, configurable handling of test-event corrections, replay validation, retention controls, and Elastic Security rules for identity changes.

The exact Graph permissions and key privileges should be verified before any broader deployment. Local user data and logs need restricted permissions and appropriate retention. The public source is a reference snapshot of the supplied implementation; no live configuration was modified.
