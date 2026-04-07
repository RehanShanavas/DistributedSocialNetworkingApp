
# Inbox API – Fully Augmented Documentation


# Endpoint

POST /api/authors/{author_serial}/inbox/

---

# Authentication

Accepts either:
- A logged-in session user, OR
- HTTP Basic Authentication matching a valid and enabled `InboxCredential` record

Both are checked by the `get_auth(request)` helper.

If neither condition is met → `401 Unauthorized`.

---

# Purpose of the Inbox

The Inbox endpoint is the core federation delivery mechanism:

- Receives entries, likes, comments, and follow requests from remote nodes.
- Stores remote content locally for rendering in streams and profiles.
- Handles follow relationship updates (acceptance, rejection) between nodes.
- Supports ActivityPub-style object delivery over HTTP POST.

---

# When to Use

You should use this endpoint when:

- Delivering remote objects (entries, follows, comments, likes) to a local author.
- Implementing federation between nodes.
- Notifying a local author that a remote author has followed, commented, or liked.

You should NOT use this endpoint for:

- Creating local entries.
- Creating local comments.
- Sending follow requests locally.
- Liking posts locally.

Those actions have separate local endpoints.

---

# Path Parameter

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| author_serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Identifies the local author receiving the inbox object |

If the author does not exist → 404.

---

# Request Body Specification

The request MUST include a `type` field.

| Field | Type | Example | Required | Purpose |
|--------|--------|-----------|------------|------------|
| type | string | "entry" | Yes | Determines how the object is handled |

Supported type values:

| Type Value | Intended Meaning | Current Status |
|-------------|------------------|----------------|
| entry | A remote post | Implemented |
| follow | A follow relationship event | Implemented |
| comment | A remote comment | Implemented |
| like | A remote like (entry or comment) | Implemented |

If `type` is not one of these values → `400 Bad Request`.

---

# Dispatch Behavior

Internal flow:

1. Verify author exists (404 if not).
2. Verify `get_auth(request)` passes (401 if not).
3. Read `type` from request body (400 if missing or unrecognized).
4. Dispatch to the appropriate handler:
   - `post_entry()`
   - `post_follow()`
   - `post_comment()`
   - `post_like()`

---

# Handler: post_entry

Called when `type == "entry"`.

## Purpose

Receives and stores a remote entry, including its embedded author, comments, and likes.

## Request Body Fields

The full entry object should be sent in the request body.

| Field | Type | Required | Notes |
|--------|--------|----------|-------|
| type | string | Yes | Must be `"entry"` |
| id | string (URL) | Yes | FQID of the entry |
| author | object | Yes | Full Author object |
| title | string | Yes | Entry title |
| content | string | Yes | Entry body |
| contentType | string | Yes | MIME type |
| visibility | string | Yes | `PUBLIC`, `FRIENDS`, or `UNLISTED` |
| published | datetime | Yes | ISO 8601 timestamp |
| comments | object | No | Embedded CommentsSerializer object |
| likes | object | No | Embedded LikesSerializer object |

## Behavior

1. Deserializes the author object (creates ghost user if needed).
2. Deserializes the entry, linking it to the author.
3. Deserializes embedded comments and likes if present.
4. Saves all objects to the local database.

## Ghost Users

If the entry comes from an unauthenticated (anonymous) remote request:
- A temporary Django user is created with a random username (e.g., `remote_1234567890`).
- The author is linked to this ghost user.
- Ghost users never receive real login credentials.

## Response

200 OK on success.
400 Bad Request if deserialization fails.

---

# Handler: post_follow

Called when `type == "follow"`.

## Purpose

Receives a follow relationship event from a remote node.

This covers:
- A remote author sending a follow request.
- A remote node accepting or rejecting a follow.

## Request Body Fields

| Field | Type | Required | Notes |
|--------|--------|----------|-------|
| type | string | Yes | Must be `"follow"` |
| actor | object | Yes | Author object of the follow initiator |
| object | object | Yes | Author object of the follow target |
| state | string | No | `"ACCEPTED"` or `"REJECTED"` — if absent, treated as a new follow request |

## Behavior

1. Deserializes both actor and target authors.
2. Creates or updates the local `Follow` record.
3. If `state == "REJECTED"`, the follow is deleted rather than saved.
4. Otherwise, the follow status is set based on the `state` field.

## Response

200 OK on success.
400 Bad Request if deserialization fails or required fields are missing.

---

# Handler: post_comment

Called when `type == "comment"`.

## Purpose

Receives a comment on an entry and stores it locally.

## Request Body Fields

| Field | Type | Required | Notes |
|--------|--------|----------|-------|
| type | string | Yes | Must be `"comment"` |
| author | object | Yes | Author object of the commenter |
| entry | string (URL) | Yes | FQID of the entry being commented on |
| content | string | Yes | Comment text |
| published | datetime | No | ISO 8601 timestamp |
| id | string (URL) | No | FQID of the comment |

## Behavior

1. Validates that `type`, `entry`, and `content` are present (400 if missing).
2. Deserializes the author object.
3. Deserializes the comment, linking it to the specified entry by FQID.
4. Saves the comment to the local database.

## Response

200 OK on success.
400 Bad Request if required fields are missing or deserialization fails.

---

# Handler: post_like

Called when `type == "like"`.

## Purpose

Receives a like on an entry or comment and stores it locally.

## Request Body Fields

| Field | Type | Required | Notes |
|--------|--------|----------|-------|
| type | string | Yes | Must be `"like"` |
| author | object | Yes | Author object of the liker |
| object | string (URL) | Yes | FQID of the liked object (entry or comment) |
| published | datetime | No | ISO 8601 timestamp |
| id | string (URL) | No | FQID of the like |

## Behavior

1. Calls `deserialize_general_like()` which detects whether the target is an entry or a comment by checking the `object` FQID.
2. Creates either a `Like` or `CommentLike` object accordingly.
3. Saves the like to the local database.

## Response

200 OK on success.
400 Bad Request if deserialization fails or required fields are missing.

---

# Full Error Table

| Status | Meaning |
|--------|----------|
| 400 | Missing or invalid `type`, or failed deserialization |
| 401 | Not authenticated (no session, no valid InboxCredential) |
| 404 | Author not found |
| 200 | Object received and stored successfully |

---

# Example Requests

## Delivering an Entry

```json
{
  "type": "entry",
  "id": "http://remote.example.com/api/authors/abc/entries/def",
  "author": {
    "type": "author",
    "fqid": "http://remote.example.com/api/authors/abc",
    "displayName": "Alice",
    "host": "http://remote.example.com/",
    "web": "http://remote.example.com/authors/abc",
    "github": null,
    "profileImage": null,
    "description": "A remote blogger"
  },
  "title": "Hello from Remote",
  "description": "Cross-node entry",
  "content": "This was posted remotely.",
  "contentType": "text/plain",
  "visibility": "PUBLIC",
  "published": "2025-04-01T10:00:00Z"
}
```

---

## Delivering a Follow Request

```json
{
  "type": "follow",
  "actor": {
    "type": "author",
    "fqid": "http://remote.example.com/api/authors/abc",
    "displayName": "Alice"
  },
  "object": {
    "type": "author",
    "fqid": "http://local.example.com/api/authors/xyz",
    "displayName": "Bob"
  }
}
```

---

## Delivering a Like

```json
{
  "type": "like",
  "author": {
    "type": "author",
    "fqid": "http://remote.example.com/api/authors/abc",
    "displayName": "Alice"
  },
  "object": "http://local.example.com/api/authors/xyz/entries/123"
}
```

---

# Security Considerations

Since this endpoint is intended for federation:

- Authentication is required (session OR valid InboxCredential).
- InboxCredentials are managed by the node admin through the Node Management UI.
- Disabled InboxCredentials are rejected immediately without further checks.
- Object payload validation is performed during deserialization.
- No signature verification is performed beyond Basic Auth.

---

# Design Notes

1. Uses a dispatch table keyed on `type` for clean handler separation.
2. Each handler is independently extensible.
3. Deserialization functions return `(object, error_string)` tuples; callers save explicitly.
4. Ghost users decouple remote content ingestion from local user management.

---

# Summary

The Inbox API:

- Is a fully implemented federation delivery endpoint.
- Accepts `POST` only.
- Requires session auth OR valid InboxCredential via HTTP Basic.
- Handles entry, follow, comment, and like objects.
- Stores all received objects in the local database.
- Creates ghost users for anonymous remote content.
- Returns 200 on success, 400 on bad input, 401 on missing auth.

This documentation fully covers:

- When to use
- How to use
- Handler behavior per type
- Field specifications
- Example payloads
- Error behavior
- Security model

All strictly aligned with the current codebase.
