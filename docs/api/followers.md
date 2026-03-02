# Followers & Following API Documentation

This document describes all **follow-related endpoints** implemented in the application.
These endpoints manage following relationships between authors.

---

## Follow Object

Serialized via `FollowSerializer`.

| Field | Type | Description |
|----|----|------------|
| `type` | string | Always `"follow"` |
| `actor` | object | Author initiating the follow |
| `target` | object | Author being followed |

---

## Get Following List

### Endpoint

```
GET /api/authors/{serial}/following
```

### Authentication
- Required
- Must be authenticated as the author

### Behavior
- Returns authors that this author is currently following

### Example Response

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

### Errors

| Status | Reason |
|------|-------|
| 403 | Not the author |
| 404 | Author not found |

---

## Get Follow Requests

### Endpoint

```
GET /api/authors/{serial}/follow_requests
```

### Authentication
- Required
- Must be authenticated as the author

### Behavior
- Returns authors who have requested to follow this author
- Requests are not automatically accepted

### Example Response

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

### Errors

| Status | Reason |
|------|-------|
| 403 | Not the author |
| 404 | Author not found |