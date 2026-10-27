<!-- dmw-skill/1 -->
<!-- item_id: 01a17ef4-3ae3-7912-ac98-26aa653b1ac2 -->
<!-- name: ontology-slice -->
<!-- description: A first search through the ontology that keeps the context small: the terms a passage needs, their parents and the properties around them, each with why. -->

# Ontology slice

Use this skill before you model, plan or check a passage against the project's ontology,
instead of searching term by term. It is a first search, not the last word.

## What it gives

`select_ontology_slice` takes a passage (and, if you have them, the IRIs of terms you already
know you need) and returns a short list of term cards in four groups:

- **Anchors**: the terms the passage names, by a label or one of the project's trigger forms
  (register abbreviations included), each with the words that named it;
- **Structure**: their parents, where new terms belong;
- **Relations**: the properties whose domain or range is one of those classes;
- **Named only**: the far ends of those properties, by label.

It also lists *candidates* (terms named by a form several terms share) and annotations that
named no term. A modelling step may already show you the slice of the whole entry: then
start from that one.

## How to use it

1. Read the slice first. It is small on purpose: it saves you reading the whole ontology.
2. Read a card in full with `read_term_cards` before you rely on a term.
3. Widen only where the entry says something the slice has no term for:
   `read_ontology_slice` with `relations` and `direction` walks from a term (for example the
   properties with a class as domain: `relations: ["domain"]`, `direction: "incoming"`), and
   `connect: true` finds how two terms are joined. `search_ontology_terms` finds a word.
4. Use only IRIs you have read in a result. A retired term is never offered; do not use one.

The slice is a selection, so a missing term is not proof the ontology lacks it: search before
you propose a new one.
