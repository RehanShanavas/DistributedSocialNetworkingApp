
# Pagination – Fully Augmented Documentation

# Overview

Pagination in this API:

- Is explicitly enforced.
- Is NOT optional where required.
- Uses query parameters `page` and `size`.
- Returns structured metadata in paginated responses.
- Uses Django's `Paginator` internally.
- Returns `400 Bad Request` for invalid or missing pagination parameters.

There are NO default page values automatically applied by paginated endpoints.

---

# Pagination Query Parameters

All paginated endpoints require:

| Parameter | Type | Example | Required | Validation Rule | Purpose |
|------------|--------|-----------|------------|------------------|------------|
| page | integer | 1 | Yes | Must be ≥ 1 | Specifies which page to retrieve |
| size | integer | 5 | Yes | Must be ≥ 1 | Number of items per page |

If:
- `page` is missing → `400`
- `size` is missing → `400`
- `page < 1` → `400`
- `size < 1` → `400`
- `page` is not an integer → `400`
- `size` is not an integer → `400`

---

# When Pagination Is Required

Pagination is required for the following endpoints:

| Endpoint | Resource |
|------------|----------|
| GET /api/authors/ | Author list |
| GET /api/authors/{serial}/entries/ | Author entries |
| GET /api/authors/{author_serial}/entries/{entry_serial}/comments | Entry comments |
| GET /api/entries/{fqid}/comments | Entry comments via FQID |
| GET /api/authors/{author_serial}/commented | Author comments |
| GET /api/authors/{author_serial}/liked | Likes made by an author |
| GET /api/authors/{fqid}/liked | Likes made by an author via FQID |
| Dedicated entry/comment likes endpoints | Likes on entries or comments |

If pagination parameters are missing → `400 Bad Request`.

---

# Paginated Response Structure

Paginated responses use a consistent metadata structure.

## Common Metadata Fields

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| page_number | integer | 1 | Current page number |
| size | integer | 5 | Number of items returned |
| count | integer | 12 | Total number of items across all pages |

Depending on the serializer, the collection payload is usually stored in:

- `src` for comments and likes wrappers
- `src` for paginated entry wrappers in this codebase

---

# Example: Paginated Comments Response

```json
{
  "type": "comments",
  "src": [],
  "web": "http://localhost:8000/entries/123",
  "id": "http://localhost:8000/api/entries/123/comments",
  "page_number": 1,
  "size": 5,
  "count": 12
}
```

## Field Breakdown

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "comments" | Identifies paginated object type |
| src | array | [] | Page subset of comment objects |
| web | string | Web URL | Web-facing resource URL |
| id | string | API URL | Resource API URL |
| page_number | integer | 1 | Current page |
| size | integer | 5 | Page size |
| count | integer | 12 | Total items |

---

# Example: Paginated Likes Response

```json
{
  "type": "likes",
  "src": [],
  "web": "http://localhost:8000/entries/123",
  "id": "http://localhost:8000/api/entries/123/likes",
  "page_number": 1,
  "size": 5,
  "count": 12
}
```

Important:
- The likes wrappers use `src`, not `likes`, in the serializer-backed paginated form.
- The comments wrappers use `src`, not `comments`, in the serializer-backed paginated form.

---

# Embedded Default Pagination Behavior

Important distinction:

Embedded comments and likes inside Entry responses:

- Return only the 5 most recent items.
- Include metadata.
- Do NOT require query parameters.
- Use `size = min(total, 5)`.
- `page_number` defaults to `1`.

Full pagination requires calling the dedicated paginated endpoints.

---

# How Pagination Is Implemented

Internally:

- Uses Django `Paginator`
- Wrapped in service functions
- If page is out of range, serializer helpers may return `None`
- Views then translate that into the appropriate response

Internal helper functions include:

- `make_paginated_comments`
- `make_paginated_likes`
- `make_paginated_comment_likes`
- `make_paginated_general_likes`
- `paginated_author_comments`

---

# Why Pagination Is Mandatory

Pagination is mandatory to:

- Prevent unbounded database queries
- Ensure predictable response size
- Avoid performance issues
- Enforce consistent API structure
- Simplify federation and caching

---

# When NOT to Use Pagination

Pagination is NOT used:

- When retrieving a single object
- For following lists
- For follow requests
- For single entry retrieval
- For single author retrieval

---

# Error Handling

| Scenario | Response |
|------------|----------|
| Missing page parameter | 400 Bad Request |
| Missing size parameter | 400 Bad Request |
| Non-integer page | 400 Bad Request |
| Non-integer size | 400 Bad Request |
| page < 1 | 400 Bad Request |
| size < 1 | 400 Bad Request |
| Target resource does not exist | 404 Not Found |

---

# Example Error Response

Missing parameters:

Request:
GET /api/authors/

Response:
400 Bad Request

---

# Design Characteristics

1. Explicit pagination — no silent defaults.
2. Strict validation.
3. Consistent metadata format.
4. Embedded limited pagination (5 items).
5. Clean separation between embedded summaries and full lists.
6. Defensive programming with early validation failures.

---

# Summary

Pagination in this API:

- Is strictly enforced where required.
- Requires `page` and `size`.
- Uses Django `Paginator`.
- Returns metadata consistently.
- Defaults embedded lists to 5 items.
- Returns `400` for invalid input.
- Returns `404` if the target resource does not exist.

This documentation fully covers:

- When to use pagination
- How to use it
- Why it exists
- Why it is mandatory
- Parameter validation rules
- Response metadata structure
- Error behavior
- Implementation details

All aligned with the codebase and serializer-backed response wrappers.
