"""Project content (module B).

Owns everything versioned: corpus, ontology modules, shapes, competency questions, Workflow
and step definitions, prompts, label lists and examples; and the reviews, issues and
comments on them. Reads an item at a version, proposes change sets, diffs by triples, runs
checks and the conflict check, and merges, sends back or scraps a change set.

Imports only the kernel. Other modules and the API use only what this package exports.
"""
