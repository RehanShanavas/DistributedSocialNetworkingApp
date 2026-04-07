# Authors API – Fully Augmented Documentation

# Author Object Specification

Returned by `AuthorSerializer`.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string (constant) | "author" | Identifies the object type. Always `"author"`. |
| web | string (URL) | "http://localhost:8000/authors/123" | Web-facing URL for the author. Derived from the API FQID by removing `api/`. |
| host | string (URL) | "http://localhost:8000/" | Host portion of the author's FQID. Useful for federation. |
| fqid | string (URL) | "http://localhost:8000/api/authors/123" | Fully qualified API ID used for federation and remote referencing. |
| github | string \| null | "https://github.com/alice" | Optional GitHub profile URL. |
| profileImage | string \| null | "https://example.com/image.png" | Optional profile image URL. |
| description | string \| null | "CS student" | Author bio/description. |
| displayName | string | "Alice" | Public display name shown on posts and comments. |

Important:
- The serializer does NOT expose the local `serial` field.
- The serializer does NOT expose the internal Django `user` id.
- URL paths may still use UUID author serials even though the serialized object does not include them.

---

# 1. GET All Authors (Paginated)

Endpoint:
GET /api/authors/?page=<page>&size=<size>

Authentication:
Required (HTTP Basic)

## When to Use

Use this endpoint when:
- An authenticated system wants to list all local authors.
- Building discovery features.
- Implementing federation synchronization.

Do NOT use this endpoint for:
- Getting a single author.
- Fetching author entries.

## How to Use

Query Parameters:

| Parameter | Type | Required | Example | Purpose |
|------------|--------|-----------|-----------|------------|
| page | integer ≥ 1 | Yes | 1 | Page number to retrieve |
| size | integer ≥ 1 | Yes | 10 | Number of authors per page |

Example Request:

GET /api/authors/?page=1&size=5

Example Response:

```json
[
  {
    "type": "author",
    "web": "http://localhost:8000/authors/123",
    "host": "http://localhost:8000/",
    "fqid": "http://localhost:8000/api/authors/123",
    "github": "https://github.com/example",
    "profileImage": null,
    "description": "CS student",
    "displayName": "Alice"
  }
]
```

## Pagination Behavior

- `page` and `size` are mandatory.
- If missing or invalid → `400 Bad Request`.
- Uses Django `Paginator` internally.
- No metadata returned (only list).

## Error Codes

| Status | Meaning |
|--------|----------|
| 400 | Invalid or missing pagination |
| 401 | Authentication required |

---

# 2. GET Single Author (Local)

Endpoint:
GET /api/authors/{author_serial}/

Authentication:
Optional (read-only allowed)

## When to Use

Use when:
- Viewing a profile.
- Rendering an author card.
- Resolving author references.

## How to Use

Path Parameter:

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| author_serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Identifies the local author |

Example Response:

```json
{
  "type": "author",
  "web": "http://localhost:8000/authors/123",
  "host": "http://localhost:8000/",
  "fqid": "http://localhost:8000/api/authors/123",
  "github": "https://github.com/example",
  "profileImage": null,
  "description": "CS student",
  "displayName": "Alice"
}
```

## Why This Endpoint Exists

- Allows public profile viewing.
- Supports federation lookup.
- Separates listing from single lookup for clarity.

## Errors

| Status | Meaning |
|--------|----------|
| 404 | Author not found |

---

# 3. GET Single Author by FQID

Endpoint:
GET /api/authors/{fqid}

Authentication:
Required (HTTP Basic)

## When to Use

Use when:
- Resolving an author using their globally unique FQID.
- Performing cross-node author lookup.
- A remote node needs to verify an author's identity by full URL.

Do NOT use:
- To retrieve a local author by short UUID (use endpoint 2).

## Special Handling

The implementation normalizes hostnames in FQIDs.

Example:

```text
127.0.0.1 → localhost
```

## Example Response

```json
{
  "type": "author",
  "web": "http://localhost:8000/authors/123",
  "host": "http://localhost:8000/",
  "fqid": "http://localhost:8000/api/authors/123",
  "github": null,
  "profileImage": null,
  "description": "",
  "displayName": "Alice"
}
```

## Errors

| Status | Meaning |
|--------|----------|
| 401 | Authentication required |
| 404 | Author not found |

---

# 4. PUT Update Author Profile

Endpoint:
PUT /api/authors/{author_serial}/

Authentication:
Required
Must be the same user as the author.

## When to Use

Use when:
- Updating profile information.
- Editing bio, GitHub link, image, or display name.

Do NOT use for:
- Updating another author.
- Assuming all fields must be provided.

## Request Body Specification

Accepted request keys are:

| Field | Type | Example | Required | Purpose |
|--------|--------|-----------|------------|------------|
| displayName | string | "New Name" | Optional | Updates public name |
| github | string \| null | "https://github.com/new" | Optional | Updates GitHub |
| profileImage | string \| null | "https://example.com/image.png" | Optional | Updates image |
| description | string \| null | "Updated bio" | Optional | Updates bio |

Important:
- Only supplied fields are updated.
- Omitted fields are left unchanged.
- `PATCH` is not implemented, but `PUT` behaves like a partial update in practice.

Example:

```json
{
  "displayName": "New Name",
  "github": "https://github.com/new",
  "profileImage": "https://example.com/image.png",
  "description": "Updated bio"
}
```

## Response

200 OK (empty body)

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Authenticated user does not own this author |
| 404 | Author not found |
| 400 | Invalid request body or save failure |

---

# 5. GET Following List

Endpoint:
GET /api/authors/{serial}/following

Authentication:
Required
Must be the same author.

## When to Use

Use when:
- Showing who an author follows.
- Rendering social graph features.
- Building following UI.

## How It Works

Internally uses accepted follow relationships for the given author.

Returns a JSON array of serialized Author objects.

Example Response:

```json
[
  {
    "type": "author",
    "web": "http://localhost:8000/authors/456",
    "host": "http://localhost:8000/",
    "fqid": "http://localhost:8000/api/authors/456",
    "github": null,
    "profileImage": null,
    "description": "",
    "displayName": "Bob"
  }
]
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Authenticated user does not match `{serial}` |
| 404 | Author not found |
| 401 | Authentication required |

---

# 6. GET Follow Requests

Endpoint:
GET /api/authors/{serial}/follow_requests

Authentication:
Required
Must be the same author.

## When to Use

Use when:
- Building a follow approval UI.
- Checking pending follow requests.

## Behavior

Returns a JSON array of Author objects representing pending follow request senders.

Example Response:

```json
[
  {
    "type": "author",
    "web": "http://localhost:8000/authors/789",
    "host": "http://localhost:8000/",
    "fqid": "http://localhost:8000/api/authors/789",
    "github": null,
    "profileImage": null,
    "description": "",
    "displayName": "Charlie"
  }
]
```

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Authenticated user does not match `{serial}` |
| 404 | Author not found |
| 401 | Authentication required |

---

# 7. GET / PUT / DELETE Following Relationship (Remote-aware)

Endpoint:
GET /api/authors/{author_serial}/following/{foreign_fqid}
PUT /api/authors/{author_serial}/following/{foreign_fqid}
DELETE /api/authors/{author_serial}/following/{foreign_fqid}

Authentication:
Required (Basic or Session)
PUT and DELETE require the authenticated user to own `author_serial`.

## When to Use

Use when:
- Checking whether a local author follows another author (GET).
- Sending a follow request to a local or remote author (PUT).
- Unfollowing a local or remote author (DELETE).

## Path Parameters

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| author_serial | UUID | 550e... | The local author initiating the follow |
| foreign_fqid | string (URL-encoded FQID) | http%3A%2F%2F... | The author being followed (local or remote) |

---

## GET – Check Follow Status

Returns `200` if `author_serial` follows `foreign_fqid` (follow is ACCEPTED).
Returns `404` if no accepted follow relationship exists.

---

## PUT – Send Follow Request

1. Creates a local `Follow` record with status `PENDING`.
2. If the target author is remote (`is_remote=True`):
   - Serializes a Follow object.
   - POSTs it to the remote author's inbox URL.
   - Uses `RemoteNode` credentials for the outgoing request.
   - On successful delivery, marks the follow as `ACCEPTED`.
3. If the target is local, the follow stays `PENDING` until the target author approves.

## DELETE – Unfollow

1. Deletes the local `Follow` record.
2. If the target author is remote:
   - POSTs a rejection notification to the remote author's inbox.
   - Uses `RemoteNode` credentials for the outgoing request.

## Errors

| Status | Meaning |
|--------|----------|
| 200 | Follow exists (GET) |
| 404 | Follow does not exist (GET) |
| 403 | Authenticated user does not own `author_serial` (PUT/DELETE) |
| 404 | Author not found (PUT/DELETE) |
| 401 | Authentication required |

---

# 8. GET / PUT / DELETE Followers Relationship (Remote-aware)

Endpoint:
GET /api/authors/{author_serial}/followers/{foreign_fqid}
PUT /api/authors/{author_serial}/followers/{foreign_fqid}
DELETE /api/authors/{author_serial}/followers/{foreign_fqid}

Authentication:
Required (Basic or Session)
PUT and DELETE require the authenticated user to own `author_serial`.

## When to Use

Use when:
- Checking whether a remote or local author is following this author (GET).
- Accepting a follow request from a remote or local author (PUT).
- Removing or rejecting a follower (DELETE).

## GET – Check Follower Status

Returns `200` if `foreign_fqid` follows `author_serial` (any status).
Returns `404` if no follow relationship exists.

## PUT – Accept Follow Request

1. Finds the pending `Follow` from `foreign_fqid` to `author_serial`.
2. Sets the follow status to `ACCEPTED`.
3. If the follower is remote, POSTs the updated Follow (with `state: "ACCEPTED"`) back to their inbox.

## DELETE – Remove or Reject Follower

1. If the follow is `PENDING`, sets status to `REJECTED`.
2. If the follow is `ACCEPTED`, deletes it.
3. If the follower is remote, POSTs the rejection/removal notification to their inbox.

## Errors

| Status | Meaning |
|--------|----------|
| 200 | Follower relationship exists (GET) |
| 404 | Follower relationship does not exist (GET) |
| 403 | Authenticated user does not own `author_serial` (PUT/DELETE) |
| 404 | Author not found (PUT/DELETE) |
| 401 | Authentication required |

---

# Summary

The Authors API provides:

- Paginated author discovery
- Public single-author retrieval (local UUID)
- Federated single-author retrieval (FQID)
- Owner-only profile updates
- Owner-only following list access
- Owner-only follow request access
- Remote-aware following management (GET, PUT, DELETE)
- Remote-aware follower management (GET, PUT, DELETE)

All responses use the serializer shape:

- `type`
- `web`
- `host`
- `fqid`
- `github`
- `profileImage`
- `description`
- `displayName`

This documentation is aligned with the codebase and serializer output used by the API.
