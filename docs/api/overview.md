# Project Overview

## Introduction

This project is a **federated social blogging platform** built using **Django** and **Django REST Framework (DRF)**. It enables authors to create, manage, and share blog entries while supporting social features such as following other authors, commenting, liking posts, image retrieval, and visibility controls.

The system is designed for **full federation**, meaning it actively communicates between multiple nodes (servers) in a distributed social network. Nodes can push and receive entries, follow requests, comments, and likes through a standardized Inbox API secured with HTTP Basic Authentication.

---

## Core Features

### 1. Authors
- Authors represent registered users of the platform.
- Each author has a local UUID used in URL paths and a fully-qualified ID (`fqid`) for federation.
- Authors can:
  - View their public profile
  - Update their own profile
  - Follow local and remote authors
  - View incoming follow requests
  - View who they are following

---

### 2. Entries (Posts)
- Authors can create blog entries.
- Entries support:
  - Title and description
  - Text or image content
  - Visibility levels (`PUBLIC`, `FRIENDS`, `UNLISTED`)
  - Likes
  - Comments
- Each entry includes embedded metadata for likes and comments.
- Entries can be retrieved by local UUID path or by FQID.
- Image entries can be retrieved through dedicated image endpoints.
- New, edited, and deleted entries are pushed to remote followers via their Inbox.

---

### 3. Social Features
- Authors can follow both local and remote authors.
- Follow requests are delivered to remote nodes via their Inbox endpoint.
- Friendship is determined through mutual accepted follow relationships.
- Visibility rules enforce access restrictions based on relationships.
- Authors can retrieve content they have liked through liked-history endpoints.

---

### 4. Visibility Model

Each entry has a visibility level:

| Visibility | Description |
|------------|-------------|
| `PUBLIC` | Accessible to all users |
| `FRIENDS` | Accessible only to the author and confirmed mutual followers |
| `UNLISTED` | Accessible through specific listing rules such as follower access or direct retrieval |
| `DELETED` | Soft-deleted state used internally to hide entries from normal retrieval |

The API strictly enforces these rules at the view level.

---

### 5. Pagination

Pagination is explicitly enforced for listing endpoints.

- Required query parameters:
  - `page`
  - `size`
- No default pagination for paginated endpoints
- Invalid pagination returns `400 Bad Request`
- Paginated responses include metadata such as:
  - `page_number`
  - `size`
  - `count`

Embedded likes and comments inside entry objects are limited summaries rather than full paginated result sets.

---

### 6. Authentication & Authorization

The system supports:

- HTTP Basic Authentication
- Session Authentication

Node-to-node authentication uses two separate credential stores:

- **RemoteNode** – credentials used when sending outgoing requests to a trusted remote node
- **InboxCredential** – credentials that an incoming remote node must present to deliver objects to your inbox

Authorization rules include:

- Identity enforcement (users can only modify their own content)
- Proper distinction between:
  - `401 Unauthorized`
  - `403 Forbidden`
  - `404 Not Found`

Some endpoints are public read endpoints, while others are strictly owner-protected or node-admin-restricted.

---

### 7. Federation

The project implements full federation between nodes:

- **Inbox endpoint** – receives entries, follow requests, comments, and likes from remote nodes
- **Entry delivery** – new, edited, and deleted entries are pushed to remote followers' inboxes
- **Image delivery** – image entries are pushed to remote nodes alongside other content
- **Remote following** – authors can follow remote authors; a Follow object is POSTed to the remote node's inbox
- **Remote follow acceptance** – remote follow requests are accepted through the Inbox and reflected locally
- **FQID-based routing** – all objects are identified by their full URL to prevent cross-node ID collisions
- **Ghost users** – remote content is stored locally with lightweight proxy user accounts

---

### 8. Node Management

Node administrators can manage federation trust through a web UI:

- **RemoteNode** – add, edit, enable, disable, or delete trusted remote nodes used for outgoing connections
- **InboxCredential** – manage per-team credentials that remote nodes must present to reach your inbox

All node management pages are restricted to Django staff members.

---

## Architecture

The project follows a clean separation of concerns:

- **Models** – Represent database entities (`Author`, `Entry`, `Comment`, `Like`, `Follow`, `RemoteNode`, `InboxCredential`)
- **Serializers** – Define API data structure
- **Views (APIView-based)** – Enforce authentication, permissions, and visibility
- **Services** – Handle pagination, relationship logic, outgoing HTTP requests, and deserialization of federated objects
- **URLs** – Explicit endpoint routing with both UUID-based local paths and greedy FQID-based paths

Pagination is implemented using Django's `Paginator`.

Visibility checks and relationship logic are centralized in service/helper functions.

---

## Design Principles

- Explicit pagination (no silent defaults)
- Strict ownership enforcement
- Clear separation of authentication and authorization
- Embedded metadata for performance
- Full federation with FQID-based object identity
- Consistent error handling
- Defensive validation (early `400` responses)
- Soft deletes for entries (marked `DELETED`, not removed from database)

---

## Intended Use Case

This project is designed as:

- A distributed social blogging backend
- A fully federated social network node
- A structured REST API with strict permission and pagination enforcement
- A clean educational example of DRF-based federated API design

---

## Summary

This platform provides:

- Author management
- Entry creation with visibility controls
- Soft deletion through `DELETED` visibility
- Social following system (local and remote)
- Comment and like system
- Image retrieval endpoints
- Author liked-history endpoints
- Strict pagination enforcement
- Basic and session authentication support
- Full federation through Inbox delivery
- HTTP Basic Auth for node-to-node trust
- Node management UI for admins

The implementation emphasizes clarity, correctness, and security while supporting a complete distributed node architecture.
