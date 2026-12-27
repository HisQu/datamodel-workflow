# The data model

The data model describes the project's world: the kinds of things (classes,
such as *Benefice*), their relations (properties, such as *holds office*), the shapes
data must follow, and the competency questions it must answer. Data model shows
its terms; the page's header shows the version's checks and lists its
data releases.

## View a version {#versions}

The version picker in the page's header shows the latest version with its version number and
lists the others, newest first. Choose one to see the data model as it
was then: its classes, relations, attributes, annotations and individuals, each kind in
its own tree beside the chosen term's details, or as Turtle text.

Every term has its own web address (IRI). The data model is kept in ontology modules: first
the project's own, then what it inherits, such as the DMW basis, which you can open but not
change.

Beside the modules stand the **reference vocabularies** the project consults without importing
them. Each one DMW can read opens on its own page, which holds its whole text; search that text
to find a term.

## Propose a change {#propose}

Changes to the data model can be proposed directly in the data model with the **Edit**
option. DMW then opens a small [Run](/help/glossary#thread)
in which the data model can be edited.

Alternatively, changes can come out of Runs that work, for example,
along a [process schema](/help/glossary#workflow).

In both cases the changes are collected in the [change set](/help/glossary#change-set)
and at the end looked through in [review](/help/reviews) by a curator.

## Data releases {#releases}

A **data release** freezes accepted results as a checked, licensed set
that never changes. It is checked as a whole against the data model of one content version: each
result's terms, then the shapes and the consistency.
The list of data releases in the page's header shows them; see [Publish and download](/help/data#export).
