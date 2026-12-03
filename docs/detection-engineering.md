# Detection Engineering & Validation

[← Back to main README](../README.MD) · [Documentation index](README.md)

The lab is used as a closed-loop detection environment rather than a passive dashboard project.

```text
Generate known activity -> Observe network/endpoint telemetry -> Query in Elastic
-> Confirm detection -> Investigate/tune noise -> Repeat
```

## Detection Coverage

| Detection | Data Source | Elastic Logic | ATT&CK |
|---|---|---|---|
| Nmap ACK scan from the red-team segment | Suricata via Logstash | KQL rule against ECS-normalized Suricata alert indices | `T1590` Gather Victim Network Information (current exported mapping; review for internal discovery) |
| Internal TCP SYN scan / possible insider reconnaissance | Custom Suricata SID `9000001` via Logstash | Query rule matching the custom internal-scan signature | `T1046` Network Service Discovery |
| Linux SSH password guessing | Elastic Agent system/auth | EQL sequence: three failed password logins from same source/host within 60 seconds | `T1110.001` Password Guessing |
| Blocked WAN TCP SYN reconnaissance | OPNsense firewall logs | ES\|QL aggregation by source IP and distinct destination ports | `T1046` Network Service Discovery (behavioral mapping) |
| Internal TCP SYN port scan | OPNsense NetFlow | ES\|QL aggregation by source, destination and one-minute bucket | `T1046` Network Service Discovery (scheduled alert validated) |

## Nmap ACK-Scan Validation

Controlled Nmap activity from Kali validates the full network-detection path.

```text
Kali 192.168.70.10
    -> Nmap ACK scan
    -> Suricata ET SCAN NMAP -sA (1), SID 2000538
    -> Logstash ECS normalization
    -> suricata-alerts-ecs-*
    -> Elastic Security detection
```

A representative validation command is:

```bash
sudo nmap -sA -Pn 192.168.40.10
```

The Security rule is scoped to RFC1918 source and destination traffic:

```kql
suricata.eve.alert.signature : "ET SCAN NMAP -sA (1)" AND
source.ip : "192.168.0.0/16" AND
destination.ip : "192.168.0.0/16"
```

This became practical after `source.ip` and `destination.ip` were migrated to native ECS `ip` mappings in the dedicated `suricata-alerts-ecs-*` path.

![Nmap scan detected in Suricata data view](images/kibana/nmap-suricata-dataview.webp)

## Nmap False-Positive Tuning

The legacy `ET SCAN NMAP -sA (1)` signature generated a large number of events that were not actual internal ACK scans. Investigation showed many hits with:

- public HTTPS servers as the source,
- source port `443`,
- internal clients as destinations,
- high ephemeral destination ports.

That traffic pattern was consistent with **return HTTPS traffic being misclassified**, not an internal Nmap scan.

Rather than suppressing the signature entirely, the Elastic Security rule was narrowed to internal source and destination CIDR ranges. This preserves useful red-team scan coverage while preventing unrelated Internet return traffic from being promoted into Security alerts.

The tuning process is important because it demonstrates that a signature hit is treated as an investigation starting point, not automatically as a true positive.

## Internal Reconnaissance / Insider-Threat Detection

The lab also includes a custom Suricata rule for reconnaissance performed **from one `HOME_NET` system toward another `HOME_NET` system**. This closes the visibility gap left by signatures written only for `$EXTERNAL_NET -> $HOME_NET` traffic and models a compromised workstation or malicious internal user scanning laterally across trusted networks.

The active local rule is:

```text
alert tcp $HOME_NET any -> $HOME_NET any (msg:"HOMELAB Internal TCP SYN Scan - Possible Insider Recon"; flow:stateless; flags:S,CE; dsize:0; threshold:type both, track by_src, count 40, seconds 10; classtype:attempted-recon; sid:9000001; rev:10;)
```

The rule looks for concentrated zero-payload SYN probes from the same internal source and generates a Suricata alert after the configured threshold is reached. Elastic Security then promotes the custom signature into a detection using the stable Suricata SID:

```kql
suricata.eve.alert.signature_id : 9000001
```

A normal TCP SYN scan from an internal lab host can be used to validate the path:

```text
HOME_NET host
    -> TCP SYN scan
    -> custom Suricata SID 9000001
    -> suricata-alerts-ecs-*
    -> Elastic Security
    -> Internal TCP SYN Scan - Possible Insider Reconnaissance
```

The alert is treated as a **possible insider/compromised-host reconnaissance signal**, not proof of malicious intent. Legitimate administrative or vulnerability-scanning activity can resemble this behavior, so the threshold and source context are part of the tuning process.

## Linux SSH Password-Guessing Detection

Linux authentication logs are collected through Elastic Agent and evaluated by an Elastic Security EQL correlation rule.

Structured events include fields such as:

```text
event.action            = ssh_login
event.outcome           = failure
system.auth.ssh.method  = password
system.auth.ssh.event   = Failed
```

The rule detects three password-based SSH failures from the same source to the same host within 60 seconds:

```eql
sequence by source.ip, host.name with maxspan=60s
  [any where event.action == "ssh_login" and event.outcome == "failure" and system.auth.ssh.method == "password"]
  [any where event.action == "ssh_login" and event.outcome == "failure" and system.auth.ssh.method == "password"]
  [any where event.action == "ssh_login" and event.outcome == "failure" and system.auth.ssh.method == "password"]
```

The rule operates against `logs-system.auth-*` and is mapped to **Credential Access → T1110 → T1110.001 Password Guessing**.

## Internal TCP SYN Port Scan — NetFlow ES|QL

The newer internal rule uses flow telemetry directly instead of relying on a Suricata signature. It groups TCP flows by source address, destination address and fixed one-minute timestamp buckets, looking for at least ten distinct destination ports.

```esql
FROM opnsense-netflow-*
| WHERE network.transport == "tcp"
  AND (`netflow.tcp_flags` == 2 OR `netflow.tcp_flags` == 194)
  AND CIDR_MATCH(source.ip, "192.168.0.0/16")
  AND CIDR_MATCH(destination.ip, "192.168.0.0/16")
| STATS
    unique_ports = COUNT_DISTINCT(destination.port),
    flow_records = COUNT(*),
    total_packets = SUM(network.packets)
  BY source.ip, destination.ip,
     time_window = BUCKET(@timestamp, 1 minute)
| WHERE unique_ports >= 10
| SORT unique_ports DESC
| LIMIT 100
```

The filter accepts TCP flag values 2 (SYN) or 194 (SYN with ECE and CWR), and limits both addresses to the lab's 192.168.0.0/16 range. Output includes distinct destination-port count, flow-record count and summed packet count. The rule is enabled in the December 2026 export, and its scheduled alert and aggregate output are verified in the samples below.

The older Suricata high-rate SYN signature is complementary, not equivalent: it counts SYN activity per source over a short interval, whereas this rule counts distinct destination ports per source/destination pair in fixed one-minute buckets. Scans crossing a bucket boundary, spreading across targets, or using other TCP flag combinations can be missed; authorized inventory or vulnerability scans can produce legitimate matches. NetFlow exporter visibility and timing also affect coverage.

See [Network Flow Monitoring](netflow.md) for the underlying pipeline.

## Blocked WAN Reconnaissance — ES|QL

A separate firewall-based detection was developed to identify inbound blocked TCP SYN probes from one source across multiple destination ports. This covers WAN attempts even when the firewall prevents them from reaching an endpoint.

```esql
FROM firewall-logs-*
| WHERE proto == "tcp"
  AND direction == "in"
  AND interface == "igb0"
  AND action == "block"
  AND fw_tcp_flags == "S"
| STATS attempts = COUNT(*),
        unique_ports = COUNT_DISTINCT(fw_dst_port)
  BY src_ip
| RENAME src_ip AS `source.ip`
| WHERE unique_ports >= 10
| SORT unique_ports DESC
| LIMIT 100
```

The interface identifier is specific to this lab. The threshold is based on distinct destination ports rather than simply total attempts, which helps distinguish multi-port reconnaissance from repeated connection attempts to a single service. The aggregation evaluates the rule's configured search window; the exported rule searches the preceding six minutes on a five-minute schedule. It groups by source address across that full window, without the internal rule's per-destination or one-minute grouping. The WAN interface and block action scope the result; there is no separate public-source CIDR exclusion.

On December 2, 2026, an authorized scan from a cellular-connected device against the lab's own public address generated the expected Security alert. The source address was initially missing from the alert display. Renaming the grouped `src_ip` field to `source.ip` corrected the alert context, and the source IP subsequently populated.

A threshold match is a reconnaissance signal, not proof of compromise. The firewall action indicates that these logged probes were blocked. Legitimate monitoring or scanning services can also generate this pattern, and the threshold and time window require continued tuning.

See [WAN SSH Exposure Case Study](wan-ssh-exposure.md) for the earlier exposure finding and [Network Flow Monitoring](netflow.md) for complementary flow visibility.

## Published rule artifacts and scheduling

The [sanitized NDJSON export](../configs/sanitized/elastic-custom-detections.ndjson) contains only the two custom ES|QL rules. Existing Suricata and SSH rules remain documented above, and the vendor-provided Elastic Defend rule is not republished.

| Setting | Internal NetFlow scan | External WAN scan |
|---|---|---|
| Execution interval | 5 minutes | 5 minutes |
| Search window | 6 minutes | 6 minutes |
| Additional lookback | 1 minute | 1 minute |
| Aggregation | Source + destination + fixed 1-minute bucket | Source across search window |
| Distinct port threshold | 10 | 10 |
| Severity / risk score | Medium / 47 | Medium / 47 |
| Result limit / maximum signals | 100 / 100 | 100 / 100 |
| ATT&CK mapping | T1046 | T1046 |

The additional lookback helps cover ingestion or scheduling delays but overlapping windows can lead to repeated aggregate matches; duplicate-alert behavior should be tested. Neither rule has exported actions or exception lists configured. The artifact retains rule identifiers, queries and settings, but removes instance-specific saved-object IDs, user/timestamp metadata, the Kibana URL and the original six-rule export summary. It is a curated reference export; re-import has not been tested.

## Scheduled Alert Validation — December 2, 2026

The following selected fields are from actual Elastic Security alert documents, not synthetic example output.

| Observed field | Internal NetFlow alert | External WAN alert |
|---|---|---|
| Alert timestamp (UTC) | 05:53:44.051 | 22:00:03.651 |
| Source | `192.168.70.10` (Kali validation host) | Public address (redacted) |
| Destination | `192.168.40.10` (ELK host) | Not grouped |
| Time bucket (UTC) | 05:50:00 | Not grouped |
| Distinct destination ports reported | 100 | 10 |
| Flow records | 191 | N/A |
| Summed packet count | 191 | N/A |
| Blocked firewall event count | N/A | 10 |
| Severity / risk score | Medium / 47 | Medium / 47 |
| Execution type | Scheduled | Scheduled |

- [Internal NetFlow alert sample](../configs/sanitized/internal-syn-scan-alert.json)
- [External WAN alert sample](../configs/sanitized/external-syn-scan-alert.json)

The internal result is consistent with reconnaissance from the dedicated validation segment toward the security-services host. The external result met the ten-port threshold and preserved the source context after the earlier field rename. The external sample is not independently attributed to the earlier cellular test or to a malicious actor. The counts are aggregate outputs; they do not imply successful connections or compromise. ES|QL distinct counts may be approximate.

The samples preserve selected original alert fields, including scheduled execution timestamps, aggregate values, configured rule identifiers and ATT&CK mappings. The external public address is replaced with RFC 5737 documentation address `192.0.2.10`. Redundant search-response metadata, alert instance identifiers, internal URLs, user metadata and repeated query definitions are omitted. The two examples establish successful alert generation, not comprehensive detection accuracy.

### Alert evidence in Elastic Security

![Internal NetFlow SYN scan alert showing destination and 191 flow records](images/elastic-Detection-Rules-And-Alerts/Internal-SYN-ScanAlert.png)

*Internal scheduled ES|QL alert with source and destination context, 191 flow records and medium severity.*

![External WAN SYN scan alert showing ten blocked attempts](images/elastic-Detection-Rules-And-Alerts/External-SynScanAlert.png)

*External scheduled ES|QL alert with ten blocked attempts and medium severity. The public source address is redacted in both displayed reason fields. The linked JSON samples above contain the remaining aggregate fields.*

## Elastic Security Rule Validation

The December 2026 rule overview shows six installed and enabled rules (five custom and one Elastic-provided), each reporting a successful last execution at the time of capture. This verifies observed rule execution health, not comprehensive detection coverage. The two new ES|QL rules complement the existing Suricata, Linux SSH and Elastic Defend detections.

![Current Elastic Security detection rules](images/elastic-Detection-Rules-And-Alerts/Rules%20Screenshot.png)

*Six enabled rules with successful last responses, including the new external firewall and internal NetFlow scan rules.*

The rules are exercised with controlled lab activity and only considered complete after the source telemetry, query logic, and resulting Security alert are confirmed end-to-end.

## Detection Data Engineering

The Suricata detection path uses a dedicated ECS template rather than relying on historical dynamic mappings. Core fields include:

```text
@timestamp        -> date
source.ip         -> ip
destination.ip    -> ip
source.port       -> long
destination.port  -> long
event.kind        -> keyword
event.category    -> keyword
event.type        -> keyword
```

This separates current detection data from older indices with incompatible mappings and allows native CIDR logic in Security rules.

Configuration references:

- [Sanitized Logstash pipeline](../configs/sanitized/logstash-opnsense.conf)
- [Suricata ECS template](../configs/sanitized/suricata-alerts-ecs-template.json)
- [Custom Suricata local rules](../configs/sanitized/suricata-local.rules)

## Validation Philosophy

A detection is not considered complete simply because a rule exists. The preferred workflow is:

1. Define the behavior to detect.
2. Generate known activity in the isolated lab.
3. Verify the source telemetry arrived.
4. Confirm fields/mappings support the intended query.
5. Trigger the Security rule.
6. Inspect false positives and traffic context.
7. Tune scope without destroying useful coverage.
8. Re-run the validation.

This creates evidence that the control works from **activity generation through alerting**, rather than presenting only a configured rule or dashboard screenshot.
