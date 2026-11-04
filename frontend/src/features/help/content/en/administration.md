# Administration

The **Administration** menu holds rules that DMW's installation sets for all projects.
The menu is only available to administrators.
You open it from the account menu.

## Accounts {#accounts}

With **Invite people** you invite people by email into the installation's groups, or as
administrators; they join as soon as they accept, with no approval. A table lists
every account and every open invitation, filtered by status: approve or reject a waiting
registration, revoke an invitation, or put someone into a group.
Requests for an installation permission show above it.
Inviting someone into a project's group is done from
that group in the [project settings](/help/project-settings#members).

## Groups {#groups}

The installation's groups, in an ordered list: **Administrators** always on top,
**Everyone** (every account) always last. A group holds installation permissions, such as
**Create projects**, and project permissions it brings into every project that
includes it. All members of a group have the permissions that belong to the group.
A group can sit inside another; its members then also have the
outer group's permissions, and it moves with it. Whoever is put into "Administrators"
administers the installation.

## Server keys {#server-keys}

[Server keys](/help/server-keys) give users without a DMW Connector a way
to use AI agents in Runs. For this, administrators store
the API keys of LLM providers and can give groups permission
to use them. Each key shows how much of its monthly
budget has been spent.

## Installation {#installation}

- How many projects each person may create.
- Whether the person who creates a project is given the curator role.
- Whether people can ask for permissions they lack.
- The groups new accounts join.
- What new projects are created with: Administrators, Curators, Contributors and Readers,
  and the project rules.

Every change to the installation needs a reason, and the list of changes shows
who made it, when and why.

## ResearchSpace {#researchspace}

The connection to ResearchSpace, where exported data can be searched and
published.

## Deleted projects {#deleted-projects}

A view of the projects that were deleted in this installation.
