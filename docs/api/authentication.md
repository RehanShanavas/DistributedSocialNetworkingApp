
# Authentication – Fully Augmented Documentation

This documentation is derived directly from:

- authentication.md
- views.py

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
- Inbox endpoint
- FQID image endpoint
- Endpoints that also allow session-based browser authentication

---

## 2. Session Authentication

Used when:

- User is logged in via Django session.
- Browser-based interaction is expected.

Typically used alongside BasicAuthentication in endpoints that allow either method.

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
- Inbox endpoint
- FQID-based protected retrieval endpoints

If authentication is missing → 401 Unauthorized or 403 depending on framework behavior and endpoint configuration.

---

# Basic vs Session Support

Important distinction:

- Some endpoints support **BasicAuthentication only**.
- Many endpoints support **BasicAuthentication and SessionAuthentication together**.

Examples of Basic-only endpoints include:
- `GET /api/authors/`
- `GET /api/entries/{fqid}/image`
- `POST /api/authors/{author_serial}/inbox`

Examples of endpoints supporting both Basic and Session authentication include:
- `GET/PUT /api/authors/{author_serial}/`
- `GET /api/authors/{serial}/following`
- `GET /api/authors/{serial}/follow_requests`
- `GET/PUT/DELETE /api/authors/{author_serial}/entries/{entry_serial}`
- `GET/POST /api/authors/{author_serial}/entries/`

---

# Identity Enforcement

Authentication alone is NOT sufficient.

Many endpoints also enforce identity ownership.

Example rule:
author.user == request.user

This means:

Even if authenticated, you cannot:
- Edit another author’s profile
- Delete another author’s entry
- View another author’s private following list
- View another author’s follow requests
- Create entries for another author

If identity does not match → 403 Forbidden.

---

# Authentication vs Authorization

| Scenario | Result |
|------------|----------|
| No credentials provided | 401 Unauthorized or 403 depending on endpoint behavior |
| Valid credentials but wrong user | 403 Forbidden |
| Resource does not exist | 404 Not Found |

---

# When to Use Basic Authentication

Use Basic Authentication when:

- Accessing the API programmatically.
- Performing automated tests.
- Simulating federated node behavior.
- Posting to the inbox endpoint.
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
3. Compatible with federated testing.
4. Allows easy curl testing.
5. Clear separation between authentication and identity ownership.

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

Trying to update Bob’s profile:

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

# Summary

Authentication in this API:

- Uses Basic and Session authentication depending on the endpoint.
- Enforces identity-based ownership.
- Differentiates authentication failure from authorization failure.
- Applies permission classes at the view level.
- Does not support modern token systems.
- Is simple but secure if deployed properly (HTTPS required).

This documentation fully covers:

- When authentication is required
- How to authenticate
- Which endpoints support which auth styles
- How ownership checks are enforced
