# Infrastructure, Proxmox & Switching

[← Back to main README](../README.MD) · [Documentation index](README.md)

This page documents the physical and virtualization layer underneath the security architecture. The project intentionally keeps the root README focused on security outcomes while preserving the infrastructure context here.

## Physical Path

```text
ISP / ONT
    |
    v
Bare-metal OPNsense firewall
    |
    | 802.1Q trunk
    v
Cisco Catalyst 3560CX
    |
    +--> physical access ports
    +--> Proxmox trunk links
    |
    +--> pve1
    +--> pve2
```

OPNsense provides routed VLAN gateways and firewall enforcement. The Cisco switch provides physical Layer 2 segmentation and trunk/access-port assignments. Proxmox VLAN-aware bridges carry tagged VM networks without moving Layer 3 policy enforcement away from OPNsense.

## Infrastructure Systems

| System | Role | Management Address | Current Lab Role |
|---|---|---|---|
| OPNsense | Bare-metal firewall/router | `192.168.99.1` management | Routing, firewall policy, Suricata, DHCP relay, Filebeat |
| Cisco 3560CX | Managed switch | `192.168.99.3` | 802.1Q trunks and access VLANs |
| pve1 | Proxmox VE hypervisor | `192.168.99.2` | Hosts Kali and OpenVAS workloads |
| pve2 | Proxmox VE hypervisor | `192.168.99.50` | Hosts ELK, Vault, DC01, and ZMH-WS1 workloads |

## pve2 Hardware

pve2 was upgraded in August 2026 to increase VM capacity while keeping the existing single-socket platform and Proxmox installation intact.

| Component | Current Configuration |
|---|---|
| Motherboard | SHANGZHAOYUAN X99 B9, Intel C612 / LGA2011-3 |
| CPU | Intel Xeon E5-2699 v4, 22 cores / 44 threads, 2.20 GHz base, up to 3.60 GHz turbo |
| Memory | 64 GB DDR4 ECC RDIMM |
| Add-in network | Intel 82576 dual-port Gigabit Ethernet PCIe adapter |
| Onboard network | Realtek RTL8111/8168/8211/8411 Gigabit Ethernet |
| Virtualization | Intel VT-x exposed to Proxmox/KVM |

The additional CPU and memory capacity provides more headroom for ELK indexing, Windows domain workloads, vulnerability scanning, and future VMs without requiring aggressive vCPU overcommitment. The dual-port Intel NIC also provides additional physical interfaces for future management, trunking, or dedicated network paths.

## Proxmox Cluster

The environment runs across two Proxmox nodes. VLAN-aware Linux bridges carry tagged VM interfaces while VLAN 99 remains dedicated to infrastructure management.

![Proxmox cluster](images/proxmox/cluster-gui.webp)

The separation between VM VLANs and the management plane means a workload does not need to share the same trust zone as the hypervisor interface hosting it.

## VM Placement

Current workload placement distributes the lab across both nodes:

```text
pve1
  |-- Kali          VLAN 70
  `-- OpenVAS       VLAN 40

pve2
  |-- ELK           VLAN 40
  |-- Vault         VLAN 40
  |-- ZMH-WS1       VLAN 50
  `-- DC01          VLAN 60
```

This layout also makes service dependencies visible during maintenance or recovery: the ELK/PKI/identity stack spans separate logical security zones even when several workloads reside on the same physical node.

## Cisco 3560CX

The Cisco switch provides the physical VLAN trunks and access-port assignments between OPNsense, the Proxmox hosts, and endpoint networks.

![Cisco VLAN brief](images/cisco/vlan-brief.webp)

![Cisco trunk interfaces](images/cisco/trunk-interfaces.webp)

The switch remains Layer 2 for the segmented lab networks, allowing OPNsense to remain the central Layer 3 policy-enforcement point.

## Management Plane

VLAN 99 is reserved for infrastructure administration. Proxmox, switch, and OPNsense management interfaces are separated from user, server, security-service, and red-team workloads.

The management ruleset follows the same least-privilege model as the rest of the lab. Unexpected egress is logged, which has already exposed application behavior that would have been easy to miss on a permissive management network.

See [Firewall Policy & Segmentation](firewall-and-segmentation.md) for the VLAN 99 rule rationale.

## Backups & Recovery

The Proxmox environment uses scheduled VM backups so service recovery does not depend entirely on reconstructing every guest from memory.

A real storage failure on pve2 provided an unplanned recovery exercise. Rebuilding the node required more than restoring virtual disks: services such as Vault and Elastic depended on certificate trust, enrollment state, and inter-service relationships that also had to be validated after recovery.

The recovery process reinforced several infrastructure lessons:

- VM backups are necessary but do not capture every operational dependency by themselves.
- PKI and service trust relationships need documentation and validation after restore/rebuild events.
- Centralized monitoring should be checked after infrastructure recovery so a restored service is not assumed healthy simply because it boots.
- Separating management, workload, and security networks makes post-recovery connectivity tests more deliberate.

## Infrastructure Documentation Roadmap

As physical hardware changes, this page can be expanded with stable information such as:

- storage pools and backup destinations,
- UPS/power design,
- physical rack/cabling layout,
- final interface assignments for the added Intel NIC.

Those details will be added as they become stable parts of the long-term build.

## November 2026 Management Access Review

A dedicated non-root administrative account with sudo access was created on the second Proxmox node, and administrative access tests succeeded. SSH configuration was reviewed as part of moving away from direct root access. Disabling root SSH and password authentication is a separate hardening step; completion is not asserted here without final effective-configuration and access-test evidence.

The two-node cluster reported quorum with both nodes participating during the review. The management plane remains isolated from ordinary workloads. OPNsense administration was also moved toward a named administrative account, with sudo access corrected for SSH administration and root GUI access disabled.
