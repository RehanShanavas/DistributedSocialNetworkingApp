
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


---

# Sprint 2 – Refinement, TA Feedback, and Remaining Local User Stories

## Overview

Sprint 2 focused on **refining and completing the local-node experience** after the initial foundation from Sprint 1.  
The goal of this sprint was to:

- Address TA feedback from the first project milestone
- Refine the web UI for usability, consistency, and clarity
- Refine the REST API for correctness, structure, and documentation quality
- Complete the remaining non-federation user stories
- Improve integration between frontend behavior and backend enforcement
- Finalize local authoring, reading, and node-management functionality

The following user stories were completed or substantially refined in Sprint 2.

---

## Identity

As an author, I want my (new, public) GitHub activity to be automatically turned into public entries, so everyone can see my GitHub activity too.  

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

As an author, entries I create should always be visible to me until they are deleted, so I can find them to edit them or review them or get the link or whatever I want to do with them.  

---

## Sharing

As a reader, I can get a link to a public or unlisted entry, so I can send it to my friends over email, discord, slack, etc.  

As an author, I should be able to browse the public entries of everyone, so that I can see what's going on beyond authors I follow.  
Note: this includes all local public entries and public entries received locally where applicable within the current non-federated scope.  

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

## Node Management

As a node admin, images can be hosted on my node, so that my users can use them in their CommonMark entries.  

As a node admin, I want to be able to add, modify, and delete authors, to fix problems or remove unwanted users.  

As a node admin, I want to be able to allow users to sign-up but require my approval to complete sign-up and use my node, so that I can prevent unwanted users and spambots.  

As a node admin, I want a RESTful interface for most operations, so that I can connect to other nodes and allow my users to use alternate clients other than the web frontend.  

As a node admin, I want everything to be stored in a well-indexed relational database, so that my website is snappy, and I can write SQL to fix things if I need to, make backups, etc...  
Use Postgres on Heroku and SQLite for testing on your local machine.  
Other DBaaS (e.g. Firebase) is forbidden.  

As a node admin, I don't want arrays to be stored in database fields, so that my node won't get slower over time.  

As a node admin, I don't want to have separate frontend and backend web servers, so I don't have to manage two web servers/services.  

As a node admin, I want deleted entries stay in the database and only be removed from the UI and API, so I can see what was deleted.  

As a node admin, I want my node's UI to only communicate with my nodes web server, so I can prevent XSS.  

---

## Sprint 2 Refinement Work

In addition to completing the remaining local user stories, Sprint 2 also focused on iterative refinement based on instructional and usability feedback.

### TA Feedback Addressed

- Improved API documentation accuracy and consistency across endpoints
- Clarified serializer field names and paginated response structures
- Refined endpoint descriptions to better match implemented behavior
- Improved handling and documentation of soft-deleted entries
- Strengthened alignment between backend logic and documented API contracts

### UI Refinement

- Improved usability of profile, entry, and stream-related pages
- Refined layouts and interaction flows for local author actions
- Improved visibility and clarity of entry management in the browser
- Made the frontend experience more consistent with the intended user stories
- Reduced reliance on manual API interaction by improving browser-based workflows

### API Refinement

- Improved endpoint coverage for local author, entry, comment, and like behavior
- Refined access control and visibility enforcement
- Improved consistency in local CRUD flows
- Clarified route behavior for image retrieval, entry access, and paginated resources
- Expanded documentation for implemented local-node endpoints

---

# Sprint 2 Summary

Sprint 2 focused on polishing and completing the **local-node blogging experience** built in Sprint 1.  
This sprint emphasized:

- Addressing TA feedback
- Refining the frontend user experience
- Improving API correctness and documentation quality
- Finishing the remaining non-federated user stories
- Strengthening visibility, stream, and authoring workflows
- Preparing the system for future multi-node and federation work in Parts 3–5

This sprint moved the project from a working foundation to a more complete, polished, and review-ready local platform.

---

# Sprint 3 – Federation and Distributed Node Support

## Overview

Sprint 3 focused on **implementing full federation support** between nodes in the distributed social blogging platform.
The goal of this sprint was to:

- Enable cross-node author discovery, following, and content delivery
- Implement the Inbox endpoint for receiving federated objects
- Build node administration tooling for managing trusted remote connections
- Support HTTP Basic Auth for node-to-node authentication
- Identify all API objects by their fully-qualified URL (FQID) to prevent cross-node collisions
- Push entries, edits, and deletions to remote followers and friends
- Allow remote authors to follow local authors and vice versa

The following user stories were completed in Sprint 3.

---

## Identity

As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working.
Note: This includes API links and web frontend links.
Note: This doesn't include authors/entries that are deleted.

As a node admin, I want to host multiple authors on my node, so I can have a friendly online community.

As an author, I want a public page with my profile information, so that I can link people to it.

As an author, I want my (new, public) GitHub activity to be automatically turned into public entries, so everyone can see my GitHub activity too.

As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me.

As an author, I want to be able to edit my profile: name, description, picture, and GitHub.

As an author, I want to be able to use my web browser to manage my profile, so I don't have to use a clunky API.

---

## Posting

As an author, I want to make entries, so I can share my thoughts and pictures with other local authors.

As an author, I want my node to send my entries to my remote followers and friends, so that remote authors following me can see them. ⧟ Part 3-5 only

As an author, I want to edit my entries locally, so that I'm not stuck with a typo on a popular entry.
That is, authors should not have to delete and re-create an entry to change the content.

As an author, I want my node to re-send entries I've edited to everywhere they were already sent, so that people don't keep seeing the old version. ⧟ Part 3-5 only

As an author, entries I make can be in CommonMark, so I can give my entries some basic formatting.

As an author, entries I make can be in simple plain text, because I don't always want all the formatting features of CommonMark.

As an author, entries I create can be images, so that I can share pictures and drawings.

As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries.

As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake.

As an author, I want my node to re-send entries I've deleted to everyone they were already sent, so I know remote users don't keep seeing my deleted entries forever. ⧟ Part 3-5 only

As an author, I want to be able to use my web-browser to manage/author my entries, so I don't have to use a clunky API.
We don't want authors to have to use some interface like django-rest-framework or Swagger.

As an author, other authors cannot modify my entries, so that I don't get impersonated.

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

As an author, I don't want anyone who isn't a friend to be able to see my friends-only entries and images, so I can feel safe about writing.

As an author, I don't want anyone except the node admin to see my deleted entries.

As an author, entries I create should always be visible to me until they are deleted, so I can find them to edit them or review them or get the link or whatever I want to do with them.

---

## Sharing

As a reader, I can get a link to a public or unlisted entry, so I can send it to my friends over email, discord, slack, etc.

As a node admin, I want to push images to users on other nodes, so that they are visible by users of other nodes. ⧟ Part 3-5 only

As an author, I should be able to browse the public entries of everyone, so that I can see what's going on beyond authors I follow.
Note: this should include all local public entries and all public entries received in any inbox.

---

## Following / Friends

As an author, I want to follow local authors, so that I can see their entries.

As an author, I want to follow remote authors, so that I can see their entries. ⧟ Part 3-5 only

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

## Node Management

As a node admin, images can be hosted on my node, so that my users can use them in their CommonMark entries.

As a node admin, I want to be able to add, modify, and delete authors, to fix problems or remove unwanted users.

As a node admin, I want to be able to allow users to sign-up but require my approval to complete sign-up and use my node, so that I can prevent unwanted users and spambots.

As a node admin, I want to be able to connect to remote nodes by entering only the URL of the remote node, a username, and a password, so that I don't have to edit code. ⧟ Part 3-5 only

As a node admin, I want a RESTful interface for most operations, so that I can connect to other nodes and allow my users to use alternate clients other than the web frontend.

As a node admin, I want to be able to add nodes to share with. ⧟ Part 3-5 only

As a node admin, I want to be able to remove nodes and stop sharing with them. ⧟ Part 3-5 only

As a node admin, I can prevent nodes from connecting to my node if they don't have a valid username and password. ⧟ Part 3-5 only

As a node admin, node to node connections can be authenticated with HTTP Basic Auth, so that I don't have to deal with tokens. ⧟ Part 3-5 only

As a node admin, I can disable the node to node interfaces for connections that I no longer want, in case another node goes bad. ⧟ Part 3-5 only

As a node admin, I want everything to be stored in a well-indexed relational database, so that my website is snappy, and I can write SQL to fix things if I need to, make backups, etc...
Use Postgres on Heroku and SQLite for testing on your local machine.
Other DBaaS (e.g. Firebase) is forbidden.

As a node admin, I don't want arrays to be stored in database fields, so that my node won't get slower over time.

As a node admin, I don't want to have separate frontend and backend web servers, so I don't have to manage two web servers/services.

As a node admin, I want deleted entries stay in the database and only be removed from the UI and API, so I can see what was deleted.

As a node admin, I want my node's UI to only communicate with my nodes web server, so I can prevent XSS.

As a node admin, I want the API objects (authors, entries, etc.) to be identified by their full URL, to prevent collisions with other node's numbering schemes. ⧟ Part 3-5 only

---

# Sprint 3 Summary

Sprint 3 completed the **federation and distributed node support** layer of the platform.
This sprint delivered:

- Full Inbox endpoint implementation for receiving remote entries, follows, comments, and likes
- Remote node management UI (add, edit, enable/disable, delete trusted nodes)
- Inbox credential management (control which remote nodes can deliver to your inbox)
- Remote author following with cross-node Follow object delivery via HTTP POST
- HTTP Basic Auth for all node-to-node connections (both incoming and outgoing)
- FQID-based object identification across all authors, entries, comments, and likes
- Push of new, edited, and deleted entries to remote followers via inbox delivery
- Image push to remote nodes for federation-visible image entries
- Greedy FQID routing alongside local UUID routing to support cross-node resolution

This sprint completed all user stories for the project and established a functional federated social network across multiple distributed nodes.