
# Pagination – Fully Augmented Documentation

This documentation is derived directly from:

- pagination.md :contentReference[oaicite:0]{index=0}  
- views.py :contentReference[oaicite:1]{index=1}  
- services.py :contentReference[oaicite:2]{index=2}  

All pagination rules, validation logic, error handling, and response structures strictly reflect the actual Django REST implementation.

---

# Overview

Pagination in this API:

- Is explicitly enforced.
- Is NOT optional where required.
- Uses query parameters `page` and `size`.
- Returns structured metadata in paginated responses.
- Uses Django's `Paginator` internally.
- Returns `400 Bad Request` for invalid or missing pagination parameters.

There are NO default page values automatically applied by the API.

---

# Pagination Query Parameters

All paginated endpoints require:

| Parameter | Type | Example | Required | Validation Rule | Purpose |
|------------|--------|-----------|------------|------------------|------------|
| page | integer | 1 | Yes | Must be ≥ 1 | Specifies which page to retrieve |
| size | integer | 5 | Yes | Must be ≥ 1 | Number of items per page |

If:
- page is missing → 400
- size is missing → 400
- page < 1 → 400
- size < 1 → 400
- page not integer → 400
- size not integer → 400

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
| Paginated likes endpoints (internal service support) | Entry likes |

If pagination parameters are missing → 400 Bad Request.

---

# Paginated Response Structure

Paginated responses use a consistent metadata structure.

## Common Metadata Fields

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| page_number | integer | 1 | Current page number |
| size | integer | 5 | Number of items returned |
| count | integer | 12 | Total number of items across all pages |

---

# Example: Paginated Comments Response

```json
{
  "type": "comments",
  "comments": [],
  "entry_id": "http://localhost:8000/api/entries/123",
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
| comments | array | [] | Page subset of comment objects |
| entry_id | string | Entry FQID | Resource owner |
| id | string | URL | Resource URL |
| page_number | integer | 1 | Current page |
| size | integer | 5 | Page size |
| count | integer | 12 | Total items |

---

# Embedded Default Pagination Behavior

Important distinction:

Embedded comments and likes inside Entry responses:

- Return only the 5 most recent items.
- Include metadata.
- Do NOT require query parameters.
- Use size = min(total, 5).
- page_number always defaults to 1.

Full pagination requires calling the dedicated paginated endpoints.

---

# How Pagination Is Implemented

Internally:

- Uses Django `Paginator`.
- Wrapped in service functions.
- If page out of range → returns None → translated to 404 or 400 depending on context.
- Errors handled explicitly in views.

Internal helper functions include:

- make_paginated_comments :contentReference[oaicite:3]{index=3}  
- make_paginated_likes :contentReference[oaicite:4]{index=4}  
- paginated_author_comments :contentReference[oaicite:5]{index=5}  

---

# Why Pagination Is Mandatory

Pagination is mandatory to:

- Prevent unbounded database queries.
- Ensure predictable response size.
- Avoid performance issues.
- Enforce consistent API structure.
- Simplify federation and caching.

---

# When NOT to Use Pagination

Pagination is NOT used:

- When retrieving a single object.
- For following lists.
- For follow requests.
- For single entry retrieval.
- For single author retrieval.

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
6. Defensive programming (returns 400 early on validation errors).

---

# Summary

Pagination in this API:

- Is strictly enforced.
- Requires page and size.
- Uses Django Paginator.
- Returns metadata consistently.
- Defaults embedded lists to 5 items.
- Returns 400 for invalid input.
- Returns 404 if resource does not exist.

This documentation fully covers:

- When to use pagination
- How to use it
- Why it exists
- Why it is mandatory
- Parameter validation rules
- Response metadata structure
- Error behavior
- Implementation details

All strictly aligned with the codebase.
