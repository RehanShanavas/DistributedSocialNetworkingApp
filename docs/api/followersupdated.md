
# Followers & Following API – Fully Augmented Documentation

This documentation is derived directly from:

- followers.md :contentReference[oaicite:0]{index=0}  
- serializers.py :contentReference[oaicite:1]{index=1}  
- urls.py :contentReference[oaicite:2]{index=2}  
- views.py :contentReference[oaicite:3]{index=3}  

All authentication rules, permission enforcement, serialization structure, and relationship logic reflect the actual Django REST implementation.

---

# Follow Object Specification

Serialized via `FollowSerializer`.

Although follow objects are not directly returned in these endpoints (authors are returned instead), the internal structure is:

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string (constant) | "follow" | Identifies object type. |
| actor | Author object | {Author JSON} | The author initiating the follow. |
| target | Author object | {Author JSON} | The author being followed. |

Important:
- These endpoints return Author objects, not raw Follow objects.
- Follow relationships are resolved internally using service functions.

---

# 1. GET Following List

Endpoint:
GET /api/authors/{serial}/following

Authentication:
Required  
Supports:
- HTTP Basic
- Session Authentication  

Permission:
Must be authenticated as the author identified by `{serial}`.

---

## When to Use

Use this endpoint when:

- Building "Following" page.
- Displaying social graph.
- Rendering list of users this author follows.
- Checking follow relationships client-side.

Do NOT use this endpoint:

- To retrieve followers.
- To approve follow requests.
- To check if a single follow exists (no boolean endpoint implemented).

---

## How to Use

Path Parameter:

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Identifies author whose following list is requested |

Example Request:

GET /api/authors/550e8400-e29b-41d4-a716-446655440000/following

---

## Response Structure

Returns a JSON array of Author objects.

Each object:

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "author" | Object type identifier |
| fqid | string | "http://localhost:8000/api/authors/456" | Fully qualified ID |
| serial | UUID | "7c9e6679-7425-40de-944b-e07fc1f90ae7" | Local author UUID |
| user | integer | 5 | Django user ID |
| github | string \| null | null | GitHub URL |
| profile_image | string \| null | null | Profile image |
| description | string \| null | "" | Author bio |
| display_name | string | "Bob" | Public display name |

Example Response:

```json
[
  {
    "type": "author",
    "fqid": "http://localhost:8000/api/authors/456",
    "serial": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "user": 5,
    "github": null,
    "profile_image": null,
    "description": "",
    "display_name": "Bob"
  }
]
```

---

## Why This Endpoint Exists

- Allows authors to manage and visualize their social graph.
- Enables client-side filtering of entries (e.g., show posts from followed authors).
- Required for implementing friend logic (mutual follow).

Internally uses:
get_followings(author) from social services :contentReference[oaicite:4]{index=4}

---

## Error Handling

| Status | Meaning |
|--------|----------|
| 403 | Authenticated user does not match `{serial}` |
| 404 | Author does not exist |
| 401 | Authentication required |

---

## Interesting Implementation Notes

- Strict identity enforcement: you cannot view another author's following list.
- No pagination implemented (returns full list).
- Only returns local authors.
- No sorting guarantees (depends on DB ordering).

---

# 2. GET Follow Requests

Endpoint:
GET /api/authors/{serial}/follow_requests

Authentication:
Required  
Supports:
- HTTP Basic
- Session Authentication  

Permission:
Must be authenticated as the author identified by `{serial}`.

---

## When to Use

Use when:

- Building "Pending Follow Requests" UI.
- Allowing authors to review incoming follow requests.
- Implementing follow approval system.

Do NOT use:

- To automatically accept requests (no endpoint implemented).
- To retrieve outgoing requests.
- To approve/reject requests (not implemented here).

---

## How to Use

Path Parameter:

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Author whose incoming requests are retrieved |

Example Request:

GET /api/authors/550e8400-e29b-41d4-a716-446655440000/follow_requests

---

## Response Structure

Returns array of Author objects representing users who requested to follow.

Same Author schema as above.

Example Response:

```json
[
  {
    "type": "author",
    "fqid": "http://localhost:8000/api/authors/789",
    "serial": "9f1c2d3e-aaaa-bbbb-cccc-123456789abc",
    "user": 7,
    "github": null,
    "profile_image": null,
    "description": "",
    "display_name": "Charlie"
  }
]
```

---

## Why This Endpoint Exists

- Supports controlled follow approval.
- Separates follow intent from confirmed follow.
- Required for private/social network design.

Internally uses:
get_follow_requests(author) :contentReference[oaicite:5]{index=5}

---

## Error Handling

| Status | Meaning |
|--------|----------|
| 403 | Authenticated user does not match `{serial}` |
| 404 | Author not found |
| 401 | Authentication required |

---

# Authentication & Permission Summary

| Endpoint | Authentication | Must Match Author | Pagination |
|------------|---------------|------------------|-------------|
| GET following | Required | Yes | No |
| GET follow_requests | Required | Yes | No |

---

# What Is NOT Implemented

The following are NOT available in this API:

- Accept follow request endpoint
- Reject follow request endpoint
- Remove follower endpoint
- Check single follow boolean endpoint
- Pagination for follow lists
- Public access to follow lists
- Admin override access

---

# Design Rationale

1. Strict identity control ensures privacy.
2. Follow graph is private by default.
3. Separation between "following" and "follow requests" improves clarity.
4. Simple author list return avoids nested follow object complexity.
5. Built for future expansion (accept/reject not yet implemented).

---

# Summary

These endpoints:

- Enforce strict identity-based access.
- Provide social graph retrieval.
- Separate confirmed follows from pending requests.
- Return fully serialized Author objects.
- Support both Basic and Session authentication.

All documentation aligns exactly with the Django REST implementation.
