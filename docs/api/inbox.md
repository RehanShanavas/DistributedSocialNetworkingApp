# Inbox API

This document describes the Inbox endpoint used for receiving federated objects.

The Inbox API exists as a **stub** and is **not fully implemented**.

---

## Endpoint

```
POST /api/authors/{author_serial}/inbox
```

---

## Authentication

- HTTP Basic Authentication required

---

## Supported Object Types

The Inbox endpoint inspects the `type` field in the request body.

| Type | Status |
|----|--------|
| `entry` | Not implemented |
| `follow` | Not implemented |
| `comment` | Not implemented |
| `like` | Not implemented |

All supported types currently return:

```
501 Not Implemented
```

---

## Request Format

```json
{
  "type": "entry" | "follow" | "comment" | "like"
}
```

---

## Error Responses

| Status | Reason |
|------|-------|
| 400 | Missing or invalid `type` |
| 404 | Author not found |
| 501 | Feature not implemented |