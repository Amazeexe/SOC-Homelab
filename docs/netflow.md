# Network Flow Monitoring & Threat Hunting

[← Back to main README](../README.MD) · [Documentation index](README.md)

OPNsense NetFlow v9 extends the existing firewall and IDS telemetry with flow-level visibility. This provides a second way to investigate network behavior, including traffic that does not produce an IDS alert.

## Pipeline

```text
OPNsense NetFlow v9
    -> Logstash NetFlow input (UDP/2055)
    -> Elasticsearch (opnsense-netflow-YYYY.MM.DD)
    -> Kibana flow dashboards and investigation queries
```

NetFlow records describe connections and traffic volumes rather than full packet payloads. The UDP flow transport is distinct from the existing TLS-protected Filebeat path; export is intended for the internal collector, not Internet exposure.

## Collector and enrichment

- Logstash decodes NetFlow records and retains exporter templates using its local template cache.
- Address-to-VLAN mapping is maintained in a YAML lookup so traffic can be grouped by logical network instead of requiring analysts to memorize subnets.
- Elasticsearch credentials are managed through the Logstash keystore rather than embedded in published configuration.
- Daily flow indices use a dedicated 90-day lifecycle policy, with one primary shard and zero replicas for the single-node Elasticsearch deployment.

## Validation

The collector was verified by checking the on-disk template cache and Logstash pipeline event counters. During one observed check, the pipeline reported 654 events in and 654 events out; indexed flows were subsequently confirmed in Kibana. Pipeline counters alone are not evidence that every exported packet was received or indexed, so downstream search validation was performed as well.

## Operational use cases

- Identify high-volume source/destination pairs and traffic trends by VLAN.
- Establish normal communication patterns across security zones.
- Pivot from an IDS or firewall alert to historical network activity.
- Investigate unexpected east-west connections and distinguish successful flows from denied attempts using firewall evidence.

NetFlow does not establish malicious intent, identify the contents of encrypted sessions, or replace endpoint and firewall evidence. These use cases are investigation objectives; individual behavioral detections still require validation.

See [Detection Engineering](detection-engineering.md) and [Elastic & Endpoint Telemetry](elastic-and-endpoint-telemetry.md).
