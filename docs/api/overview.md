# Project Overview

## Introduction

This project is a **federated social blogging platform** built using **Django** and **Django REST Framework (DRF)**. It enables authors to create, manage, and share blog entries while supporting social features such as following other authors, commenting, liking posts, and visibility controls.

The system is designed with **federation in mind**, meaning it is structured to allow communication between multiple nodes (servers) in a distributed social network architecture.

---

## Core Features

### 1. Authors
- Authors represent registered users of the platform.
- Each author has a unique UUID (`serial`) and a fully-qualified ID (`fqid`) for federation.
- Authors can:
  - View and update their profile.
  - Follow other authors.
  - View incoming follow requests.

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

---

### 3. Social Features
- Authors can follow other authors.
- Follow requests must be approved.
- Friendship is determined through mutual relationships.
- Visibility rules enforce access restrictions based on relationships.

---

### 4. Visibility Model

Each entry has a visibility level:

| Visibility | Description |
|------------|-------------|
| `PUBLIC` | Accessible to all users |
| `FRIENDS` | Accessible only to the author and confirmed friends |
| `UNLISTED` | Accessible through specific listing rules (e.g., followers) |

The API strictly enforces these rules at the view level.

---

### 5. Pagination

Pagination is explicitly enforced for all listing endpoints.

- Required query parameters:
  - `page`
  - `size`
- No default pagination.
- Invalid pagination returns `400 Bad Request`.
- Paginated responses include metadata:
  - `page_number`
  - `size`
  - `count`

---

### 6. Authentication & Authorization

The system supports:

- HTTP Basic Authentication
- Session Authentication

Authorization rules include:

- Identity enforcement (users can only modify their own content).
- Proper distinction between:
  - `401 Unauthorized`
  - `403 Forbidden`
  - `404 Not Found`

---

### 7. Federation Support

The project includes an **Inbox endpoint** designed for federated object delivery.

Although currently a stub, it is structured to receive:

- Entries
- Follow requests
- Comments
- Likes

This prepares the platform for distributed node communication similar to ActivityPub-based systems.

---

## Architecture

The project follows a clean separation of concerns:

- **Models** – Represent database entities (Author, Entry, Comment, Like, Follow)
- **Serializers** – Define API data structure
- **Views (APIView-based)** – Enforce authentication, permissions, and visibility
- **Services** – Handle pagination and relationship logic
- **URLs** – Explicit endpoint routing

Pagination is implemented using Django’s `Paginator`.

Visibility checks and relationship logic are centralized in service/helper functions.

---

## Design Principles

- Explicit pagination (no silent defaults)
- Strict ownership enforcement
- Clear separation of authentication and authorization
- Embedded metadata for performance
- Federation-ready object structure
- Consistent error handling
- Defensive validation (early `400` responses)

---

## What Is Not Implemented

The system does not currently support:

- JWT or OAuth authentication
- Accept/reject follow request endpoints
- Fully implemented federation inbox
- Role-based access control
- Rate limiting
- Soft deletion
- Advanced moderation tools

---

## Intended Use Case

This project is designed as:

- A distributed social blogging backend
- A foundation for a federated social network
- A structured REST API with strict permission and pagination enforcement
- A clean educational example of DRF-based API design

---

## Summary

This platform provides:

- Author management
- Entry creation with visibility controls
- Social following system
- Comment and like system
- Strict pagination enforcement
- Basic authentication support
- Federation-ready architecture

The implementation emphasizes clarity, correctness, and security while remaining extensible for future distributed features.
