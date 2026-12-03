# Case Study — Unexpected WAN SSH Exposure

[← Back to main README](../README.MD) · [Documentation index](README.md)

**Classification:** confirmed external service exposure; no confirmed compromise.

**Date:** November 18, 2026.

## Finding and validation

An external scan from a mobile device outside the lab network identified TCP/22 as open on the lab's Internet-facing address. This was inconsistent with the intended management-access boundary: SSH is needed for administration and troubleshooting but should not be reachable from the public Internet.

## Containment and verification

An explicit WAN rule was added to block inbound SSH. An external retest changed the observed TCP/22 state from open to filtered. The management objective was to retain SSH access through trusted internal or VPN paths while preventing direct public access.

| Check | Before | After |
|---|---|---|
| External TCP/22 scan | Open | Filtered |

The original reason the port was exposed was not conclusively established. A filtered scan result indicates the external probe did not establish the previously observed reachability; it does not prove that the service is inaccessible from every possible network path or that no prior access occurred.

## Detection and investigation follow-up

Existing Linux SSH authentication detections were reviewed in light of the finding. A blocked WAN connection is not necessarily delivered to an SSH daemon, so firewall telemetry is needed to distinguish connection attempts from actual authentication failures. The later WAN reconnaissance detection provides complementary visibility into blocked inbound SYN probes across multiple destination ports.

No successful unauthorized login, attacker identity, or host compromise was established. The case is therefore documented as exposure remediation rather than a confirmed intrusion.

See [Firewall Policy & Segmentation](firewall-and-segmentation.md) and [Detection Engineering](detection-engineering.md).
