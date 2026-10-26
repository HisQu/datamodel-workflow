# Johannes's statements on 2026-10-26: the videos, the workflow graph and the UI's coherence

**Source ID:** SRC-JOHANNES-2026-10-26. **Date:** 2026-10-26.
**Context:** the morning before the MVP 1–3 presentation, after watching the first video drafts and the app. He
quotes screenshots of the workflow graph, a review diff and the capability-override page. The orchestrator's
answers, the UX reviews and the design sketch are in `.local/ux-review/` and `.local/graph-design/`.
**Status:** Johannes's own words, recorded verbatim. Not edited, not interpreted.

## Verbatim

> did you check the videos?
> -> for example on the first one i don'T see how this connector is opened, like where does that happen, some
> actions are non trivially hidden, somehow? And workflows are shown only as a list, so is there no workflo graph?
> How does that work, did you review the UI/UX here as well? Can you do a proper review of the overall workflows
> through the app once please and mirror me your findings and what can be improved

> [workflow graph: Prepare the entry, Annotation guideline, Fictional petition labels → Annotate the entry for
> modelling → Review the annotations]
> this workflow step in the exaample i don't understand. I would have hoped to see a step where the annotation
> guideline gets built out of the ontology and the label list, or does that work differently here?

> basically i would like the videos to portrait the full users perspective, so the full screen and how the PC is
> used visually properly, can you direct that with the repsective subagents to do the actual work, i think that
> should be achievable

> [the dashed input edges labelled "expanded", "guideline", "labels"]
> what is the meaning of the edges, they are labeled, but i on'T quite get it. There is information missing in the
> cards, for the sake of cards being all the same size it feels. Like their configurations are not accessible for
> me, i don'T really see the infromation to understand the workflow and what is configurable.

> And i see thats a bit much to fit there, so we can condense to only what matters or make it expandable on the
> card,. i don'T think its such a huge change can you check if its possible to get that done, like cleverly not
> posting everything full of texxt. I would just want to have the graph be understandable there must be a good
> design here

> [the sequence arrows between steps 3, 4, 5 and 6, starting detached from the cards]
> also these bugs with the view of the arrows would be fixed if the arrows actually go to some input field in the
> card to show what it provides

> [the line diff of the annotation guideline in a review]
> not sure but i don'T see any scrollbar here and this editor looks not like one of the already used ones, was this
> done from scratch isntead of reusing one of the editor window views we already had in the DMW why are we falling
> back to somethign like this a s the view port, i think we should also make a sweep over all components and check
> where it would make sense to unify them to one component, when that might even bring better features for one than
> the other we can replace that out right, it would make it much simpler to maintain the software long term if we
> have less scattered brain and more single source of truth and functional and configurable design philosophy

> [the "New capability overrides" page: "What your team asserts about models …"]
> i also dislike the overuse of the term model: Model of what. We have the datamodels, we have the LLMs we need to
> make those distinct, else it gets very confusing very fast, each model text in the UI should be checked for its
> semantics and context

> [on the tool-consent page] i also still don'T udnerstand the tool approval thing not being somethign that follows
> the design of the app, and it seems very alien, there is no real way to review the tool, why do we even need this
> approval page, why are not tools jsut there, approved by default, that the user built?

> [the Thread's input annotations shown as a list of label chips, quotes and raw references]
> WTF what happened to our beautiful annotation view we had earlier in v1, why is that not used, with the spans and
> all, why we show some bullshit IDs this is unusable :/

> [the Thread list rows] also here the thing is hardly readable, maybe its just thefont size, but there is like so
> much whitespace around small extra information, we could put things like now to the bottom right having more space
> for the actual label

> [on "a small legend shows which labels were used and how often"] That is unecessary and wasnt part of the original
> was it?

> [on editing annotations only after the demo] ? what? I thought we have the actual workflow steps represented, why
> is review not after the output comes in?

> please review all of the steps again, because it seems like we have slipped up here and thigns are not in the
> shape they were agreed upon in spec

> maybe audit it with a few opus agents this time i feel like it might otherwise be never done, the Sol agents
> alwaysh ave thigns they highlight even if they find things, they often miss the bigger picture
> but for video review ofc sol is fine, but you review the APP not only the Video

> we scrap the demo its not ready just finish the workload sso it becomes ready
