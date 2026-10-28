# The data model

The **data model** describes the project's world: the kinds of things (classes, such as
*Benefice*), their relations (properties, such as *holds office*), the shapes data must
follow, and the competency questions it must answer. **Data model** shows its terms; the
page's header opens **Checks**, **Instances** and **Releases**.

## Browse a version {#versions}

The version picker in the header shows the latest version by its release number, and lists
the others, newest first. Choose one to see the data model as it was then: its classes,
relations, attributes, annotations and individuals, each kind in its own tree beside the
chosen term's details, or as Turtle text.

Every term has its own web address (IRI). The data model is kept in modules.

## Propose a change {#propose}

There are two ways, and both end in a [review](/help/reviews):

- **Edit** on a term opens a small Thread with the editor as its first step.
- In any Thread, ask the agent: it looks up the terms and proposes a change set.

## Checks {#checks}

**Checks** shows what DMW tests on a version: whether the data model contradicts itself, whether a
class can have no members, whether data fits the shapes, and whether the competency
questions get answers. The same checks run on every change set before it is merged.

## Releases {#releases}

A **release** freezes accepted results as a checked, licensed set that never changes. It is
checked against one data model version as a whole: each result's terms, then the shapes and
the consistency. **Releases** lists them; see [Release and export](/help/data#export).
