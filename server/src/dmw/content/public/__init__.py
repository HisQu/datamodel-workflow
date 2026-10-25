"""The public surface of project content (module B), one module per area (Q-132).

Other modules import content names from `dmw.content.public.<area>` (and build the module from
`dmw.content`); everything else under `dmw.content` is private (contract
`content-internals-private`). Code inside `dmw.content` never imports these modules: they only
re-export, so they stay off the internal import paths and add no import cycles.
"""
