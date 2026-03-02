
# Authentication – Fully Augmented Documentation

This documentation is derived directly from:

- authentication.md   
- views.py :contentReference[oaicite:1]{index=1}  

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

Used in most endpoints.

### How It Works

The client must send:

Authorization: Basic base64(username:password)

Example header:

Authorization: Basic YWxpY2U6cGFzc3dvcmQ=

Used for:

- Authors listing
- Entries by FQID
- Following endpoints
- Inbox endpoint
- Most protected operations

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

These use:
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

If authentication is missing → 401 Unauthorized.

---

# Identity Enforcement

Authentication alone is NOT sufficient.

Many endpoints also enforce identity ownership:

Example rule:
author.user == request.user

This means:

Even if authenticated, you cannot:
- Edit another author’s profile
- Delete another author’s entry
- View another author’s private following list
- View another author's follow requests

If identity does not match → 403 Forbidden.

---

# Authentication vs Authorization

| Scenario | Result |
|------------|----------|
| No credentials provided | 401 Unauthorized |
| Valid credentials but wrong user | 403 Forbidden |
| Resource does not exist | 404 Not Found |

---

# When to Use Basic Authentication

Use Basic Authentication when:

- Accessing API programmatically.
- Performing automated tests.
- Simulating federated node behavior.
- Posting to inbox endpoint.

---

# When to Use Session Authentication

Use Session Authentication when:

- Interacting via browser.
- Using Django login system.
- Building web frontend tied to Django sessions.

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
- Credentials sent in every request.
- No expiration built-in.

Session Authentication:

- Uses Django session cookies.
- CSRF protection applies in browser context.

---

# Example Requests

## Authenticated Request (Basic)

GET /api/authors/?page=1&size=5

Headers:

Authorization: Basic YWxpY2U6cGFzc3dvcmQ=

---

## Unauthorized Request

GET /api/authors/?page=1&size=5

Response:

401 Unauthorized

---

## Forbidden Request

Authenticated as Alice  
Trying to update Bob’s profile:

PUT /api/authors/{bob_serial}/

Response:

403 Forbidden

---

# Summary

Authentication in this API:

- Uses Basic and Session authentication.
- Enforces identity-based ownership.
- Differentiates 401 vs 403 correctly.
- Applies permission classes at view level.
- Does not support modern token systems.
- Is simple but secure if deployed properly (HTTPS required).

This documentation fully covers:

- When authentication is required
- How to authenticate
- Why identity checks exist
- How 401 vs 403 are used
- What is not implemented
- Security implications
- Implementation behavior

All strictly aligned with the codebase.
