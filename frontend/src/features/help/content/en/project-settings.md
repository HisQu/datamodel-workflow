# Project settings

A project's settings hold what belongs to that project, in four tabs: **Access**, **Rules**,
**History** and **General**. Open them from the project menu: **Settings** under the current
project, or the gear beside another one.

## Access {#members}

Who may do what is set by **groups**. A group is a set of permissions, and everyone in it
gets them. People may do whatever any of their groups allows; the order of the groups only
decides who manages whom: managers manage the groups below their highest one.

Every project starts with **Administrators** (always on top), **Curators**, **Contributors**
and **Readers**. Open a group to switch its permissions on or off and to add or remove people.
A change applies at once; **Undo** takes it back. Drag a group to put it above another, or use
**Move above** in its menu.

You can give only permissions you have yourself. Running agents on the server's API keys is
given only by those who manage server keys, with a reason ([Server keys](/help/server-keys)).

To add someone, use **Add people**: type a name or a whole email, choose the account and the
group. If no account matches, the same field invites the email you typed into that group.

To invite people who have no account yet, open a group and choose **Invite**: type one or
several email addresses, then send. They join the group when they accept; nobody needs to
approve them. DMW sends no email yet: each invitation's link shows once, for you to send on.

Where something needs a permission you lack, it says which, who has it and who can add you,
and **Ask for it** sends them your request. Requests you can grant show on top of **Access**:
add the person to the group offered first, which adds least, or to another, or decline.

> [!NOTE/The last administrator]
> A project's Administrators always keep one active member. To leave, add someone else first.

## Curators {#curators}

**Curators** approve and merge change sets. To make someone a curator, add them to
**Curators**, or switch on **Curate** for one of their groups and choose its kinds of item.

## Installation groups {#groups}

Groups of the whole installation, such as "Historians", are set up in
[Administration](/help/administration#groups). A project includes one with **New group** ›
**From the installation**. Its permissions there are as the installation sets them; the
project can switch each one on or off here. Its members are managed in Administration.

## One person's access {#check}

Click a person to see each permission with ✓ or –: for a ✓ the groups that give it, for a –
the groups that have it, and who can change this person's access.

## Rules {#rules}

The rules say:

- when tools and skills with code need a second curator;
- whether the project publishes to ResearchSpace;
- whether DMW merges its own system changes here, such as the move to a new release of its
  process ontology. Off, the change waits for the project's curators, and no Run starts
  in the project until they merge it.

Each rule shows who changed it last, when and why. Change one, give a reason, and save.

## What the installation sets {#installation}

How many projects each person may create, and whether a project's creator curates it, are
set for the whole installation. The **Rules** tab shows them read-only; administrators change
them in [Administration](/help/administration#installation).

## History {#history}

Those who may manage people see every change of groups, their permissions and members, and
of the rules, with who made it, when and why.
