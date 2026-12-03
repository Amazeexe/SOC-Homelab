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

## Configuration artifacts

The NetFlow pipeline runs independently of the main Filebeat/Suricata pipeline, with one configured worker. Its input binds to the internal security-services address. The filter copies IPv4 addresses, transport ports, packet counts and byte counts into ECS fields, and translates protocol numbers 6, 17 and 1 into TCP, UDP and ICMP labels.

The same regex dictionary classifies source and destination addresses. When both labels begin with `VLAN`, the pipeline distinguishes intra-VLAN from inter-VLAN traffic; all other combinations (including untagged LAN and unmapped addresses) are classified as `other`. This is IP-subnet-based inference, not direct observation of 802.1Q tags.

The Elasticsearch output uses HTTPS and CA trust with keystore-backed credentials. Logstash-managed templates and ILM are disabled for this output because the composable template attaches the lifecycle policy in Elasticsearch itself. The daily indices are eligible for deletion at 90 days of index age, without a rollover action. The template uses native IP mappings, integer ports, long byte/packet counts, keyword labels and priority 250.

Published configuration snapshots:

- [Logstash pipeline definitions](../configs/sanitized/logstash-pipelines.yml)
- [NetFlow pipeline](../configs/sanitized/netflow.conf)
- [VLAN mapping dictionary](../configs/sanitized/vlan-mapping.yml)
- [90-day ILM policy](../configs/sanitized/netflow-ilm-policy.json)
- [Composable index template](../configs/sanitized/netflow-index-template.json)

The JSON files contain the policy and template request bodies, omitting server-generated GET-response metadata. The template should be installed after its referenced lifecycle policy. Deployment paths and internal addresses are retained for context; these files are not a turnkey deployment.

## Validation

The collector was verified by checking the on-disk template cache and Logstash pipeline event counters. During one observed check, the pipeline reported 654 events in and 654 events out; indexed flows were subsequently confirmed in Kibana. Pipeline counters alone are not evidence that every exported packet was received or indexed, so downstream search validation was performed as well.

The December 3, 2026 ILM response also showed six daily NetFlow indices associated with the custom policy and the expected composable template. This verifies policy association, not that a 90-day deletion has already occurred.

### Indexed flow evidence

A [sanitized sample event](../configs/sanitized/netflow-sample-event.json) from the December 3, 2026 daily index demonstrates the enrichment of an observed TCP flow from the domain workstation to the Elasticsearch service.

| Field | Observed value |
|---|---|
| Source | `192.168.50.171:54991` |
| Destination | `192.168.40.10:9200` |
| Network transport | TCP |
| Network packets | 14 |
| Network bytes | 6,730 |
| Source VLAN | VLAN50-Workstation |
| Destination VLAN | VLAN40-Security |
| Traffic classification | inter-vlan |

The event retains the original NetFlow fields alongside the normalized ECS fields. The matching raw and normalized byte counts, packet counts, IP addresses and ports provide evidence that the field-copy logic is working. The destination port and known service placement are consistent with expected Elasticsearch communication; a flow record alone does not establish the application payload or authentication outcome.

The sample contains the original document's `_source` rather than the duplicated Elasticsearch search-response fields and document metadata. The public next-hop address has been replaced with the RFC 5737 documentation address `192.0.2.1`; it is not an observed next hop. Internal addresses and other event values are preserved.

## Operational use cases

- Identify high-volume source/destination pairs and traffic trends by VLAN.
- Establish normal communication patterns across security zones.
- Pivot from an IDS or firewall alert to historical network activity.
- Investigate unexpected east-west connections and distinguish successful flows from denied attempts using firewall evidence.

NetFlow does not establish malicious intent, identify the contents of encrypted sessions, or replace endpoint and firewall evidence. These use cases are investigation objectives; individual behavioral detections still require validation.

See [Detection Engineering](detection-engineering.md) and [Elastic & Endpoint Telemetry](elastic-and-endpoint-telemetry.md).
