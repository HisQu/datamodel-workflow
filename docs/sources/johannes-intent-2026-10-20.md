# Johannes's answers on the morning of 2026-10-20

**Source ID:** SRC-JOHANNES-2026-10-20. **Date:** 2026-10-20.
**Context:** answers in the repository chat to the update after the first night of MVP
work: proposed ADR-0007 to ADR-0011 and twelve open questions.
**Status:** Johannes's own words, recorded verbatim. Not edited, not interpreted.

## Verbatim

Ontology view was already in the old design but maybe we can upgrade it...

Can you explain what you mean by cache and where the source of truth lives for 0007?

0008 i also don't understand. Do we have the mcp skill setup in place, where we can build on top of for the integrating tool calls for users to request for the agent to use in the prompt or give the used llm freedom to use tools for a certain degree? For example the reference and condensation or request information from an artifact like the annotation guideline would be a skill, where the annotation guidline construction is its own process and documented and redoable probably even without prompts at all, kinda like it was done now from a label list and an ontology, and tool building itself would also be a process step but including an llm where it can create tools or skills.
The system basically selfreferencing makes it so much more versatile.
But having the clean versioned artifacts in there makes is consistant

Having the few shot example selection that we had in v1 also be a tool call where it also runs the vector embedding thing and we have control over it, but i would probably have a more unified approach to have vector searches be something that can be coded up and the source reference be also flexibly choosebale from document to any combination of hierarchical subsets of documents based on the source for equivalence checks
- for example the embedding script previously expanded abbreviations which would also be a process step we can mirror and have as an example of how a tool/process looks like that is in the workflow
- and the workflow view needs to make sure the user is still in conteol seeing the main pipeline by default with input steps to it expandable to their actual complexity

Did that answer 0008?

I mean it is probably a strategical decision you can make better based on what the things are that we model as processes basically modelling the whole dev workflow from the old v1 + the shacl and consistency layers would be a minimum acceptance criteria and being able to talk with your llm about it and make it itself data to be changeable would be kinda the acceptance criteria for the mvp

0009 also can you elaborate? Probably right call

0010 sounds good but what does that have as implications

0011 what ever you deem the most stable

Curators (Q-29, Q-67). Curator scopes add up: a curator of "all shapes" plus a curator of one item. Admins are curators only if assigned. Open: if someone's curator role is removed, should their earlier approvals still count? My recommendation: no, they stop counting.

No they should still count, whats done is done and a curator had a time where they were curator so we need to have that protocolled what permissions existed when in the platform so we can also add them to the datamodel if necessary but for now whats done is done

1. Yes block logical inconsistency 

3. Yes

4. Yes reimports go through review or can only be done by a curator

5. As reviewed versioned items just like they were in v1, the user needs to be able to have things versioned. But the version here should be bound to thenontology if they are created from labellist and ontology
- and yes don't get confused, we ll have two types of annotations most likely, those to indicate whats in the regest and those thoroughly fone for provenence to actually map to the datamodel completely and be used for the provenence aspect but they ll be accompanied with the extraction processes most likely

6. A skill is a small markdown file to give instructions witha short one sentence max long description just like in the MCP. We then have additional scripts/tools for those skills to call and use for tool calls, just like modern llm harnesses do

7. Yes

8. Yes too

9. Sign up should reuse the sign up from v1 with same resent key etc

10. Same as before, i would argue you can check v1 for most of these questions where many decisions were made and ask only if they seem a non fit for us

11. We target max 50 but for now 10 working concurrently, possibly more with bigger hardware but 10 tops is fine for now. Corpus can have a million entries, RG has about 160k regestas sorted in about half as much petitioners vitae

The MVP will be signed off by Patrick and me together when we discuss it tomorrow

12. We should check GTA for those things we had already some good ideas and code and it should grow/be fleixble with what providers we get and what they offer for information. Hardcoding anything on such an app is rediculously stupid when we have such a fast pace of things at the frontier changing. Our app needs to scale with the providers for the next 5 years before being structurally rethought possibly from the ground up

## On ADR-0007, ADR-0009 and ADR-0010, later the same morning, verbatim

0007 sounds good, we should make it as efficient and cheap as possible we can look at how t3 code handles things here

0009
Yes thats good!

0010 anything we can do local is better to do local to have less server in the loop, so yea we consider this a win for us. So we can to lazy and efficient reads and loads from server and memoization where possible to reduce load on the connector and also reduce auth load

I believe we can get the mvp working today even :)
So i can even iterate and improve it a bit to get something i can show patrick without blushing
Keep grinding!

## On the v1 workflow as the shipped example, same morning, verbatim

The workflow modtly exists in v1 so we can confidently say we ll be able to ship that as the working example to test everything is working out for our own mvp i am confident in guiding there where questions arise and condensing to the core of whats useful, throwing out old weight where we can omit it

## On replacing haiu with an ontology lookup skill, same morning, verbatim

Ah and the haiu part might be big so we can probably for now replace that with a skill for ontoloty look up for the llm where it can request data ro look up from the ontology property and tbox graph based on needs until it has enough context.
If you want you can give me a couple of research prompts that stand for themselves entirely so i can spin off some research agents how to do this part properly, if you want that give me them in markdown codeblocks

## On GTA's capability work, same day, verbatim

capabilities discovered from providers might be already in some shape implemented in a GTA branch maybe you won'T need to do that from scaratch or can at least checlk if that makes sense
