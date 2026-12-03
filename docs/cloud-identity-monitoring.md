# Cloud Identity Monitoring — Microsoft Entra ID

[← Back to main README](../README.MD) · [Documentation index](README.md)

A Python-based identity monitor extends the lab beyond on-premises Active Directory into a Microsoft Entra ID test tenant. The project exercises application authentication, Microsoft Graph, directory-state comparison, and identity change monitoring.

## Architecture

```text
Python monitor on Ubuntu LXC (security-services VLAN)
    -> MSAL client-credentials authentication
    -> Microsoft Graph API
    -> directory user snapshots
    -> compare previous and current state
    -> report new accounts and account disablement
```

The monitor uses an Entra application registration and application permissions. It obtains an access token through MSAL without requiring an interactive user sign-in.

## Implemented behavior

- Retrieve directory user information from Microsoft Graph.
- Compare directory snapshots to identify newly created user accounts and transitions to a disabled state.
- Report identified changes for review.

This is state-change monitoring, not a complete audit-log or sign-in monitoring solution. A detected change does not independently establish who performed it, whether it was authorized, or whether it was malicious.

## Troubleshooting and validation

Initial Graph requests returned HTTP 403. Application permissions and administrator consent were corrected, after which directory retrieval worked. Controlled creation and disablement of a test account validated the change-detection behavior.

The workflow demonstrates the distinction between authenticating an application and authorizing it to read a protected resource: a successfully issued token alone does not guarantee Graph access.

## Security considerations and next steps

Application secrets, access tokens, tenant identifiers, and real directory-user information are excluded from the public repository. Application permissions should be reviewed against least-privilege requirements.

Future work includes publishing a sanitized copy of the actual script, structured event output, SIEM integration, and additional identity-related detections. These are planned extensions, not claims of completed integration.
