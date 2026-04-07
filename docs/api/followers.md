# Followers & Following API – Fully Augmented Documentation

# Follow Object Specification

Serialized via `FollowSerializer`.

The Follow object is used internally and when POSTing follow events to remote inboxes.

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string (constant) | "follow" | Identifies object type. |
| actor | Author object | {Author JSON} | The author initiating the follow. |
| object | Author object | {Author JSON} | The author being followed. |
| state | string | "ACCEPTED" | Follow status (`PENDING`, `ACCEPTED`, `REJECTED`). Sent to remote inboxes. |

Important:
- The following and follow_requests endpoints return Author objects, not raw Follow objects.
- Follow relationships are resolved internally using service functions.
- Remote follow events use the FollowSerializer shape when delivered via inbox.

---

# 1. GET Following List

Endpoint:
GET /api/authors/{serial}/following

Authentication:
Required
Supports:
- HTTP Basic Authentication
- Session Authentication

Permission:
Must be authenticated as the author identified by `{serial}`.

---

## When to Use

Use this endpoint when:
- Building a "Following" page.
- Displaying the social graph.
- Rendering the list of authors this author follows (local and remote).
- Checking follow relationships client-side.

Do NOT use this endpoint:
- To retrieve followers.
- To approve follow requests.
- To check whether a single follow exists.
- To manage following of a specific author (use FollowingRemoteAPI).

---

## How to Use

Path Parameter:

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Identifies the author whose following list is requested |

Example Request:

GET /api/authors/550e8400-e29b-41d4-a716-446655440000/following

---

## Response Structure

Returns a JSON array of Author objects.

Each object includes:

| Field | Type | Example | Purpose |
|--------|--------|-----------|------------|
| type | string | "author" | Object type identifier |
| fqid | string | "http://localhost:8000/api/authors/456" | Fully qualified ID |
| github | string \| null | null | GitHub URL |
| profileImage | string \| null | null | Profile image URL |
| description | string \| null | "" | Author bio |
| displayName | string | "Bob" | Public display name |
| host | string | "http://localhost:8000/" | Host portion of the author's FQID |
| web | string | "http://localhost:8000/authors/456" | Browser-friendly profile URL |

Example Response:

```json
[
  {
    "type": "author",
    "fqid": "http://localhost:8000/api/authors/456",
    "github": null,
    "profileImage": null,
    "description": "",
    "displayName": "Bob",
    "host": "http://localhost:8000/",
    "web": "http://localhost:8000/authors/456"
  }
]
```

Remote authors are included in this list alongside local ones.

---

## Why This Endpoint Exists

- Allows authors to manage and visualize their full social graph.
- Enables client-side filtering of entries.
- Supports friend logic through mutual follow relationships.

---

## Error Handling

| Status | Meaning |
|--------|----------|
| 401 | Authentication required |
| 403 | Authenticated user does not match `{serial}` |
| 404 | Author does not exist |

---

## Implementation Notes

- Strict identity enforcement: you cannot view another author's following list.
- No pagination is implemented.
- Includes both local and remote authors who are followed with ACCEPTED status.
- Ordering depends on database retrieval behavior.

---

# 2. GET Follow Requests

Endpoint:
GET /api/authors/{serial}/follow_requests

Authentication:
Required
Supports:
- HTTP Basic Authentication
- Session Authentication

Permission:
Must be authenticated as the author identified by `{serial}`.

---

## When to Use

Use when:
- Building a pending follow requests UI.
- Allowing authors to review incoming follow requests.
- Implementing a controlled follow approval workflow.

Do NOT use:
- To automatically accept requests.
- To retrieve outgoing requests.
- To approve or reject requests directly (use FollowersAPI).

---

## How to Use

Path Parameter:

| Parameter | Type | Example | Purpose |
|------------|--------|-----------|------------|
| serial | UUID | 550e8400-e29b-41d4-a716-446655440000 | Author whose incoming requests are retrieved |

Example Request:

GET /api/authors/550e8400-e29b-41d4-a716-446655440000/follow_requests

---

## Response Structure

Returns a JSON array of Author objects representing users who requested to follow (status PENDING).

Example Response:

```json
[
  {
    "type": "author",
    "fqid": "http://localhost:8000/api/authors/789",
    "github": null,
    "profileImage": null,
    "description": "",
    "displayName": "Charlie",
    "host": "http://localhost:8000/",
    "web": "http://localhost:8000/authors/789"
  }
]
```

Remote follow requests (from remote authors) are included here.

---

## Why This Endpoint Exists

- Supports controlled follow approval.
- Separates pending requests from confirmed follows.
- Fits a privacy-aware social network design.

---

## Error Handling

| Status | Meaning |
|--------|----------|
| 401 | Authentication required |
| 403 | Authenticated user does not match `{serial}` |
| 404 | Author not found |

---

# 3. GET Entries Liked by Author

Endpoint:
GET /api/authors/{author_serial}/liked

Authentication:
Required
Uses HTTP Basic Authentication.

---

## When to Use

Use this endpoint when:
- Building an author's interaction history.
- Displaying content liked by an author.
- Aggregating engagement actions by one author.

Do NOT use this endpoint:
- To retrieve likes for a single entry.
- To retrieve likes for a single comment.

---

## How It Works

This endpoint aggregates:
- Likes on entries
- Likes on comments

The returned collection is wrapped in a general likes serializer.

---

## Response Structure

```json
{
  "type": "likes",
  "src": [
    { "type": "like", "author": { ... }, "fqid": "...", "published": "...", "object": "..." }
  ],
  "web": "NA",
  "id": "http://localhost:8000/api/authors/.../liked",
  "page_number": 1,
  "size": 5,
  "count": 12
}
```

---

## Important Implementation Notes

- The route itself does not accept pagination query parameters.
- The current implementation uses the default serializer behavior with page 1 and size 5.
- Only Basic Authentication is configured on this local UUID endpoint.

---

## Errors

| Status | Meaning |
|--------|----------|
| 401 | Authentication required |
| 404 | Author not found |
| 400 | Unable to serialize liked objects |

---

# 4. GET Entries Liked by Author by FQID

Endpoint:
GET /api/authors/{fqid}/liked

Authentication:
Required
Supports:
- HTTP Basic Authentication
- Session Authentication

---

## When to Use

Use when:
- Resolving liked content for an author using their FQID.
- Supporting federated or globally-addressable author lookups.

## Special Handling

The implementation normalizes:

```text
127.0.0.1 → localhost
```

## Response Structure

Same general likes wrapper as the local UUID endpoint.

## Errors

| Status | Meaning |
|--------|----------|
| 404 | Author not found |
| 400 | Unable to serialize liked objects |

---

# Authentication & Permission Summary

| Endpoint | Authentication | Must Match Author | Pagination |
|------------|---------------|------------------|-------------|
| GET following | Required | Yes | No |
| GET follow_requests | Required | Yes | No |
| GET liked by local author UUID | Required | No additional ownership check in view | No |
| GET liked by author FQID | Required | No additional ownership check in view | No |
| GET/PUT/DELETE following/{fqid} | Required | Yes (PUT/DELETE) | No |
| GET/PUT/DELETE followers/{fqid} | Required | Yes (PUT/DELETE) | No |

---

# Federation Behavior for Follow Relationships

When a local author follows a remote author:

1. A `Follow` record is created locally with status `PENDING`.
2. A serialized Follow object is POSTed to the remote author's inbox.
3. After successful delivery, the status is updated to `ACCEPTED`.
4. `RemoteNode` credentials are used for the outgoing request.

When a remote author follows a local author:

1. The remote node POSTs a Follow object to the local inbox.
2. The InboxAPI creates a local `Follow` record with status `PENDING`.
3. The local author reviews their follow requests and accepts via `FollowersAPI.put()`.
4. A Follow notification (with `state: "ACCEPTED"`) is POSTed back to the remote node's inbox.

When a local author unfollows a remote author:

1. The `Follow` record is deleted locally.
2. A rejection notification is POSTed to the remote author's inbox.
3. `RemoteNode` credentials are used for the outgoing request.

---

# Design Rationale

1. Strict identity control protects private relationship data.
2. Follow graph data is private by default.
3. Separation between following and follow requests improves clarity.
4. Returning Author objects keeps the API simple.
5. The liked-content endpoints provide a lightweight aggregated activity view.
6. Remote follow delivery ensures cross-node consistency.

---

# Summary

These endpoints:
- Enforce identity-based access for following and follow request retrieval.
- Provide social graph retrieval for both local and remote authors.
- Separate confirmed follows from pending requests.
- Return serialized Author objects for relationship endpoints.
- Provide aggregated liked-object retrieval for authors.
- Support federation by delivering Follow objects to remote inboxes.
- Maintain two-way notification for follow acceptance and rejection.

All documentation above is aligned to the uploaded implementation and route definitions.
