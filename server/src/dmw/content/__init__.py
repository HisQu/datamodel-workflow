"""Project content (module B). Spec: docs/components/content.md.

Owns everything versioned: corpus, ontology modules, shapes, competency questions, Workflow
and step definitions, prompts, label lists and examples; and the reviews, issues and
comments on them. Reads an item at a version, proposes change sets, diffs, runs checks
and the conflict check, and merges, sends back or scraps a change set.

Built in M1: Git-based versioned collections (one bare repository each), change sets
with all-or-nothing merges, and corpus import with user-defined segmentation. Built in
M2: the project content repository with ontology modules, SHACL shapes and competency
questions in canonical form, the triple-level diff, and checks on change sets through the
kernel's check contract. Built in M3: prompts, label lists, steps and Workflows as
pinned, validated definitions; ontology term and slice reads; full-text corpus search;
version-checked replacements and triple patches. Built in M5 (docs/components/reviews.md):
review decisions and the merge rule, the conflict check, comments and issues, and few-shot
examples.

Imports only the kernel. Other modules and the API build the module with
`build_content_module` (here) and import everything else from the public sub-modules in
`dmw.content.public` (Q-132; contract `content-internals-private`): `services`, `process`,
`corpus`, `project`, `reviews`, `versioning` and `git_host`. Nothing else under `dmw.content`
is public.
"""

from dmw.content.search.adapters import light_search_adapters
from dmw.content.services.content_module import ContentModule
from dmw.content.services.module import build_content_module, build_content_module_from_parts

__all__ = [
    "ContentModule",
    "build_content_module",
    "build_content_module_from_parts",
    "light_search_adapters",
]
