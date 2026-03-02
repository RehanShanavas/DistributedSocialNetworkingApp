
# Inbox API – Fully Augmented Documentation

This documentation is derived directly from:

- inbox.md :contentReference[oaicite:0]{index=0}  
- urls.py :contentReference[oaicite:1]{index=1}  
- views.py :contentReference[oaicite:2]{index=2}  

All behavior described below reflects the actual Django REST implementation.

⚠️ IMPORTANT: The Inbox API currently exists as a stub and does not process any objects.

---

# Endpoint

POST /api/authors/{author_serial}/inbox

---

# Authentication

Required:
- HTTP Basic Authentication

Session authentication is not configured for this endpoint.

---

# Purpose of the Inbox

The Inbox endpoint is designed to support:

- Federated delivery of objects from remote nodes.
- Receiving entries, likes, comments, and follow requests.
- ActivityPub-style message delivery.

However, the logic for handling these objects has NOT been implemented.

---

# When to Use

You should use this endpoint when:

- Implementing federation between nodes.
- Delivering remote objects to a local author.
- Simulating distributed social networking.

You should NOT use this endpoint for:

- Creating local entries.
- Creating local comments.
- Sending follow requests locally.
- Liking posts locally.

Those actions have separate endpoints.

---

# Path Parameter

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| author_serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Identifies author receiving the inbox object |

If the author does not exist → 404.

---

# Request Body Specification

The request MUST include a `type` field.

| Field | Type | Example | Required | Purpose |
|--------|--------|-----------|------------|------------|
| type | string | "entry" | Yes | Determines how the object is handled |

Currently supported values:

| Type Value | Intended Meaning | Current Status |
|-------------|------------------|----------------|
| entry | A remote post | 501 Not Implemented |
| follow | A follow request | 501 Not Implemented |
| comment | A remote comment | 501 Not Implemented |
| like | A remote like | 501 Not Implemented |

Example Request:

```json
{
  "type": "entry"
}
```

---

# Behavior

Internal flow (from views implementation):

1. Verify author exists.
2. Verify request contains `type`.
3. Map type to handler:
   - post_entry
   - post_follow
   - post_comment
   - post_like
4. Each handler currently returns:
   501 Not Implemented

If `type` is not recognized → 400.

---

# Response Behavior

## Valid type but not implemented

Response:

501 Not Implemented

Empty body.

---

## Missing type field

Response:

400 Bad Request

---

## Invalid type value

Example:

```json
{
  "type": "unknown_object"
}
```

Response:

400 Bad Request

---

## Author not found

Response:

404 Not Found

---

# Full Error Table

| Status | Meaning |
|--------|----------|
| 400 | Missing or invalid `type` |
| 404 | Author not found |
| 401 | Authentication required |
| 501 | Feature not implemented |

---

# Why This Endpoint Exists

Even though it is not implemented, it exists to:

- Satisfy federation architecture requirements.
- Allow future expansion.
- Separate inbound object handling from normal CRUD endpoints.
- Prepare for distributed node communication.

---

# What Is Not Implemented

The following behaviors are NOT implemented:

- Storing remote entries
- Accepting follow requests
- Creating remote comments
- Recording remote likes
- Inbox storage model
- Deduplication logic
- Signature verification
- Activity validation

---

# Security Considerations

Since this endpoint is intended for federation:

- Authentication is required (Basic).
- No object validation is currently performed.
- No authorization checks beyond author existence.
- No schema validation beyond checking `type`.

Future implementation should include:

- Payload validation
- Signature verification
- Object schema enforcement
- Duplicate prevention
- Permission enforcement

---

# Design Notes

1. Uses a dispatch table for object types.
2. Cleanly separated handler methods for each type.
3. Easily extendable by implementing:
   - post_entry
   - post_follow
   - post_comment
   - post_like

4. Returns explicit 501 for clarity.

---

# Summary

The Inbox API:

- Is a stub endpoint.
- Requires Basic authentication.
- Accepts POST only.
- Validates only the `type` field.
- Returns 501 for all supported types.
- Exists to support future federation features.

This documentation fully covers:

- When to use
- How to use
- Why it exists
- Why not to use it for local actions
- Field types
- Examples
- Error behavior
- Implementation details

All strictly aligned with the current codebase.
