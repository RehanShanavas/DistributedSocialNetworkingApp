# Authors API – Fully Augmented Documentation

This documentation is derived directly from:

- authors.md :contentReference[oaicite:0]{index=0}  
- serializers.py :contentReference[oaicite:1]{index=1}  
- urls.py :contentReference[oaicite:2]{index=2}  
- views.py :contentReference[oaicite:3]{index=3}  
- services.py :contentReference[oaicite:4]{index=4}  

All behavior, authentication rules, pagination logic, visibility rules, and serializers are based strictly on the implementation.

---

# Author Object Specification

Returned by `AuthorSerializer`.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string (constant) | "author" | Identifies the object type. Always `"author"`. |
| fqid | string (URL) | "http://localhost:8000/api/authors/123" | Fully qualified ID used for federation and remote referencing. |
| serial | UUID | "550e8400-e29b-41d4-a716-446655440000" | Local unique identifier for the author. Used in URL paths. |
| user | integer | 3 | Django User ID associated with this author. Internal mapping to authentication system. |
| github | string \| null | "https://github.com/alice" | Optional GitHub profile URL. |
| profile_image | string \| null | "https://example.com/image.png" | Optional profile image URL. |
| description | string \| null | "CS student" | Author bio/description. |
| display_name | string | "Alice" | Public display name shown on posts and comments. |

---

# 1. GET All Authors (Paginated)

Endpoint:
GET /api/authors/?page=<page>&size=<size>

Authentication:
Required (HTTP Basic)

## When to Use

Use this endpoint when:
- An admin or authenticated system wants to list all local authors.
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

## Pagination Behavior

- page and size are mandatory.
- If missing or invalid → 400 Bad Request.
- Uses Django Paginator internally.
- No metadata returned (only list).

## Error Codes

| Status | Meaning |
|--------|----------|
| 400 | Invalid or missing pagination |
| 401 | Authentication required |

---

# 2. GET Single Author

Endpoint:
GET /api/authors/{author_serial}/

Authentication:
Optional (read-only allowed)

## When to Use

Use when:
- Viewing a profile.
- Rendering author card.
- Resolving author references.

## How to Use

Path Parameter:

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| author_serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Identifies author |

Example Response:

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

## Why This Endpoint Exists

- Allows public profile viewing.
- Supports federation lookup.
- Separates listing from single lookup for clarity.

## Errors

| Status | Meaning |
|--------|----------|
| 404 | Author not found |

---

# 3. PUT Update Author Profile

Endpoint:
PUT /api/authors/{author_serial}/

Authentication:
Required  
Must be the same user as the author.

## When to Use

Use when:
- Updating profile information.
- Editing bio, GitHub link, image, display name.

Do NOT use for:
- Partial updates (PATCH not implemented).
- Updating another author.

## Request Body Specification

| Field | Type | Example | Required | Purpose |
|--------|--------|-----------|------------|------------|
| display_name | string | "New Name" | Yes | Updates public name |
| github | string \| null | "https://github.com/new" | Optional | Updates GitHub |
| profile_image | string \| null | "https://example.com/image.png" | Optional | Updates image |
| description | string \| null | "Updated bio" | Optional | Updates bio |

Example:

```json
{
  "display_name": "New Name",
  "github": "https://github.com/new",
  "profile_image": "https://example.com/image.png",
  "description": "Updated bio"
}
```

## Response

200 OK (empty body)

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Author not found |
| 400 | Invalid request body |

---

# 4. GET Following List

Endpoint:
GET /api/authors/{serial}/following

Authentication:
Required  
Must be the same author.

## When to Use

Use when:
- Showing who an author follows.
- Rendering social graph.
- Building follower/following UI.

## How It Works

Internally uses:
get_followings(author) :contentReference[oaicite:5]{index=5}

Returns serialized authors.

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

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Author not found |

---

# 5. GET Follow Requests

Endpoint:
GET /api/authors/{serial}/follow_requests

Authentication:
Required  
Must be the same author.

## When to Use

Use when:
- Building follow approval UI.
- Checking pending follow requests.

## Behavior

Internally calls:
get_follow_requests(author) :contentReference[oaicite:6]{index=6}

Returns serialized author list.

## Example Response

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

## Errors

| Status | Meaning |
|--------|----------|
| 403 | Not the author |
| 404 | Author not found |

---

# Interesting Implementation Details

1. Pagination must be explicitly provided — no defaults.
2. PUT does not return updated object — only status.
3. Author ownership is strictly enforced via author.user == request.user.
4. Authentication uses BasicAuthentication and SessionAuthentication.
5. Author listing returns raw list (no wrapper object).
6. No PATCH support.
7. No DELETE support for authors.
8. Follow APIs require strict identity match (no admin override).

---

# Summary

This Authors API:

- Enforces strict identity ownership for modifications.
- Uses mandatory pagination.
- Supports public profile viewing.
- Implements social graph via following and follow requests.
- Serializes authors consistently via AuthorSerializer.
- Has clear separation between listing, single view, and social endpoints.

All documentation above directly matches the implementation.
