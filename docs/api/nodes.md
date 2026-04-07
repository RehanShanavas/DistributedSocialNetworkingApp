# Node Management – Fully Augmented Documentation

# Overview

Node management provides the administration interface for controlling federation trust relationships between nodes.

There are two separate credential models:

| Model | Purpose |
|-------|---------|
| **RemoteNode** | Stores credentials used when your node sends outgoing requests to another node |
| **InboxCredential** | Stores credentials that incoming remote nodes must present to reach your inbox |

All node management pages are restricted to **Django staff members** (`@staff_member_required`).

---

# RemoteNode

## Purpose

A `RemoteNode` record represents a trusted external node that your node connects to.

When your node sends a follow request, entry push, or notification to a remote node, it uses the corresponding `RemoteNode` record to attach HTTP Basic Auth credentials.

## Fields

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| id | UUID | 550e... | Internal primary key |
| url | URL (unique) | "https://other-node.example.com/" | Base URL of the remote node. Must end with `/`. Used as a prefix to match outgoing requests. |
| username | string | "team-blue" | Username sent in outgoing HTTP Basic Auth headers |
| password | string | "securepassword" | Password sent in outgoing HTTP Basic Auth headers |
| is_enabled | boolean | true | If false, credentials are ignored for outgoing requests |
| created | datetime | "2025-04-01T10:00:00Z" | Timestamp when the record was created |

## How It Works

When any outgoing HTTP request is made (e.g., delivering an entry to a remote inbox or sending a follow request), the service layer:

1. Calls `get_auth_for_url(url)`.
2. Searches for a `RemoteNode` whose `url` is a prefix of the target URL and whose `is_enabled` is `True`.
3. Returns `HTTPBasicAuth(username, password)` if a match is found.
4. Returns `None` if no match is found (request is sent without credentials).

---

## Web UI Endpoints

All endpoints require staff login.

### List All Nodes and Credentials

GET /nodes/

Displays all `RemoteNode` records and all `InboxCredential` records in a single admin dashboard.

---

### Add Remote Node

GET /nodes/add/
POST /nodes/add/

Form fields:

| Field | Type | Required | Notes |
|--------|--------|----------|-------|
| url | URL | Yes | Base URL of the remote node. Must end with `/`. |
| username | string | Yes | Username for outgoing Basic Auth |
| password | string | Yes | Password for outgoing Basic Auth |
| is_enabled | boolean | No | Defaults to True |

On success: redirects to node list.

---

### Edit Remote Node

GET /nodes/{id}/edit/
POST /nodes/{id}/edit/

Same fields as Add.

On success: redirects to node list.

---

### Delete Remote Node

POST /nodes/{id}/delete/

Permanently removes the `RemoteNode` record.

On success: redirects to node list.

---

### Toggle Remote Node (Enable/Disable)

POST /nodes/{id}/toggle/

Flips the `is_enabled` boolean without deleting the record.

Used to quickly disable outgoing connections to a node without losing the configuration.

On success: redirects to node list.

---

# InboxCredential

## Purpose

An `InboxCredential` record stores credentials that a specific remote node must present when delivering objects to your inbox.

When a remote node POSTs to `/api/authors/{serial}/inbox/`, your node validates the incoming `Authorization` header against all enabled `InboxCredential` records.

## Fields

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| id | UUID | 550e... | Internal primary key |
| label | string | "Team Orange" | Friendly name to identify which team this credential belongs to |
| username | string (unique) | "team-orange" | Username the remote node must send in their Basic Auth header |
| password | string | "theirpassword" | Password the remote node must send |
| is_enabled | boolean | true | If false, this credential is rejected even if username/password match |
| created | datetime | "2025-04-01T10:00:00Z" | Timestamp when the record was created |

## How It Works

When an incoming request hits `/api/authors/{serial}/inbox/`:

1. The `authenticate_remote_node(request)` function is called.
2. It decodes the `Authorization: Basic ...` header from the request.
3. It searches for an `InboxCredential` where:
   - `username` matches
   - `password` matches
   - `is_enabled` is `True`
4. Returns `True` if a match is found.
5. Returns `False` if no match (request is rejected with `401 Unauthorized`).

---

## Web UI Endpoints

All endpoints require staff login.

### Add Inbox Credential

GET /nodes/credentials/add/
POST /nodes/credentials/add/

Form fields:

| Field | Type | Required | Notes |
|--------|--------|----------|-------|
| label | string | Yes | Friendly label for the credential (e.g., team name) |
| username | string | Yes | Must be unique across all InboxCredentials |
| password | string | Yes | Password the remote node must send |
| is_enabled | boolean | No | Defaults to True |

On success: redirects to node list.

---

### Edit Inbox Credential

GET /nodes/credentials/{id}/edit/
POST /nodes/credentials/{id}/edit/

Same fields as Add.

On success: redirects to node list.

---

### Delete Inbox Credential

POST /nodes/credentials/{id}/delete/

Permanently removes the `InboxCredential` record.

On success: redirects to node list.

---

### Toggle Inbox Credential (Enable/Disable)

POST /nodes/credentials/{id}/toggle/

Flips the `is_enabled` boolean without deleting the record.

Used to quickly revoke a remote node's access to your inbox without losing the credential record.

On success: redirects to node list.

---

# Route Summary

| URL Pattern | Handler | Purpose |
|------------|---------|---------|
| `/nodes/` | node_list | Dashboard: all RemoteNodes and InboxCredentials |
| `/nodes/add/` | node_add | Add a new RemoteNode |
| `/nodes/{id}/edit/` | node_edit | Edit an existing RemoteNode |
| `/nodes/{id}/delete/` | node_delete | Delete a RemoteNode |
| `/nodes/{id}/toggle/` | node_toggle | Enable or disable a RemoteNode |
| `/nodes/credentials/add/` | credential_add | Add a new InboxCredential |
| `/nodes/credentials/{id}/edit/` | credential_edit | Edit an existing InboxCredential |
| `/nodes/credentials/{id}/delete/` | credential_delete | Delete an InboxCredential |
| `/nodes/credentials/{id}/toggle/` | credential_toggle | Enable or disable an InboxCredential |

---

# Federation Trust Model

```
Your Node                        Remote Node
---------                        -----------
RemoteNode record        -->     You send requests WITH credentials
InboxCredential record   <--     They send requests WITH credentials
```

Each direction of trust is independently configured:

- You decide what credentials to send out (RemoteNode).
- You decide what credentials are required to reach your inbox (InboxCredential).

This means:
- A remote node can deliver to your inbox even if you are not connected back to them.
- You can connect to a remote node without them needing to send you anything.
- Disabling a RemoteNode stops outgoing requests but does not affect their ability to reach your inbox.
- Disabling an InboxCredential immediately blocks their incoming deliveries.

---

# Security Considerations

- All node management pages require Django staff status.
- Passwords are stored in plaintext in the database — ensure the database is secured and HTTPS is used in production.
- Disabling (`is_enabled=False`) a node or credential is safer than deleting: it preserves configuration for re-enabling later.
- InboxCredentials should use strong, unique passwords per remote team.
- RemoteNode URLs should be precise base URLs to avoid unintended credential matching.

---

# Why This Design

1. Explicit trust per node — no global shared secret.
2. Separate models for outgoing and incoming trust — minimal coupling.
3. Enable/disable without deletion — reversible access control.
4. Staff-only UI — node trust decisions are administrative, not end-user actions.
5. Consistent with HTTP Basic Auth used across the federation API.

---

# Summary

The Node Management system:

- Provides two separate credential models (RemoteNode and InboxCredential).
- Allows staff admins to add, edit, enable/disable, and delete both types.
- Controls all node-to-node trust via the Django admin UI.
- Requires no code changes to connect to a new remote node.
- Enables immediate revocation via the toggle feature.

This documentation fully covers:

- What each model stores and why
- How credentials are looked up for outgoing and incoming requests
- All web UI endpoints and their form fields
- The trust model and its directional independence
- Security considerations
