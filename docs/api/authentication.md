
# Authentication – Fully Augmented Documentation

This documentation is derived directly from:

- authentication.md
- views.py
- services.py

All authentication mechanisms, permission classes, and enforcement rules strictly reflect the Django REST implementation.

---

# Overview

This API uses Django REST Framework authentication mechanisms.

Authentication is enforced differently depending on the endpoint.

The system supports:

- HTTP Basic Authentication
- Session Authentication (where configured)

There is NO token-based authentication.
There is NO JWT.
There is NO OAuth implementation.

---

# Authentication Methods

## 1. HTTP Basic Authentication

Supported by most protected endpoints.

### How It Works

The client must send:

Authorization: Basic base64(username:password)

Example header:

Authorization: Basic YWxpY2U6cGFzc3dvcmQ=

Used by:

- Authors listing
- Most owner-protected endpoints
- Inbox endpoint (for remote nodes)
- FQID image endpoint
- Endpoints that also allow session-based browser authentication
- Node-to-node outgoing requests

---

## 2. Session Authentication

Used when:

- User is logged in via Django session.
- Browser-based interaction is expected.

Typically used alongside BasicAuthentication in endpoints that allow either method.

---

## 3. Node-to-Node Authentication

Federation between nodes uses two separate credential stores:

### Outgoing Authentication (RemoteNode)

When your node sends requests to a remote node:

- A `RemoteNode` record stores the target node's URL, username, and password.
- The service layer calls `get_auth_for_url(url)` to look up the matching node by URL prefix.
- The matching credentials are attached as HTTP Basic Auth on outgoing `POST` and `GET` requests.
- If no matching node is found, the request is sent without credentials.
- Disabled nodes (`is_enabled=False`) are ignored during lookup.

### Incoming Authentication (InboxCredential)

When a remote node sends requests to your inbox:

- A `InboxCredential` record stores the username and password that the remote node must present.
- The `authenticate_remote_node(request)` function parses the incoming `Authorization` header.
- It validates the credentials against all enabled `InboxCredential` records.
- Returns `True` if a valid enabled credential is found; `False` otherwise.
- Invalid or disabled credentials result in a `401 Unauthorized` response.

This two-credential design allows different trust relationships per direction:
- What credentials you send to Team Orange's node (RemoteNode)
- What credentials Team Orange must send to reach your inbox (InboxCredential)

---

# Permission Classes Used

The API uses the following permission classes:

| Permission | Meaning |
|------------|----------|
| AllowAny | Public access |
| IsAuthenticated | Must be logged in |
| IsAuthenticatedOrReadOnly | Read allowed publicly, write requires authentication |

Permissions are applied at the view level.

---

# Endpoint-Level Authentication Rules

## Public Read Endpoints

These allow unauthenticated GET requests:

- GET single author
- GET single entry (local)
- GET author entries (visibility filtered)
- GET entry image (local)

These typically use:
IsAuthenticatedOrReadOnly

Meaning:
- GET allowed without authentication.
- PUT/POST/DELETE require authentication.

---

## Strictly Authenticated Endpoints

These require authentication:

- GET all authors (Basic required)
- Following list
- Follow requests
- PUT author
- PUT entry
- DELETE entry
- POST create entry
- Inbox endpoint (Basic or session)
- FQID-based protected retrieval endpoints
- FollowingRemoteAPI (PUT, DELETE)
- FollowersAPI (PUT, DELETE)

If authentication is missing → 401 Unauthorized or 403 depending on framework behavior and endpoint configuration.

---

# Basic vs Session Support

Important distinction:

- Some endpoints support **BasicAuthentication only**.
- Many endpoints support **BasicAuthentication and SessionAuthentication together**.

Examples of Basic-only endpoints include:
- `GET /api/authors/`
- `GET /api/entries/{fqid}/image`

Examples of endpoints supporting both Basic and Session authentication include:
- `GET/PUT /api/authors/{author_serial}/`
- `GET /api/authors/{serial}/following`
- `GET /api/authors/{serial}/follow_requests`
- `GET/PUT/DELETE /api/authors/{author_serial}/entries/{entry_serial}`
- `GET/POST /api/authors/{author_serial}/entries/`
- `POST /api/authors/{author_serial}/inbox/`

---

# Inbox-Specific Authentication

The Inbox endpoint (`POST /api/authors/{author_serial}/inbox/`) accepts:

- A logged-in session user, OR
- A valid `InboxCredential` presented via HTTP Basic Auth

This dual check is performed by the `get_auth(request)` helper:

```python
def get_auth(request) -> bool:
    return request.user.is_authenticated or authenticate_remote_node(request)
```

If neither is true, the endpoint returns `401 Unauthorized`.

---

# Identity Enforcement

Authentication alone is NOT sufficient.

Many endpoints also enforce identity ownership.

Example rule:
author.user == request.user

This means:

Even if authenticated, you cannot:
- Edit another author's profile
- Delete another author's entry
- View another author's private following list
- View another author's follow requests
- Create entries for another author
- Accept follow requests for another author

If identity does not match → 403 Forbidden.

---

# Authentication vs Authorization

| Scenario | Result |
|------------|----------|
| No credentials provided | 401 Unauthorized or 403 depending on endpoint behavior |
| Valid credentials but wrong user | 403 Forbidden |
| Resource does not exist | 404 Not Found |
| Valid InboxCredential (remote node) | 200/201 for inbox delivery |

---

# When to Use Basic Authentication

Use Basic Authentication when:

- Accessing the API programmatically.
- Performing automated tests.
- Simulating federated node behavior.
- Posting to the inbox endpoint as a remote node.
- Accessing endpoints that do not support session auth.

---

# When to Use Session Authentication

Use Session Authentication when:

- Interacting via browser.
- Using Django login system.
- Building a web frontend tied to Django sessions.

---

# Why Authentication Is Designed This Way

1. Simple to implement.
2. Suitable for academic or controlled deployments.
3. Compatible with federated node testing.
4. Allows easy curl testing.
5. Clear separation between authentication and identity ownership.
6. Two-credential federation model keeps incoming and outgoing trust independent.

---

# What Is NOT Implemented

The following are NOT supported:

- JWT authentication
- OAuth2
- API keys
- Refresh tokens
- Role-based access control
- Admin override privileges
- Rate limiting
- Account lockout
- Multi-factor authentication

---

# Security Considerations

Basic Authentication:

- Must be used over HTTPS in production.
- Credentials are sent in every request.
- No expiration is built in.

Session Authentication:

- Uses Django session cookies.
- Best suited for browser workflows.

Node Credentials:

- Remote node passwords are stored in the database.
- InboxCredentials should use strong, unique passwords per team.
- Disabled credentials immediately revoke access without deletion.

---

# Example Cases

## Case 1: Public read

Reading a public author profile:

GET /api/authors/{author_serial}/

Response:

200 OK

No authentication required.

---

## Case 2: Owner-only protected action

Trying to update Bob's profile:

PUT /api/authors/{bob_serial}/

Response:

403 Forbidden

if authenticated as someone else.

---

## Case 3: Missing credentials on a protected endpoint

Requesting follow requests without authentication:

GET /api/authors/{serial}/follow_requests

Response:

401 Unauthorized or 403 depending on framework/authentication flow.

---

## Case 4: Remote node delivering to inbox

Remote node sends entries to your inbox:

POST /api/authors/{author_serial}/inbox/

Request header:

Authorization: Basic base64(remote_username:remote_password)

Response:

200 OK (if InboxCredential matches and is enabled)
401 Unauthorized (if credentials are missing or invalid)

---

# Summary

Authentication in this API:

- Uses Basic and Session authentication depending on the endpoint.
- Enforces identity-based ownership.
- Differentiates authentication failure from authorization failure.
- Applies permission classes at the view level.
- Does not support modern token systems.
- Is simple but secure if deployed properly (HTTPS required).
- Supports two-way node trust via RemoteNode (outgoing) and InboxCredential (incoming).

This documentation fully covers:

- When authentication is required
- How to authenticate
- Which endpoints support which auth styles
- How ownership checks are enforced
- How node-to-node federation authentication works
