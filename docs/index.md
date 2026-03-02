
# Sprint 1 – User Stories Coverage

## Overview

Sprint 1 focused on building the **core foundation of the social blogging platform**.  
The goal of this sprint was to implement:

- Author identity management
- Entry creation and editing
- Social following and friendship logic
- Comments and likes
- Stream-based reading
- Visibility enforcement
- Basic node administration functionality
- RESTful API foundation

The following user stories were completed in Sprint 1.

---

## Identity

As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working.  
Note: This includes API links and web frontend links.  
Note: This doesn't include authors/entries that are deleted.  

As a node admin, I want to host multiple authors on my node, so I can have a friendly online community.  

As an author, I want a public page with my profile information, so that I can link people to it.  

As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me.  

As an author, I want to be able to edit my profile: name, description, picture, and GitHub.  

As an author, I want to be able to use my web browser to manage my profile, so I don't have to use a clunky API.  

---

## Posting

As an author, I want to make entries, so I can share my thoughts and pictures with other local authors.  

As an author, I want to edit my entries locally, so that I'm not stuck with a typo on a popular entry.  
That is, authors should not have to delete and re-create an entry to change the content.  

As an author, entries I make can be in CommonMark, so I can give my entries some basic formatting.  

As an author, entries I make can be in simple plain text, because I don't always want all the formatting features of CommonMark.  

As an author, entries I create can be images, so that I can share pictures and drawings.  

As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries.  

As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.  

As an author, I want to be able to use my web-browser to manage/author my entries, so I don't have to use a clunky API.  
We don't want authors to have to use some interface like django-rest-framework or Swagger.  

As an author, other authors cannot modify my entries, so that I don't get impersonated.  

---

## Following / Friends

As an author, I want to follow local authors, so that I can see their entries.  

As an author, I want to be able to approve or deny other authors following me, so that I don't get followed by people I don't like.  

As an author, I want to know if I have "follow requests," so I can approve them.  

As an author, I want to unfollow authors I am following, so that I don't have to see their entries anymore.  

As an author, if I am following another author, and they are following me (only after both follow requests are approved), I want us to be considered friends, so that they can see my friends-only entries.  

As an author, I want to unfriend other authors by unfollowing them, so that they can no longer see my friends-only entries.  

As an author, my node will know about my followers, who I am following, and my friends, so that I don't have to keep track of it myself.  

---

## Comments / Likes

As an author, I want to comment on entries that I can access, so I can make a witty reply.  

As an author, I want to like entries that I can access, so I can show my appreciation.  

As an author, I want to like comments that I can access, so I can show my appreciation.  

As an author, when someone sends me a public entry I want to see the likes, so I can tell if it's good or not.  

As an author, comments on my friends-only entries are visible only to my friends and the comment's author.  

---

## Reading

As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages.  

- As an author, I want my stream page to show me all the public entries my node knows about, so I can find new people to follow.  
- As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow.  
- As an author, I want my stream page to show me the most recent version of an entry if it has been edited.  
- As an author, I want my stream page to not show me entries that have been deleted.  

As an author, I want my "stream" page to be sorted with the most recent entries first.  

---

## Visibility

As an author, I want to be able to make my entries "public", so that everyone can see them.  

As an author, I want to be able to make my entries "unlisted," so that my followers see them, and anyone with the link can also see them.  

As an author, I want to be able to make my entries "friends-only," so that I don't have to worry about people I don't know seeing them.  

As an author, I want my friends to see my friends-only, unlisted, and public entries in their stream.  

As an author, I want anyone following me to see my unlisted and public entries in their stream.  

As an author, I want everyone to see my public entries in their stream.  

As an author, I want everyone to be able to see my public and unlisted entries, if they have a link to it.  

As an author, I don't anyone who isn't a friend to be able to see my friends-only entries and images, so I can feel safe about writing.  

As an author, I don't want anyone except the node admin to see my deleted entries.  

---

## Sharing

As an author, I should be able to browse the public entries of everyone, so that I can see what's going on beyond authors I follow.  

---

## Node Management

As a node admin, images can be hosted on my node, so that my users can use them in their CommonMark entries.  

As a node admin, I want to be able to add, modify, and delete authors, to fix problems or remove unwanted users.  

As a node admin, I want to be able to allow users to sign-up but require my approval to complete sign-up and use my node, so that I can prevent unwanted users and spambots.  

As a node admin, I don't want arrays to be stored in database fields, so that my node won't get slower over time.  

As a node admin, I want deleted entries stay in the database and only be removed from the UI and API, so I can see what was deleted.  

As a node admin, I want a RESTful interface for most operations, so that I can connect to other nodes and allow my users to use alternate clients other than the web frontend. (not fully finished, but some of the REST API exists)

---

# Sprint 1 Summary

Sprint 1 established:

- Author identity consistency
- Entry CRUD functionality
- Visibility enforcement
- Following and friendship relationships
- Commenting and liking
- Stream aggregation
- RESTful API foundation
- Node-level administration structure

This sprint laid the architectural and functional groundwork for future federation and multi-node interaction.
