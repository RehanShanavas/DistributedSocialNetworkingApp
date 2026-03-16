# Entries API – Fully Augmented Documentation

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
| content | string | "Hello world" or base64 string | Actual entry content. |
| visibility | string | "PUBLIC" | Access level (`PUBLIC`, `FRIENDS`, `UNLISTED`). |
| published | datetime (ISO 8601) | "2025-03-01T12:00:00Z" | Creation timestamp. |
| updated | datetime (ISO 8601) | "2025-03-02T12:00:00Z" | Last modified timestamp. |
| author | object | {Author object} | Embedded Author object. |
| likes | object | {Likes object} | Embedded likes summary object. |
| comments | object | {Comments object} | Embedded comments summary object. |

---

# Embedded Likes Object

Returned by `LikesSerializer`.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "likes" | Identifies object type. |
| src | array | [Like objects] | List of returned likes. |
| web | string | "http://localhost:8000/authors/.../entries/.../likes" | Web URL associated with the likes collection. |
| id | string | "http://localhost:8000/api/authors/.../entries/.../likes" | API resource URL for likes. |
| page_number | integer | 1 | Current page. |
| size | integer | 5 | Number returned. |
| count | integer | 12 | Total number of likes. |

Important:
- Embedded likes in entry responses include only the 5 most recent likes.
- Dedicated likes endpoints expose the collection resource.

---

# Embedded Comments Object

Returned by `CommentsSerializer`.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "comments" | Identifies object type. |
| src | array | [Comment objects] | List of returned comments. |
| web | string | "http://localhost:8000/authors/.../entries/.../comments" | Web URL associated with the comments collection. |
| id | string | "http://localhost:8000/api/authors/.../entries/.../comments" | API resource URL. |
| page_number | integer | 1 | Current page. |
| size | integer | 5 | Number returned. |
| count | integer | 27 | Total comments. |

Important:
- Embedded comments in entry responses include only the 5 most recent comments.
- Dedicated comments endpoints expose the collection resource.

---

# 1. GET Single Entry (Local)

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}

Authentication:
Optional

## When to Use

Use when:
- Viewing a specific entry from an author.
- Rendering a detailed entry page.
- Fetching full entry data using local UUID paths.

Do NOT use:
- To list entries for an author.
- To retrieve an entry by FQID.

## Visibility Rules

| Visibility | Access Rule |
|-------------|------------|
| PUBLIC | Always accessible |
| FRIENDS | Only the author or a confirmed friend |
| UNLISTED | Accessible when directly requested |

Visibility is enforced using friendship checks in the view layer.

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
Must match `author.user`

## When to Use

Use when:
- Editing entry content.
- Changing visibility.
- Updating title or description.

Do NOT use:
- To partially update with PATCH.
- To update another author's entry.

## Request Body

Fields accepted by the implementation:

| Field | Type | Example | Required |
|--------|--------|-----------|------------|
| title | string | "Updated Title" | No |
| description | string | "Updated description" | No |
| contentType | string | "text/plain" | No |
| visibility | string | "PUBLIC" | No |
| content | string | "Updated content" | No |

Only the fields provided in the request are updated.

Example:

```json
{
  "title": "Updated title",
  "description": "Updated description",
  "contentType": "text/plain",
  "visibility": "PUBLIC",
  "content": "Updated content"
}
```

## Response

200 OK

Empty body.

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Entry not found |
| 400 | Invalid body or save failure |

---

# 3. DELETE Entry

Endpoint:
DELETE /api/authors/{author_serial}/entries/{entry_serial}

Authentication:
Required  
Must match `author.user`

## When to Use

Use when:
- Removing an entry from normal API access.

## Important Behavior

Deletion is implemented as a visibility change, not a hard database delete.

The entry is marked as:

```text
DELETED
```

and excluded from normal entry retrieval.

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
- Accessing an entry via its globally unique FQID.
- Handling cross-node references.

Do NOT use:
- To retrieve local entries by UUID path.

## Visibility Rules

| Visibility | Access Rule |
|-------------|------------|
| PUBLIC | Accessible to authenticated requesters |
| FRIENDS | Only the author or a confirmed friend |
| UNLISTED | Accessible when directly requested by FQID |

## Special Handling

The implementation normalizes hostnames in FQIDs.

Example:

```text
127.0.0.1 → localhost
```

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
| Author | PUBLIC, UNLISTED, FRIENDS |
| Friend | PUBLIC, UNLISTED, FRIENDS |
| Follower | PUBLIC and UNLISTED |
| Other authenticated user | PUBLIC only |

## Response Structure

Wrapped in `EntriesSerializer`:

```json
{
  "type": "entries",
  "src": [ {entry}, {entry} ],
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
Must match `author.user`

## When to Use

Use when:
- Creating a new text entry.
- Creating a new image entry.
- Creating PUBLIC, FRIENDS, or UNLISTED entries.

Do NOT use:
- To create an entry for another author.
- To update an existing entry.

## Request Body Requirements

Required fields:

| Field | Type | Example | Required |
|--------|--------|-----------|------------|
| title | string | "My First Entry" | Yes |
| content | string | "Hello world" | Yes |
| contentType | string | "text/plain" | Yes |
| visibility | string | "PUBLIC" | Yes |
| description | string | "Short description" | No |

## Valid Visibility Values

| Value | Meaning |
|------|------|
| PUBLIC | Accessible to everyone |
| FRIENDS | Accessible to friends |
| UNLISTED | Accessible by direct access and special listing rules |

## Example Request

```json
{
  "title": "My First Entry",
  "description": "Short description",
  "contentType": "text/plain",
  "visibility": "PUBLIC",
  "content": "Hello world"
}
```

## Response

200 OK

Empty body.

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Missing required fields or invalid visibility |
| 403 | Not the author |
| 404 | Author not found |

---

# 7. GET Entry Image (Local)

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}/image

Authentication:
Optional

## When to Use

Use when:
- Retrieving an image stored in an entry.
- Rendering binary image content from a local entry.

Do NOT use:
- For non-image entries.
- When you need the full JSON entry object.

## Requirements

Entry `content_type` must contain:
- `image`
- `base64`

Examples:
- `image/png;base64`
- `image/jpeg;base64`

## Response

Returns raw binary data decoded from base64.

This endpoint does **not** return JSON.

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Entry not found |
| 404 | Entry content is not a supported base64 image |

---

# 8. GET Entry Image by FQID

Endpoint:
GET /api/entries/{fqid}/image

Authentication:
Required  
Uses HTTP Basic Authentication.

## When to Use

Use when:
- Retrieving image content by FQID.
- Supporting federation or remote references.

## Special Handling

The implementation normalizes hostnames in FQIDs.

Example:

```text
127.0.0.1 → localhost
```

## Response

Returns raw binary data decoded from base64.

This endpoint does **not** return JSON.

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Entry not found |
| 404 | Entry content is not a supported base64 image |

---

# 9. GET Entry Comments (Local)

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}/comments

Authentication:
Optional

## When to Use

Use when:
- Viewing comments for a local entry.
- Rendering comment threads for an entry page.

## Behavior

The implementation currently returns the first page of comments using fixed pagination:
- page_number = 1
- size = 5

FRIENDS visibility is enforced before comments are returned.

## Response Structure

```json
{
  "type": "comments",
  "src": [ {comment}, {comment} ],
  "web": "...",
  "id": ".../comments",
  "page_number": 1,
  "size": 5,
  "count": 12
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Entry not found |

---

# 10. GET Entry Comments by FQID

Endpoint:
GET /api/entries/{fqid}/comments

Authentication:
Optional

## When to Use

Use when:
- Retrieving comments for an entry using its FQID.
- Supporting federated comment lookup.

## Behavior

The implementation currently returns the first page of comments using fixed pagination:
- page_number = 1
- size = 5

The implementation also normalizes:

```text
127.0.0.1 → localhost:8000
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Entry not found |

---

# 11. GET Comments Made by an Author

Endpoint:
GET /api/authors/{author_serial}/commented?page=<page>&size=<size>

Authentication:
Optional

## When to Use

Use when:
- Viewing an author's comment history.
- Building an activity view.
- Listing comments written by one author.

## Pagination Parameters

| Parameter | Type | Required | Example |
|------------|--------|-----------|-----------|
| page | integer ≥ 1 | Yes | 1 |
| size | integer ≥ 1 | Yes | 5 |

## Response Structure

```json
{
  "type": "comments",
  "src": [ {comment}, {comment} ],
  "web": "...",
  "id": ".../commented",
  "page_number": 1,
  "size": 5,
  "count": 17
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Invalid pagination |
| 404 | Author not found |

---

# 12. POST Create Comment

Endpoint:
POST /api/authors/{author_serial}/commented

Authentication:
Required  
Must match `author.user`

## When to Use

Use when:
- Creating a new local comment by a local author.

Do NOT use:
- To create a comment for another author.
- To submit a comment without an entry FQID.

## Request Body Requirements

| Field | Type | Example | Required |
|--------|--------|-----------|------------|
| type | string | "comment" | Yes |
| entry | string | "http://localhost:8000/api/authors/.../entries/..." | Yes |
| content | string | "Nice post!" | Yes |

## Example Request

```json
{
  "type": "comment",
  "entry": "http://localhost:8000/api/authors/.../entries/...",
  "content": "Nice post!"
}
```

## Response

200 OK

Empty body.

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Missing required fields, invalid type, or unknown entry |
| 403 | Not the author |
| 404 | Author not found |

---

# 13. GET Single Comment by Author and Serial

Endpoint:
GET /api/authors/{author_serial}/commented/{comment_serial}

Authentication:
Optional

## When to Use

Use when:
- Retrieving one specific local comment.
- Looking up a comment using the local author and local comment UUID.

## Visibility Rules

If the comment belongs to a FRIENDS-only entry:
- requester must be a friend of the entry author, or
- requester must be the entry author

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Comment or author not found |

---

# 14. GET Author Comments by FQID

Endpoint:
GET /api/authors/{fqid}/commented?page=<page>&size=<size>

Authentication:
Optional

## When to Use

Use when:
- Listing an author's comments by FQID.
- Supporting federated author comment lookups.

## Special Handling

The implementation normalizes:

```text
127.0.0.1 → localhost
```

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Invalid pagination |
| 404 | Author not found |

---

# 15. GET Single Comment by FQID

Endpoint:
GET /api/commented/{fqid}

Authentication:
Optional

## When to Use

Use when:
- Retrieving a single comment using its FQID.
- Supporting federated comment resolution.

## Special Handling

The implementation normalizes:

```text
127.0.0.1 → localhost
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Visibility restriction |
| 404 | Comment not found |

---

# 16. GET Likes on an Entry (Local)

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}/likes?page=<page>&size=<size>

Authentication:
Optional

## When to Use

Use when:
- Viewing the likes collection for a local entry.
- Building engagement views for an entry.

## Important Implementation Detail

Although this endpoint requires `page` and `size` query parameters, the current implementation returns the default likes serializer for the first 5 most recent likes rather than using the requested page and size values in the response.

## Response Structure

```json
{
  "type": "likes",
  "src": [ {like}, {like} ],
  "web": "...",
  "id": ".../likes",
  "page_number": 1,
  "size": 5,
  "count": 9
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Invalid pagination |
| 403 | Visibility restriction |
| 404 | Author or entry not found |

---

# 17. GET Likes on an Entry by FQID

Endpoint:
GET /api/entries/{fqid}/likes?page=<page>&size=<size>

Authentication:
Optional

## When to Use

Use when:
- Retrieving entry likes by FQID.
- Supporting federated likes lookup.

## Important Implementation Detail

Although this endpoint requires `page` and `size` query parameters, the current implementation returns the default likes serializer for the first 5 most recent likes rather than using the requested page and size values in the response.

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Invalid pagination |
| 403 | Visibility restriction |
| 404 | Entry not found |

---

# 18. GET Likes on a Comment

Endpoint:
GET /api/authors/{author_serial}/entries/{entry_serial}/comments/{comment_fqid}/likes?page=<page>&size=<size>

Authentication:
Optional

## When to Use

Use when:
- Viewing likes on a specific comment.
- Building comment engagement views.

## Important Implementation Detail

This endpoint requires `page` and `size` query parameters and returns paginated comment likes.

## Response Structure

```json
{
  "type": "likes",
  "src": [ {like}, {like} ],
  "web": ".../likes",
  "id": ".../likes",
  "page_number": 1,
  "size": 5,
  "count": 9
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 400 | Invalid pagination or invalid referenced objects |
| 403 | Visibility restriction |

---

# Important Implementation Details

1. Entry responses embed likes and comments.
2. Embedded likes and comments return only the 5 most recent items.
3. PUT and DELETE enforce strict ownership checks.
4. Visibility logic depends on friend and follow relationships.
5. Image endpoints return raw binary, not JSON.
6. Pagination is required on listing endpoints where implemented.
7. PATCH is not supported.
8. DELETE marks entries as `DELETED` instead of hard-deleting them.

---

# Why This Design

- Separates entry listing from single-entry lookup.
- Embeds likes and comments for convenience.
- Enforces strong visibility rules.
- Supports federation through FQID-based routes.
- Ensures authors retain control over their own content.

---

All documentation above is aligned to the uploaded implementation and route definitions.
