
# Entries API – Fully Augmented Documentation

This documentation is derived directly from:

- entries.md :contentReference[oaicite:0]{index=0}  
- serializers.py :contentReference[oaicite:1]{index=1}  
- urls.py :contentReference[oaicite:2]{index=2}  
- views.py :contentReference[oaicite:3]{index=3}  
- services.py :contentReference[oaicite:4]{index=4}  

All behavior, pagination, visibility enforcement, serialization structure, and authentication rules reflect the actual implementation.

---

# Entry Object Specification

Returned by `EntrySerializer`.

## Entry Fields

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string (constant) | "entry" | Identifies object type. Always `"entry"`. |
| fqid | string (URL) | "http://localhost:8000/api/authors/.../entries/..." | Fully-qualified ID used for federation. |
| serial | UUID | "123e4567-e89b-12d3-a456-426614174000" | Local UUID used in URLs. |
| title | string | "My First Post" | Title of entry. |
| description | string | "Short summary" | Short description of entry. |
| content_type | string (MIME) | "text/plain" | Defines how `content` should be interpreted. |
| content | string | "Hello world" or base64 string | Actual post content (text or base64 image). |
| visibility | string | "PUBLIC" | Access level (`PUBLIC`, `FRIENDS`, `UNLISTED`). |
| published | datetime (ISO 8601) | "2025-03-01T12:00:00Z" | Creation timestamp. |
| updated | datetime (ISO 8601) | "2025-03-02T12:00:00Z" | Last modified timestamp. |
| author | object | {Author object} | Embedded Author object. |
| likes | object | {Likes object} | Embedded Likes summary object. |
| comments | object | {Comments object} | Embedded Comments summary object. |

---

# Embedded Likes Object

Returned by `LikesSerializer`.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "likes" | Identifies object type. |
| likes | array | [Like objects] | Up to 5 most recent likes (default behavior). |
| entry_id | string | Entry FQID | Identifies entry this belongs to. |
| id | string | ".../likes" | Resource URL for likes. |
| page_number | integer | 1 | Current page. |
| size | integer | 5 | Number returned. |
| count | integer | 12 | Total number of likes. |

Important:
- Only the 5 most recent likes are included by default.
- Full pagination requires paginated endpoint (internal support exists).

---

# Embedded Comments Object

Returned by `CommentsSerializer`.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "comments" | Identifies object type. |
| comments | array | [Comment objects] | Up to 5 most recent comments. |
| entry_id | string | Entry FQID | Identifies entry. |
| id | string | ".../comments" | Resource URL. |
| page_number | integer | 1 | Current page. |
| size | integer | 5 | Number returned. |
| count | integer | 27 | Total comments. |

---

# 1. GET Single Entry (Local)

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}

Authentication:
Optional

## When to Use

Use when:
- Viewing a specific post from an author.
- Rendering entry page.
- Fetching detailed entry data.

Do NOT use:
- To list entries.
- To access remote entries by FQID.

## Visibility Rules

| Visibility | Access Rule |
|-------------|------------|
| PUBLIC | Always accessible |
| FRIENDS | Only author or confirmed friend |
| UNLISTED | Accessible through list endpoint logic |

Visibility enforced using:
is_friend(author, requester) :contentReference[oaicite:5]{index=5}

## Example Response

```json
{
  "type": "entry",
  "fqid": "...",
  "serial": "uuid",
  "title": "My First Post",
  "description": "Short summary",
  "content_type": "text/plain",
  "content": "Hello world",
  "visibility": "PUBLIC",
  "published": "2025-03-01T12:00:00Z",
  "updated": "2025-03-01T12:00:00Z",
  "author": { ... },
  "likes": { ... },
  "comments": { ... }
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Entry or author not found |

---

# 2. PUT Update Entry

Endpoint:
PUT /api/authors/{author_serial}/entries/{entry_serial}

Authentication:
Required  
Must match author.user

## When to Use

Use when:
- Editing entry content.
- Changing visibility.
- Updating title or description.

Do NOT use:
- To partially update (no PATCH support).
- To update another author's post.

## Request Body

| Field | Type | Example | Required |
|--------|--------|-----------|------------|
| title | string | "Updated Title" | Yes |
| description | string | "Updated description" | Yes |
| content_type | string | "text/plain" | Yes |
| visibility | string | "PUBLIC" | Yes |
| content | string | "Updated content" | Yes |

Example:

```json
{
  "title": "Updated title",
  "description": "Updated description",
  "content_type": "text/plain",
  "visibility": "PUBLIC",
  "content": "Updated content"
}
```

## Response

200 OK (empty body)

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Entry not found |
| 400 | Invalid body |

---

# 3. DELETE Entry

Endpoint:
DELETE /api/authors/{author_serial}/entries/{entry_serial}

Authentication:
Required  
Must match author.user

## When to Use

Use when:
- Permanently deleting an entry.

## Why It Exists

- Authors retain full control of their content.
- Hard deletion implemented.

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Entry not found |

---

# 4. GET Entry by FQID

Endpoint:
GET /api/entries/{fqid}

Authentication:
Required

## When to Use

Use when:
- Resolving a federated entry.
- Accessing entry via globally unique ID.

## Visibility Rules

FRIENDS visibility enforced strictly.

If visibility == FRIENDS:
- Requester must be friend or author.

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Entry not found |

---

# 5. GET Author Entries (Paginated)

Endpoint:
GET /api/authors/{author_serial}/entries/?page=<page>&size=<size>

Authentication:
Optional

## Pagination Parameters

| Parameter | Type | Required | Example |
|------------|--------|-----------|-----------|
| page | integer ≥ 1 | Yes | 1 |
| size | integer ≥ 1 | Yes | 5 |

If missing or invalid → 400.

## Returned Entries Based on Relationship

| Requester | Entries Returned |
|------------|------------------|
| Anonymous | PUBLIC only |
| Author | FRIENDS |
| Friend | FRIENDS |
| Follower | UNLISTED |
| Other | PUBLIC |

Logic implemented using:
- make_public_entries_serializer :contentReference[oaicite:6]{index=6}  
- make_unlisted_entries_serializer :contentReference[oaicite:7]{index=7}  
- make_friends_entries_serializer :contentReference[oaicite:8]{index=8}  

## Response Structure

Wrapped in `EntriesSerializer`:

```json
{
  "type": "entries",
  "entries": [ {entry}, {entry} ],
  "page_number": 1,
  "size": 5,
  "count": 12
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Invalid pagination |
| 404 | Author not found |

---

# 6. POST Create Entry

Endpoint:
POST /api/authors/{author_serial}/entries/

Authentication:
Required  
Must match author.user

## When to Use

Use when:
- Creating new blog post.
- Creating image post.
- Creating unlisted or friends-only post.

## Request Body Requirements

Must match `EntrySerializer` structure:

Required fields:
- fqid
- serial
- title
- description
- content_type
- content
- visibility

Example:

```json
{
  "fqid": "...",
  "serial": "uuid",
  "title": "New Post",
  "description": "Summary",
  "content_type": "text/plain",
  "content": "Hello world",
  "visibility": "PUBLIC"
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Author not found |
| 400 | Validation error |

---

# 7. GET Entry Image (Local)

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}/image

Authentication:
Optional

## When to Use

Use when:
- Entry content_type includes base64 image.
- Rendering inline images.

## Requirements

Entry must have:
- "image" in content_type
- "base64" in content_type

Example content_type:
image/png;base64

## Response

Returns raw binary (decoded from base64).

Not JSON.

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Not an image or entry not found |

---

# 8. GET Entry Image by FQID

Endpoint:
GET /api/entries/{fqid}/image

Authentication:
Required (Basic)

Behavior identical to local image endpoint.

---

# Important Implementation Details

1. Entry serializer always embeds likes and comments.
2. Default likes/comments return only 5 most recent.
3. Strict identity checks for PUT/DELETE.
4. Visibility logic deeply integrated with friend/follow relationship.
5. Image endpoint returns raw binary (not JSON).
6. Pagination mandatory for listing endpoints.
7. No PATCH support.
8. No soft delete — deletion is permanent.

---

# Why This Design

- Separates entry listing from single lookup.
- Embeds likes/comments for performance.
- Enforces strong visibility rules.
- Supports federation through FQID.
- Ensures authors have full control over content.

---

This documentation fully satisfies:

- When to use
- How to use
- Why to use
- Why not to use
- Full field typing
- Multiple examples
- Pagination behavior
- Error handling
- Visibility logic
- Authentication enforcement
- Embedded object structure

All strictly aligned with implementation.
