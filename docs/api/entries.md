# Entries API Documentation

This document describes all **Entry-related endpoints** implemented in the application.
Entries represent blog posts created by authors and support visibility controls, comments, likes, and images.

All behavior described here reflects the **actual Django REST implementation**.

---

## Entry Object

### Serialized Entry Fields

Returned by `EntrySerializer`.

| Field | Type | Description |
|----|----|------------|
| `type` | string | Always `"entry"` |
| `fqid` | string | Fully-qualified entry ID |
| `serial` | UUID | Local entry UUID |
| `title` | string | Entry title |
| `description` | string | Entry description |
| `content_type` | string | MIME type (e.g. `text/plain`, `image/png;base64`) |
| `content` | string | Entry content (text or base64) |
| `visbility` | string | Visibility level (`PUBLIC`, `FRIENDS`, `UNLISTED`) |
| `published` | datetime | Creation timestamp |
| `updated` | datetime | Last updated timestamp |
| `author` | object | Embedded Author object |
| `likes` | object | Embedded Likes object |
| `comments` | object | Embedded Comments object |

---

## Get Single Entry (Local)

### Endpoint

```
GET /api/authors/{author_serial}/entries/{entry_serial}
```

### Authentication
- Optional

### Visibility Rules
- `PUBLIC`: Always accessible
- `FRIENDS`: Only author or friends
- `UNLISTED`: Accessible via list endpoints

### Errors

| Status | Reason |
|------|-------|
| 403 | Visibility restriction |
| 404 | Entry or author not found |

---

## Update Entry

### Endpoint

```
PUT /api/authors/{author_serial}/entries/{entry_serial}
```

### Authentication
- Required
- Must be authenticated as the author

### Request Body

```json
{
  "title": "Updated title",
  "description": "Updated description",
  "content_type": "text/plain",
  "visibility": "PUBLIC",
  "content": "Updated content"
}
```

### Errors

| Status | Reason |
|------|-------|
| 403 | Not the author |
| 404 | Entry not found |
| 400 | Invalid request |

---

## Delete Entry

### Endpoint

```
DELETE /api/authors/{author_serial}/entries/{entry_serial}
```

### Authentication
- Required
- Must be authenticated as the author

### Errors

| Status | Reason |
|------|-------|
| 403 | Not the author |
| 404 | Entry not found |

---

## Get Entry by FQID

### Endpoint

```
GET /api/entries/{fqid}
```

### Authentication
- Required

### Visibility Rules
- `PUBLIC`: Accessible
- `FRIENDS`: Author or friend only

### Errors

| Status | Reason |
|------|-------|
| 403 | Visibility restriction |
| 404 | Entry not found |

---

## Get Author Entries (Paginated)

### Endpoint

```
GET /api/authors/{author_serial}/entries/?page=<page>&size=<size>
```

### Authentication
- Optional

### Pagination
- `page` and `size` are required
- Must be integers ≥ 1

### Returned Entries Based on Relationship

| Requester | Returned Entries |
|---------|------------------|
| Unauthenticated | PUBLIC |
| Author | FRIENDS |
| Friend | FRIENDS |
| Follower | UNLISTED |
| Other | PUBLIC |

### Errors

| Status | Reason |
|------|-------|
| 400 | Invalid pagination |
| 404 | Author not found |

---

## Create Entry

### Endpoint

```
POST /api/authors/{author_serial}/entries/
```

### Authentication
- Required
- Must be authenticated as the author

### Request Body
- Must conform to `EntrySerializer`

### Errors

| Status | Reason |
|------|-------|
| 403 | Not the author |
| 404 | Author not found |
| 400 | Validation error |

---

## Get Entry Image (Local)

### Endpoint

```
GET /api/authors/{author_serial}/entries/{entry_serial}/image
```

### Authentication
- Optional

### Requirements
- Entry `content_type` must include:
  - `"image"`
  - `"base64"`

### Behavior
- Returns raw binary image data
- Visibility rules apply (`FRIENDS` restricted)

### Errors

| Status | Reason |
|------|-------|
| 403 | Visibility restriction |
| 404 | Not an image or entry not found |

---

## Get Entry Image by FQID

### Endpoint

```
GET /api/entries/{fqid}/image
```

### Authentication
- Required

### Behavior
- Same as local image endpoint
- Uses FQID instead of serial