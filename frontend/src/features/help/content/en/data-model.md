# The data model

The **data model** describes the project's world: the kinds of things (classes, such as
*Benefice*), their relations (properties, such as *holds office*), the shapes data must
follow, and the competency questions it must answer. **Data model** shows its terms; the
page's header shows the version's checks and lists its data releases.

## Browse a version {#versions}

The version picker in the header shows the latest version by its release number, and lists
the others, newest first. Choose one to see the data model as it was then: its classes,
relations, attributes, annotations and individuals, each kind in its own tree beside the
chosen term's details, or as Turtle text.

Every term has its own web address (IRI). The data model is kept in ontology modules: the project's
own first, then what it inherits, such as the **DMW basis**, which you can open but not change.

## Propose a change {#propose}

There are two ways, and both end in a [review](/help/reviews):

- **Edit** on a term opens a small Run with the editor as its first step.
- In any Run, ask the agent: it looks up the terms and proposes a change set.

## Checks {#checks}

**Checks**, after the version in the header, says what DMW found when it tested that
version: whether the data model contradicts itself, whether a class can have no members,
whether data fits the shapes, and whether the competency questions get answers. Click it to
see each check. A term a check fails on carries a warning sign. The same checks run on every
change set before it is merged.

## Data releases {#releases}

A **data release** freezes accepted results as a checked, licensed set that never changes. It is
checked as a whole against the data model at one content version: each result's terms, then the shapes and
the consistency. The list of data releases in the header shows them; see [Publish and download](/help/data#export).
