# Authors API Documentation

This document describes all **Author-related endpoints** implemented in this application.
The API is part of a **social blogging platform** built with Django REST Framework.

All behavior, fields, permissions, and responses described here are derived **directly from the implementation**.

---

## Author Object

### Serialized Author Fields

Returned by `AuthorSerializer`.

| Field | Type | Description |
|-----|-----|------------|
| `type` | string | Always `"author"` |
| `fqid` | string | Fully-qualified author ID |
| `serial` | UUID | Local author UUID |
| `user` | int | Django User ID |
| `github` | string \| null | GitHub profile URL |
| `profile_image` | string \| null | Profile image URL |
| `description` | string \| null | Author bio/description |
| `display_name` | string | Public display name |

---

## Authentication Overview

| Endpoint | Authentication | Notes |
|------|---------------|------|
| List authors | HTTP Basic | Required |
| Get author | Optional | Public read |
| Update author | Required | Must be author |
| Following APIs | Required | Must be author |

Authentication mechanisms used:
- HTTP Basic Authentication
- Session Authentication (where applicable)

---

## Get All Authors (Paginated)

### Endpoint

```
GET /api/authors/?page=<page>&size=<size>
```

### Authentication
- **Required** (HTTP Basic)

### Query Parameters

| Name | Type | Required |
|----|----|---------|
| `page` | int | Yes |
| `size` | int | Yes |

Both values must be integers ≥ 1.

### Behavior
- Returns a paginated list of **all authors registered on this node**
- Invalid or missing pagination returns `400 Bad Request`

### Example Response

```json
[
  {
    "type": "author",
    "fqid": "http://localhost:8000/api/authors/123",
    "serial": "550e8400-e29b-41d4-a716-446655440000",
    "user": 3,
    "github": "https://github.com/example",
    "profile_image": null,
    "description": "CS student",
    "display_name": "Alice"
  }
]
```

### Error Codes

| Status | Reason |
|------|-------|
| 400 | Invalid or missing pagination |
| 401 | Authentication required |

---

## Get Single Author (Local)

### Endpoint

```
GET /api/authors/{author_serial}/
```

### Authentication
- Optional

### Behavior
- Retrieves a **single local author** by UUID
- Publicly readable

### Example Response

```json
{
  "type": "author",
  "fqid": "http://localhost:8000/api/authors/123",
  "serial": "550e8400-e29b-41d4-a716-446655440000",
  "user": 3,
  "github": "https://github.com/example",
  "profile_image": null,
  "description": "CS student",
  "display_name": "Alice"
}
```

### Errors

| Status | Reason |
|------|-------|
| 404 | Author not found |

---

## Update Author Profile

### Endpoint

```
PUT /api/authors/{author_serial}/
```

### Authentication
- Required
- Must be authenticated **as the author**

### Request Body

```json
{
  "display_name": "New Name",
  "github": "https://github.com/new",
  "profile_image": "https://example.com/image.png",
  "description": "Updated bio"
}
```

### Behavior
- Updates author profile fields
- Partial updates are **not supported** (fields are read directly)

### Errors

| Status | Reason |
|------|-------|
| 403 | Not the author |
| 404 | Author not found |
| 400 | Invalid request body |

---

## Get Following List

### Endpoint

```
GET /api/authors/{serial}/following
```

### Authentication
- Required
- Must be authenticated **as the author**

### Behavior
- Returns authors that this author is following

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
- Must be authenticated **as the author**

### Behavior
- Returns authors who have sent follow requests
- Uses the social follow system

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