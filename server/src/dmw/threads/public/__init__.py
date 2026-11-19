"""The public areas of Threads (module C), one module per area, as project content's (Q-132).

Other modules import an area's names from `dmw.threads.public.<area>`, and the rest from
`dmw.threads`. Code inside `dmw.threads` never imports these modules (contract
`threads-public-only-outside`): they only re-export, so they add no import cycles.
"""
