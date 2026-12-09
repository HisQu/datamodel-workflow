# Project settings

A project's settings hold what belongs to that project, in four tabs: **Access**, **Rules**,
**History** and **General**. You open them from the project menu: **Settings** under the
current project, or the gear beside another one.

## Access {#members}

Who may do what is set by **groups**. A group is a set of permissions, and everyone in it
gets them. Each person may do what any of their groups allows; the order of the groups only
decides who manages whom: whoever may manage manages the groups below their own highest one.

Every project starts with **Administrators** (always on top), **Curators**, **Contributors**
and **Readers**. Open a group to switch its permissions on or off and to add or remove people.
A change applies at once; **Undo** takes it back. Drag a group above another, or use
**Move above** in its menu.

You can give only permissions you have yourself. Running agents on the server's API keys is
given only by those who manage server keys, with a reason
([Server keys](/help/server-keys)).

To add someone, use **Add people**: type a name or a full email address, choose the account
and the group. If no account matches, the same field invites the address you typed into that
group.

To invite people without an account, open a group and choose **Invite**: type one or several
email addresses and send. They join the group once they accept; nobody needs to approve them.
DMW sends no emails yet: each invitation's link shows once, so you can pass it on yourself.

To let a whole course or team join, make a **join link** under **Access**: choose the group, how
long it holds and how many people it admits. Whoever opens it and signs in joins the group. The
list shows who made each link, how often it was used and until when it holds; **Revoke** stops a
link at once.

If something needs a permission you lack, it says which, who has it and who can add you, and
**Ask for it** sends them your request. Requests you can grant are at the top of **Access**:
add the person to the group offered first, which adds the least, or to another one, or
decline.

> [!NOTE/The last administrator]
> A project's "Administrators" always keep one active member. To leave, first add someone
> else.

## Curation {#curators}

**Curators** approve and merge change sets. To let someone curate, add them to "Curators",
or switch on **Curate** for one of their groups and choose the kinds of item.

## Installation groups {#groups}

Groups of the whole installation, such as "Historians", are created in
[Administration](/help/administration#groups). A project includes one with **New group** ›
**From the installation**. Its permissions apply there as the installation sets them; the
project can switch each one on or off here. Its members are managed in Administration.

## One person's access {#check}

Click a person to see each permission with ✓ or –: for a ✓ the groups that give it, for a –
the groups that have it, and who can change this person's access.

## Rules {#rules}

The rules say:

- for each kind of change, such as process work, the data model or tools with code, when an
  author's own change needs another curator;
- whether the project publishes to ResearchSpace;
- whether DMW merges its own system changes here, such as the move to a new version of its
  process ontology. Off: the change waits for the project's curators, and no Run starts in
  the project until they have merged it.

Each rule shows who changed it last, when and why. To change one, give a reason and save.

## What the installation sets {#installation}

How many projects a person may create, and whether the person who creates a project curates
it, apply to the whole installation. The **Rules** tab shows this read-only; administrators
can change it in [Administration](/help/administration#installation).

## History {#history}

Whoever may manage people sees every change to groups, their permissions and members, and to
the rules, with who, when and why.
