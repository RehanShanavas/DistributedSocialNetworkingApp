# Pagination

This document describes how pagination is implemented across the API.

Pagination is enforced explicitly in views and services and is **not optional** where required.

---

## Pagination Parameters

Paginated endpoints require the following query parameters:

| Parameter | Type | Description |
|--------|------|-------------|
| `page` | int | Page number (1-based) |
| `size` | int | Number of items per page |

Both parameters must be integers **greater than or equal to 1**.

---

## Paginated Endpoints

Pagination is required for:

- Listing authors
- Listing author entries
- Listing entry comments
- Listing author comments
- Listing entry likes

Missing or invalid pagination parameters result in:

```
400 Bad Request
```

---

## Paginated Response Structure

Paginated responses use a consistent metadata format.

### Common Fields

| Field | Description |
|----|-------------|
| `page_number` | Current page |
| `size` | Page size |
| `count` | Total number of items |

---

## Example Paginated Object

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

---

## Default Pagination Behavior

- Initial embedded comments and likes return **up to 5 items**
- Full pagination is handled via query parameters
- Pagination is implemented using Django's `Paginator`

---

## Error Handling

| Status | Reason |
|------|-------|
| 400 | Missing or invalid pagination |
| 404 | Target resource not found |