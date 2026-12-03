# Sanitized Configuration Artifacts

These files are sanitized reference snapshots of configuration used in the SOC homelab. Some predate the November/December reverse-proxy and detection updates; they are not a complete current configuration export. They are included to show how the telemetry pipeline, TLS trust, ECS normalization, and local IDS rules are implemented without publishing credentials, private keys, service tokens, or other sensitive material.

## Files

| File | Purpose |
|---|---|
| [`sanitized/filebeat-opnsense.yml`](sanitized/filebeat-opnsense.yml) | OPNsense Filebeat inputs and TLS-encrypted forwarding to Logstash on TCP/5044. |
| [`sanitized/logstash-opnsense.conf`](sanitized/logstash-opnsense.conf) | Beats ingestion, Suricata ECS enrichment, severity tagging, firewall/DNS/DHCP/auth parsing, verified TLS to Elasticsearch, and index routing. |
| [`sanitized/elasticsearch.yml`](sanitized/elasticsearch.yml) | Elasticsearch security and TLS configuration, including the HTTP certificate chain used by Kibana, Logstash, and Elastic Agent clients. |
| [`sanitized/kibana.yml`](sanitized/kibana.yml) | Kibana HTTPS, Elasticsearch trust, Fleet output configuration, and sanitized service-account/encryption settings. |
| [`sanitized/suricata-local.rules`](sanitized/suricata-local.rules) | Active custom internal reconnaissance and SSH brute-force Suricata rules used for lab detection testing. |
| [`sanitized/suricata-alerts-ecs-template.json`](sanitized/suricata-alerts-ecs-template.json) | Elasticsearch index template that maps Suricata alert fields to ECS-compatible types, including `source.ip` and `destination.ip` as native `ip` fields. |
| [`sanitized/logstash-pipelines.yml`](sanitized/logstash-pipelines.yml) | Separate main and NetFlow pipelines; one worker for NetFlow. |
| [`sanitized/netflow.conf`](sanitized/netflow.conf) | NetFlow v9 UDP input, template cache, ECS field copying, VLAN enrichment, HTTPS output with keystore references. |
| [`sanitized/vlan-mapping.yml`](sanitized/vlan-mapping.yml) | Regex-based IPv4 subnet classification. |
| [`sanitized/netflow-ilm-policy.json`](sanitized/netflow-ilm-policy.json) | Request body for the `homelab-netflow-90-day` policy. |
| [`sanitized/netflow-index-template.json`](sanitized/netflow-index-template.json) | Request body for the `opnsense-netflow-template` composable template. |
| [`sanitized/netflow-sample-event.json`](sanitized/netflow-sample-event.json) | Sanitized observed NetFlow document demonstrating ECS normalization and inter-VLAN classification; public next-hop address replaced with a documentation address. |
| [`sanitized/elastic-custom-detections.ndjson`](sanitized/elastic-custom-detections.ndjson) | Curated export of the internal NetFlow and external firewall ES\|QL scan rules. |
| [`sanitized/internal-syn-scan-alert.json`](sanitized/internal-syn-scan-alert.json) | Selected observed alert fields demonstrating internal NetFlow aggregate detection. |
| [`sanitized/external-syn-scan-alert.json`](sanitized/external-syn-scan-alert.json) | Selected observed WAN alert fields with public source address replaced by a documentation address. |

| [`sanitized/identity-events-mapping.json`](sanitized/identity-events-mapping.json) | Observed Entra event index mapping in create-index request-body form. |
| [`sanitized/identity-events-validation.json`](sanitized/identity-events-validation.json) | Three observed identity event types and timestamps without personal identifiers. |

## Telemetry Flow

```text
OPNsense
  └─ Filebeat
       └─ TLS / TCP 5044
            └─ Logstash
                 ├─ Suricata alerts -> suricata-alerts-ecs-*
                 ├─ Suricata events -> suricata-logs-*
                 ├─ Firewall logs   -> firewall-logs-*
                 ├─ DNS logs        -> dns-logs-*
                 ├─ DHCP logs       -> dhcp-logs-*
                 └─ OPNsense auth   -> opnsense-auth-*

Logstash -- verified TLS --> Elasticsearch -> Kibana / Elastic Security
```

## ECS Normalization

Suricata alert events are normalized in Logstash with:

```text
event.kind     = alert
event.category = intrusion_detection
event.type     = allowed
```

The dedicated `suricata-alerts-ecs-*` template maps the core network fields using ECS-compatible types:

```text
source.ip       -> ip
destination.ip  -> ip
source.port     -> long
destination.port-> long
```

This allows Elastic Security rules to use native IP/CIDR queries instead of string-based workarounds.

## Security Notes

- Passwords, API keys, service-account tokens, encryption keys, private keys, Vault tokens, and unseal material are not included.
- Certificate and key paths are retained because they document service relationships; certificate/key contents are not published.
- Values such as `<REDACTED>` and `<CA_FINGERPRINT>` are placeholders.
- These files document the homelab architecture and are not intended to be copied unchanged into another environment.
- Logstash validates the Elasticsearch certificate chain and server identity using the internal root CA with `ssl_verification_mode => "full"`.

## Additional artifacts to publish

The Entra Python monitor is published in [`../scripts/cloud-identity-monitor/`](../scripts/cloud-identity-monitor/README.md). The Nginx reverse-proxy configuration remains to be collected. Sanitized copies should be added from the actual deployed files rather than reconstructed from documentation. Never include real credentials, tokens, keystore contents, public IP addresses, or private keys.
