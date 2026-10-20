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

## Answers to Q-80 (condensing the v1 workflow) and Q-81, same day, verbatim

sorry, the information is too sparse for me to decide on these points, can you elaborate some more on the ones i am unsure about

a) I believe we should just use the embedding flow from before, we already have the embedding no need to redo it all, just make sure the transition is smooth
b) i am not sure if we even had a webprotege export?!
c) Label list needs to be adjusted for the new core ontology, we might need some form of contract where we can generate label lists if we find it is an overhead that is unbearable to make sure we might be able to properly do this. We failed so far to do this rule based, we have had the rules for the current label list for the main ontology still there but the new label list for core is just exemplary, there needs to be ways to adjust it with the adjustment of the ontology itself
d) not sure what triggers by what what do you mean
e) retrieval evaluation? What do you mean here, we definitely need a robust setup where it does error out less, so we need to be able to let the llm correct but maybe make the process overall smarter, we definitely need to make sure that text actually exists that is annotated. maybe you are speaking of something completely different?
f) no?! why? why we don't reuse what we have? or did you evaluate that as insufficient?
g) drop it, we already have rebuilt all that functionality that we needed in our workflows and annotation pipeline steps previously so we can just reuse that instead also for the frontend
h) well we basically need just the split into the modelling mode and the extraction mode. The STRICT and SUGGEST are not far enough of a differentiator, the prompts are too similar, it was a fast solution for a deeper design problem, having those two phases split for the overall idea, would just be two different versions of the workflows, so we have in the end both workflows instatiate for the example that we have in the MVP
i) yes, also though thee reference how we can show and interact with the abox view should come from Daniels issue that was referenced earlier for the v2 design decisions
j) We should have the merge dialog condensed and made easier to navigate currently its too many cards but the functionality still needs to be there, please come up with a good design for the curation and merge steps and proposal of candidates, thats new anyways for the collaborative aspect
k) AI Review, which part, where, whats it about, having an example process step where you can talk about and reference all kinds of things from workflows to versioned artifacts to instantiate process steps and threads would be nice to have to see how that works exemplary 
l) Yes we should setup the whole RG store ofc locally to show how the whole system works server and client and connector work etc and then we should make sure we can also set it up instead of the current v1 on the server later, but don'T replace that just yet

> **Q-81:** may reviewed tools run on PCs by default, in their own empty folder with no access to your files? I propose asking once at pairing, with "allow" preselected.
Yes we should be able to have that workspace set up and have the user opt in for access to their folder structure but a good backup for how it can still work if we don'T grant it. If access is necessary to actually work with the software we should ask for opt in at the start. Or we need to find a good workaround how to manage it all in private workspaces on server

## On building on T3 Code, same day, verbatim

one thing that might be useful to think about would be, if we have properly setup differentiation of concerns in a way, that we could also build on the T3 Code project itself for all thigns connector and thread related, it could reduce our maintainance if we do so, becuase t3 code is well maintained and it would reduce our overhead on doing that maintanance to keep up with the LLM frontier, woudl be good to investigate that option

## MVP 2: a second demo with annual reports, same day

Verbatim (Johannes):

ok when it finished the MVP i also want to set up another Demo: I want to demo how to set the whole thing up with another source and a demo of how to create process steps and how to create versioned artifacts in stoarge and link/connect workflows 
the other wource will be Geschäftsberichte from big corporations for finding intangiable disclosures buildign a datamodel for it kinda

So this is scope for MVP 2 so if MVP1 is on the way basically we can start workign on it so i can calp two flees with one stone opr how that saying goes and have that ready after i go through both together with patrick tomorrow

Context (recorder's summary of a chat Johannes shared, not copied verbatim to protect the
other person's privacy): a researcher Johannes wants to show DMW to studies how LLMs can
help analyse disclosures of intangible assets ("immaterielle Vermögenswerte") in annual
reports. The difficulty is the mass of data (several financial years, several companies,
reports of about 500 pages) and that information is linked across different parts of a
report, both quantitative figures and a great deal of qualitative text. Johannes's view in
that chat: the data modelling is the real challenge; once the model exists, filling it with
LLMs is quick.

## On ADR-0019 and the provider scope, same day, verbatim

Quoting the summary of ADR-0019 (agent runtime port; ACP the default runtime; T3 Code a later candidate behind it; no change for tomorrow):

That sounds good to me!

I am unsure what you mean by no ACP adapter strictly, it must support Kisski and APIs but for now we should just focus on Open AI, Gemini, Claude, Kisski and maybe OpenCode (jsut put that in the spec for after the MVP the OpenCode one)

we probably will integrate whats necessary on top, like grok, muse and so on, but we ll jsut need a design that is flexible enough to have those accepted and be scaleable whiel staying mainatainable

We will push the T3 integration off to later and we don't need to decide now if and when and how that happens, jsut that it should be considered for our setup so its modualr enough to be replaced if we find its better goign forward

## On the MVP 2 sources and ingestion as a process, same day, verbatim

Quoting the question whether report copies from the Bundestag lobby register are acceptable sources (Q-89):

Yes acceptable!

Quoting the questions on Bayer's note 34 and on sharing one import client with the RG tool:

Well we can buidl the dataset but the idea was, that we can make the demo about how to use the plattform to then put a dataset in it too, so maybe we can even build a small workflow / process there to do that for us

## What "MVP 2 ready" includes, same day, verbatim

i ll wait until we get the full mvp 2 coverage and no kisski or openai stuff commented out for connection

## On reusing working components, probing and ADR-0017, same day, verbatim

Asked whether GTA and Embedding should move into one repository with DMW (earlier the same day):

I don't see a reason why we should have a mono Repo when embedding and GTA are fully working on their own and can be extended as their own projects no? We could reuse them as components in other tools and software stacks too if i am not mistaken. Molecularity is a design chose we settled on at the very start, with properly differentiated concerns and ownership levels … you haven't ever presented me with the decision and benefits/concerns or downsides for not using working parts of things that we have and rather reinventing them?

Later, on how to resolve it:

I would have thought we can have no split brain typology and isntead have one source of truth, clear ownership and work it out. If moving over GTAs fnctionality all to a monorepo, hell we can do it sure. I am just never sur if that is the only solution. I am torn what atually you want me to decide here, i would like a robust solution, and i trust you to pick the best state of the art design that honours my intent to be maintainable and updateable to all the fast pace changes withthe LLM world and have all the features we can have for all the different conenctors etc. The better organized our codebase becomes, the more we can scale it, so we shoudl always prioritize that and have that also be dictated by performant non redundant code designs

Quoting Q-93 (a **Probe** button for models in the web app):

i don't see the benefit for a manual process we can show the status somewhere where we have those connector information set up in the settings or sth similiar to what T3 code does

Quoting ADR-0017 (capabilities as discovered facts), accepting it:

we need to ofc be mindful and cache things that won't change over time, and not rediscover the same capabilities over and over

## Accepting NFR-17 and MongoDB search, same day, verbatim

On the vector-search revision around the `embedding` package:

Yes and also take into account we have a search feature based on the MongoDB Search as well already in a branch that we can include

On NFR-17 and the Embedding package pull requests:

Accepted

and i trust you to make the responsible changes  necessary to honour itnent and ownership and abstraction levels for 2.

## On search, the v1 branch check, and skills, same day, verbatim

On MongoDB Search (A) versus SQLite full-text search (B):

why with java?

I thought we just use the mongoDB anyways and its intern al connector liek on the branch we have, we should use that as the foundation and build the rest and vector based search alongside it and have that for the expert search for applicable means

On a daily check of the v1 branches:

No, why we ll deprecate once we superceed with v2 and merge/close thigns down later when we know we superceedall functionality with the unified system of v2

On workflows, skills and distillation:

On that note: We ll have to check how the workflows and their versioning setup stuff works out and how it compares to MCP and skills as they often have been compared to condensed workflows. But we do these in parallel and vertical after all. We should be able to not onyl create workflows though but also skills. Can you check if the pstack itself offers some skill destillation thign we can maybe use so the overall app can enhance itself and its process over time? Or would that be unscientific?

## On skill distillation questions, same day, verbatim

On which Thread content a distillation may use:

I am unsure if that's actually the issue, distillations are following an intent, and the intent can be enacted by an agent, we should check how pstack skills do that for reflection

On what a skill change must pass:

These are overly specific also here my recommendation check what others do for the same type of problem

On trying skills before merge:

I would go so far as to have skills shareable, personalized and so on, maybe even have the overall cookbook so to speak be a versioned item. But in the end, we can also again look how others are doing it, how does cursor handle it, how is anthropic doing this?

On export to Claude Code and Codex:

The whole point of skills is them to be usable so they need to integrate with the existing solutions, but can't we let the agents handle this too?

On how agents receive skills:

Obviously the harness casing must be fixed, but we should again look how industry lead does it, so i don'T see me answering these questiosn really. These are no really new ideas, new in the sense they are recent yes but not new by me

On automatic or on request:

Only on request so much i can tell, it needs to be some sort of pattern, some reflection going on, but the skill for it, the setup needs to feel easy so its not hard to craft a good skill out of the observations and workflow things you have, and it also needs to be as easy to omit skills, and have skills for certain models, as often they can fix model behavior ticks more than anything else and might be trained out with the next gen anyways. The whole architecture always should be designed so it can scale and keep up with the progress we see in LLMs and overall system design at least the next 5 years

## On accepting ADR-0020 and modularity, same day, verbatim

Yes, and if we regret it later, at least its easy to change as its easier to replace a separated module or component rather than some hardstuck stuff in the main code base, and that should be the philosophy anyways for many other parts as well to be modualr flexible and scaleable by design

## On personal projects and personal skills, same day, verbatim

On "May members create their own personal project? … I recommend yes, one per member":

Yes we can for now just make that configurable in the permission system and then set default to being able to create any amount of projects

On "May a Thread's host use their personal skills in a shared Thread?":

And 2. Also yes let them have it make sure to also make tis a permission configuration thing

On CI runs:

One thing i would like is, that we don't spam CI runs for every push that then just fail

On running CI in the cloud:

We also don't want to generally run in the github cloud what we can do locally, we would probably only really run the cloud stuff when it is actually needed by someone

## On corpus agnosticism before testing MVP 2, same day, verbatim

Make sure it works agnostic to text data corpus, the geschäftsbericht case is only one example to demonstrate the overall configurability and might of the app, we want to be able to show off on any data corpus provided as text documents that the approach is fruitful

Check against the original design intent

## What the MVP must offer, and the server transition, same day, verbatim

What i expect for the MVP:
- I can choose a project to work on
- one of the projects is already populated and set up quickly with the existing RG and have the existing work processes and pipelines that i would need for that already there and instatiated with a few example runs safed etc, setup would work local and connected in the cloud on the existing server
- i can set up the geschäftsbericht project from scratch
- i can also set up any other project from scratch

Currently running DMW on the server should be checked so we can backup and packup everything there for now to khaleesi as well so we can prepare for the transition, so when the state there is wiped of anything that is only used by the dmw like some of the mongo collections or the faiss vector store etc, if thats all cleaned up we are not loosing anything. We ll be careful not to touch any other of the many apps running on the server though

## Answers for the roadmap, same day, verbatim

On mongot:

We will use what we have on that branch of the dmw that implemented that search if thats mongot then yes

On Q-10, v1 data:

2. Yes we should start fresh, but have the data backed up and done some example usage runs by you opus 5.5 of how the workflow could be used and you can use the existing data as reference and write a small condense 3 lectures course on how to use the dmw which i can record as videos for people to watch and follow along

On the full app:

3. All the things we discussed at the start should be in and we should have full intergation to research space and source updates and also be able to have connected apps like nrese or cq manager if we didn't already port all its functions running (and have a general api for the thing so we can run it fully in cli and connect it via python, https, rust or lua for the matters that someone might need that)

On papers:

4. Let me worry about those but make suggestions for topics that are new compared to what exists in the space of datamodelling so far

On licensing:

5. We are a dfg funded project pls research what licensing is appropriate

## Authorising the server transition, same day, verbatim

I suggest (b) You authorise me for this one job: I SSH in myself, only for inventory, backup and copying to Khaleesi. Deleting would still only happen after you approve the list. I'd record the exception next to the rule.

Where we first talked through everything and how it will be backed up and what remains etc

## Server transition scope and order, same day, verbatim

Please go ahead when the mvp is done we can first do that then finish the remaining work on the app in full

We want to use same mongo db but can create other collections and we only want to backup or clean collections related to the old dmw for this switch over set up.

## Building the processes inside DMW, same day, verbatim

What i would expect is you using the app to build the process tools with the workflows and apps feature as a proof that this concept works kinda. Maybe i expect too much? Good thing is we can point at the old workflow and know what we need so i would ask for you to carry over the intent make sure though we get overall better modularity and organization rather than carrying over the code. That way we integrate in the new framework and show off its capabilities

## RG shapes, same day, verbatim

Yes please draft these while checking with the source material and the old taxonomy that was present on main as the reference material provided by the historians

On the historians' taxonomy:

We don't want to carry the main ontology/taxonomy over it is just used for reference for the historian thoughts when new classes or properties are invented during workflow runs we might have some advantage/edge if we can take a peek while tho now making sure we work more in the line of the new provenence and core basis

## The process engineer and the bar for the RG campaign, same day, verbatim

Those skills and improvements to the workflow overall you can also propose with the process engineer creating the mirrored v1 process to add and we can ofc also exceed/improve the v1 process where necessary, cut down steps that are convoluting it or create better skills or overall improve the guidance on when to create new ontology modules etc, so feel free to upgrade that. The least i d expect is the two step process with annotations and modelling the ontology part to work in the end proven on a few examples extending the modules by a few added general classes and properties audited by you. I ll check on it and also be able to change/correct things after

## Reuse first when building processes in DMW, same day, verbatim

one thing we need to make sure is, that wehn building processes in the DMW itself, it euses and builds on stuff already there

## The process library as its own data model, same day, verbatim

its kinda like with the ontology for consistency and good data modelling, the same kind of primitives and thoughts apply also to the datamodel workflow and all the data in it itself, its kinda like its own data model if we think about it. Can you make sure we govern and have the process in a way structured that we can reliably scale it

## The newer RG source, same day, verbatim

Here we need tocheck the new sorce the RG-datarepository was updated with fresh xmls at some point. I am unsure if we aactually hold the newest source data, maybe we actually need to reembed all of it on the RTX 4090 in the office while also importing the newer source overall in the RG-data repository under the hisqu orga

## Decisions on the audit and the docket, same day, verbatim

Quoted items are Claude's proposals; Johannes's answers follow each.

> How MVP 2 appears tomorrow

Yes we can go with
- **(b)** Show MVP 2 as a **preview**: "here's where it's heading, and how corpus-agnostic it is".

But we must make sure its clear from the things we can show and we already make the work necessaryto show them not just mock up!

> Freeze platform work until MVP 1 is accepted and a historian has worked with it

No we can do those things first, we shoudn#t wait forthe historians to work with it,they often have no real idea of whats possible and i want to show them the best we can after discussing all with Patrick etc.

> (a) Build all three before acceptance. That means acceptance moves by days.

for 3. yes please! i would think it does not take days we can managethat probably, we are good and marching ahead properly. Don't worry about it. And the scope was agreed on at the start!

we could only shortcut with (b) if we find it gives us useful insightsfor the MVP but we should always build with the scope of (a) in mind, so its kinda ok to have not all (a) in the MVP but make sure we get there as far as possible!

> Colleagues' turns may use only DMW's own tools; the host's own turns may do everything allowed; tool consent stays at "ask".

Uff ithought they woudl run the thread relayed to their own agents if they share the context. Otherwise we need ocheck how that was done with slack agents in the Anthropic and OpenAI teams themselves?

> (a) Refresh first: a change set may only merge once it has been brought up to date with the current main state and its checks have run again.

And the bringing up to date needs to be a process itself that can be done through DMW

> ADR-0021, process governance: the audit says "defer"

Why do we have pydantic and definition checks, the SHACL and RDF ruels are the semantic layer they keep us sane no? They are the main gate, what other stuff exists is just syntactic, we can't just omit SHACL for abox acceptance or shacl shape changes for TBOX stuff, we need to keep it simple with room for skaling and overall better conceptualization later, but the thing stays we agreed on at the start!

> The catch: today RG, the annual reports and the text corpus each get copies of the generic items.

That would be bad! we should do it properly the first time!

> Recommendation: accept ADR-0021 as the direction, build only 1–3 now, everything else after the historian session.

If that is in line with what i said sure, but make sure the intent i portrait is covered!

> A fixed namespace for DMW identifiers (Q-77, ADR-0012): w3id.org

Yes we can do that! and we can still transfer/move later. We should tho make sure we can still modualrize within the namespace with more snamespaces and named graphs where applicable!

> Seven proposed ADRs that are already built: "All accepted as recommended" is enough

Yes!

> Who may create user accounts? (M-7)

we do (b) the account comes into existance, we can approve it and then it works, its easier to administrate and we can setup the administrator to setup push messages to their linked e-mail if we want, via resent when new people sign up

> Stop adding settings (audit D-2a)

Thats a bad idea we need configuration to the core, but we need single sources of truth, less split brain methodology. Everything needs to have the correct ownership level and be configurable there and pass down by component what settings are accepted based on that. That is functional

and the proposal still makes sense under that umbrella intent so get this done :) (and skills properly checked to accommodate why this happened so far and make sure we overall have this fixed going forward )

> More order in parallel work (audit 6.5)

Yes!

> A gold set plus a score per Workflow version (AUD-58), 30–50 RG entries annotated by two people

This is not that easy to get, i can task historians but gold set is naive, it will always get more complicated the more the datamodel evolves, thats the whole principle of the platform, we cannot know the gold standard from the start. So we need to let OPUS have some stater examples set up i can then audit with the historians when i explain how the plattform work and go from there

Thats also the whole point for the pinned versions and updating to newer versions meaning either updating or dropping old examples

> RG_data upstream: the repo's own converter rgdata can't read its new XML; we have a ready patch.

We have the scriptsthere that transfer stuff to json we can maybe have a subagent go through it ,check that and poprpose if changes are needed to me, then we can see that we get things tranfered again to json with errors fixed, make a diff check to the old sources and then migrate the new corpus baseline to the mongoDB setup we do for testing on Krari's GPTler locally. I hope you can set that up

> Embedding review sheet: set to 10 queries

Not sure what you mean by that?!

> Your Claude Code login

I am logged into claude code balanced with T3 code i would have hoped i can just use that, else let me know what i can do as i am at Khaleesi and not in the office

## A second review of the audit, and Gemini over ACP, same day, verbatim

Johannes gave the audit to a fresh agent and relayed its follow-up (decision D-7, AR-1 and
AR-2 in [audit §9](../architecture-audit-2026-10-20.md#9-research-results-ar-1-and-ar-2)):

> i gave the audit to a fresh agent to also consider other angles and have this relay as well, also taking in with a grain of salt ofc

On the relay's point that Gemini over ACP on a personal Google login breaks Google's terms:

> Antigravity is also wrapped in T3 i think doing it this way should be safe

## Answer to Q-99, retiring and running Threads, same day, verbatim

On the recommendation that a retired item stops running Threads (Q-99 (a)):

> Only if the stopped running is with the intent of the user. if they sent up multiple jobs to work on thigns and merge a result while one other job is still running, woudl that deprecate it? The resutls coudl still be valid?
> We need to only sort for bad apples

## Answers on shared Threads and vocabulary hosting, same day, verbatim

On Q-101, whose account answers a colleague's message in a shared Thread:

> (b) for sure so i ll take your recommendation here!

On where the vocabulary files are hosted, recommendation (a) the public HisQu website:

> Ye we can do that, i lla sk Daniel Motz for the maintaining part of it

On the revised Q-99 proposal (retire for housekeeping, withdraw for bad apples):

> Yes pleae do that!

On the Claude Code login on Kraris-GPTler (keep (c) for now, (b) later):

> I agree on your assessment i ll be in office on thursday to shut down the PC i need a reminder scheduled for that but i can do that myself, i ll get back to you on that

## Daniel Motz's core ontology on Zenodo, same day, verbatim

Johannes relayed Daniel Motz's answer about publishing the core ontology (Daniel published the
Factoid Core Ontology for DHd, https://doi.org/10.5281/zenodo.23265629, and will release a cleaned
version after working in the competency questions), and wrote:

> Maybe we can do something alongside that?

> So ye we ll have some CQs as start poitns maybe

Daniel then pointed to RGO 0.5.0 on branch `rgo-0.5.0-rg-vi-02029` (FCO 0.7.0 is still in development; current on `core` are FCO 0.6.0 and RGO 0.3.0). Johannes:

> ok but at least we know the repo versions are the current ones, i can talk about it later in peson

> he said it has already some example regestas that would be good for first examples so we can make sure our first exampels align with it

## Guided connector setup, same day, verbatim

> one thign we need for the fronend, is a guided connector setup step for when you first create an accoutn so you get guided through the setup process

## Translations after the English text settles, same day, verbatim

> also the i18n text translation stuff shoudl be done once we settle on the english version for the app so we don'T redo this overand over again, just make sure the texts are centralized and properly in the sorted heirarchical file setup for language that is userfacing

## Importable agent profiles, same day, verbatim

After Codex was moved to DMW's dedicated profile, which keeps the user's own MCP servers, plugins and apps out of Threads:

> Ok but we should make that importable no? We want the best userexperience?

## The course after the frontend, then the full app, same day, verbatim

> the 3 lessons course write up on how to use the plattform will need a revisit after all the frontend stuff is done up once more and we can move to the full app implementation all the way when thats done too as the prototype seems in good reach now

## Term alignment enforced by DMW, same day, verbatim

On whether the proposed classes `BullReading` and `GraceExtension` match the historians' taxonomy, and Claude's suggestion to send them back:

> well it should be not just here in chat, that needs to be modelled and enforced through the DMW itself not by us here decided but encodeable in the workflow, how would that be done

On the proposed design (reference vocabularies bound by role, candidates as a required input, mappings and evidence in the ontology, SHACL checks against the reference graph, the decision in review):

> then do that and upgrade the workflow step that way ;)

## Term alignment as built: workflows, the terms, DMW's own model, same day, verbatim

On the result that the original proposal for RG 6 10605564 now fails the checks by itself:

> Well that depends on if it was the extraction workflow or if it was the workflow that asked for suggestions to add things, so we need to ofc differentiate those

On the three annotation properties `dmwt:noReferenceMatch`, `dmwt:attestedIn` and `dmwt:parentDifference`, built provisionally:

> accepted

On the role being named `reference_vocabularies` (lane B's name) instead of the brief's `reference_vocabulary`:

> Why did that happen? Can we trace the problems here, the names are both fine but we don't want incosistant datamodels so we need to make sure the DMW kidna uses its own rules also for its own datamodel changes and the same kind of self auditing rules and introspection applies as to its projects that are manag3ed by it, DMW kidna becoming a project for the reference vocabulary managed by the DMW xD that soudns cool

## The agents' own capabilities stay on, same day, verbatim

On audit finding AUD-18 (a dedicated Claude profile still loads project-level settings in the folder it runs in), after Claude Code got its own dedicated DMW profile:

> I mean that is fine, we want claude to be able to manage things itself on its end, same for codex, without the connectors capabilities the models might be worse, that said, the user has to opt in for using tits own conenctor harnesses anyways. And be able to port existing skill libraries with good suggestions as well if they want to

## MVP 3, reference branches and the full app, same day, verbatim

> when the MVP 1 2 and 3 are done, please now continue on the completion of the full app on the next batch, make srue the MCPs are all on their own branches to go back to when refering to references. I ll wait forthe screenshots in chat

Asked what MVP 3 is:

> Yes MVP 3 means the Research space and soruce connections so it works all the way en to end

## The ontology as the output, and Daniel's stack, same day, verbatim

On the MVP 3 scope's finding that a release holds only annotations, and on Q-113 to Q-121:

> Can we elaborate on the decisiosn mroe i want to understand why they are decisions in the first palce and what the implications are

> Also i would argue  that the DMWs output needs to be a full fledged ontology after all, that was the target, if we lost that on the way then we failed our goal for the MVP and need to check why that got lost in the intent, but maybe i am just misudnerstanding somethign here.

> we would build on top of the Ontology stack that Dniel provided us with earlier 0.7.0 and 0.5.0 i remember and the other ontologies alognside with the example for ontology for a specific regesta even (or maybe even a full petitioners vitae)

On learning that the RG seed still uses the older core (`core2duo`), not Daniel's stack:

> wel lthe RG path build on top of it i would have thought, maybe i wasn't clear about it earlier, that is my fault, but please ask if thigns become unclear so we can actualyl make the best and right decisions

## MVP 3 decisions Q-113 to Q-121, same day, verbatim

On Q-113, what extraction produces:

> So we agree on Yes here we need it in full. That's why we are building out nrese as well to be able to replace qlever in the future, Qlever should just be the setup for now so we can test the proposed setup by the team of HisQu

On Q-114:

> We need a no friction way to do this, we can't rely on manual pulling. People need to be connected through the app to their workspace and have it set up to be able to update on demand or by default automatically on update, that's why we host our own git instance instead of using github that will rate limit us. But we might later switch to a new source control built on nrese for this very purpose when we see that git is holding us back. That's why we need to make this also a component that can be swapped out later and define clear ownership boundaries
> -> users that connect from new PCs will then have their work saved in their workspace in our cloud
>
> Hope that fits in the scope if that wasn't already clear

On Q-115:

> - - carry forward unchanged and moved results with one bulk curator decision, and re-review changed ones (proposed).
>
> Yes go with proposed, we will have some better workflows set up for this in the future, we can do that with nrese backbone as well, where it defines baselines and has the updated source control built on that as well
> -> otherwise we can use git as well for if we still need old versions of anything. I know the questions was specifically for one change, but i am thinking bigger picture here if we have those source changes more often. I would suggest we try to avoid them but will plan and defer that to a future update

On Q-116:

> we can't ignore provenence the whole concept is built around it. What is audited by Research space needs to be recorded as such. The DMW holds the source of truth, the Research Space is one interactive layer to it, for publishing to fact grid and interacting and updating things to the source etc. It needs to integrate the same way with the DMW as all other tools and processes do as well, there is no exception. It shoudl go right into the workflow part and connect to user data where provenence calls for responsibilities

On Q-117:

> thats bad, if it does not, how can we add that, can we have some sort of wrapper where we auth people through DMW or what woudl be the outward facing way to do this, do we need a research task on design for this? Let me know and write a prompt i can send if necessary

On Q-118:

> No it does not. The whole point is that this gives research the ability to do that post hoc. The interpretative part should be split and is later on defined through rules and axioms and reasoning layers on top of the extracted data model to answer research questions and unify people. Yes that's the ultimate goal but every historian might use different approaches for this and its not the right abstraction layer to answer that in the extraction
>
> -> so stable iris for the same extracted entity, no need for jumping ahead as it explodes the scope to also do entity matching .We can develop those workflows later ourselves inside the DMW with the cool tools we have there ;) (I am sure of it!)

On Q-119:

> That will be done anyways and the research space setup should just live locally for now, the publication should be done by the DHI any moment now, Max Berens (bitsandbytes) is actually working on the presentation as we speak. you can check if his recent github activity sparks anything there, but otherwise we just expect it soon. For our mvp 3 we just need that set up so we can demonstrate that!

On Q-120:

> Ye we are already experimenting with replacing that with QLever and what i heard is, that it is possible so we should just do that! (and keep nrese in mind for later)

On Q-121:

> i thought that question was answered already in the Q 113 its from our perspective jsut a process in the DMW, but we can think and discuss this deeper and setup another research prompt if necessary to see what industry leading design and system architecture reviews gives us as leads

## The ontology base for the RG path, same day, verbatim

Asked which version of Daniel Motz's stack the RG path builds on, with the recommendation (a), branch `rgo-0.5.0-rg-vi-02029` (`d084bada`: FCO 0.7.0, FCX 0.1.4, RGO 0.5.0 and the worked regests), pinned by commit and repinned when Daniel tags a release:

> Yes!

## Merge view parity with v1, same day, verbatim

After the screenshots of the review page:

> sorry i had one more thought when looking at the screenshots: Did you have the full functionality of the old merge view replicated with the new view integrated? Because the merging is very important anto be complete in terms of that people have full information of whatthey can do for each item, ofc most of the time they just accept it but we shoudl have at least the same amount of choices but better packed for the ui/ux view ofc

On the reply that the comparison and a proposal would come in the morning summary:

> I would like that already implemented please nt just proposed!

## A v1 parity report and the full-app plan, for the morning, verbatim

> what i would like is a report on feature parity to v1 in the morning, what were omitted steps by design and reason, what were the replacements and why, waht do we do better7worse and what is the overall plan for full app implementation, how long will it take presumeably
> (in the morning)

> i think its better to send off that helper with that message in the mornign not to dublicate work, we don't want to waste tokens
