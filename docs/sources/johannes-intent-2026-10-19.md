# Johannes's statement of intent, 2026-10-19

**Source ID:** SRC-JOHANNES-INTENT-001. **Date:** 2026-10-19.
**Context:** answer in the repository chat to "Theme 1: why DMW exists and who it is
for", given after the earlier agent-written v2 draft was scrapped.
**Status:** Johannes's own words, recorded verbatim. Not edited, not interpreted.
Design documents cite this file; questions about it go to
[open-questions.md](../open-questions.md).

## Verbatim

1. Researchers can or should be able to with DMW:
 - Collaborate and create data models from textual corpora together
 - Do that consistently with helpers to mirror their intent for the data model
 - Reuse and fully rerun pipelines and workflows they create during this process
 - Discuss the data and the model with the LLM directly embedded in the app with Skills to meaningfully shape the context and condense it to relevant data and parts of the existing model
 - Do so iteratively over the corpus at their own pace, however they like
2. The DMW is for Researchers and Domain Experts collaborating with Ontology Engineers, coming from a bottom-up approach -> giving other means than defining top-down CQs, but instead extracting them while working with the actual data itself and shaping the intent of the researchers over time into a consistent data model -> This means it should be agnostic to the corpus at hand, but the restriction is that the corpus must be a stack of documents similar to one another; the RG is a case study and exemplary.
3. The DMW needs to be able to be spun up locally, and also on a server where no GPU resources are available, and then navigate and work collaboratively and through local connectors for LLMs, so that people can bring their own subscriptions or API keys for various services.
4. We can assume users will work together with people on the DMW usage front who have more knowledge of the RDF, LLM, and ontology stuff, but we should also assume the main users who shape their research questions are Domain Experts.
5. Two things the DMW should do well: 1. Create the data model, 2. Run the mass extraction, but this all should be scalable and FAIR first and foremost, so we can input any corpus and export to any other software that will work with the data later, or where we can transfer data back and forth. I would target, for example, ResearchSpace with QLever as the output target and then NRESE (in the OWL-RS folder currently being worked on) as the second target alongside ResearchSpace as the frontend, but we will also have to connect and export a stripped-down version with FactGrid later.
6. And the ultimate goal would be to be able to answer research questions on the data afterwards that wouldn't have been able to be answered before, so that's why we need to make the ontology extendable and the whole process sound; the process is the goal really, so that any extension is possible.

How this was originally planned was that we have a workflow kind of structure connecting process nodes with many different tools available per process, so that an example could be similar to the old NER + OPA pipelines. That would be one example process where, for example, the process of the NER and OPA nodes are both built on the same underlying process step that then gets shaped by the prompt and the tool calls in the prompt chosen by inserting, for example, {tags} via selectors, etc.

One Chat-Thread that can be forked at any given output to be repeated with new versions of the data from that point on would be an instantiated workflow. Both Workflows and Threads need to be versioned and saved and be available for selection and continuation. We need to be able to redo processes and offer processes for common tasks. It's like an ultimate 'upper-level' language for how to build these interactive processes with the LLM and have good prompts win and be saved and improved.

This process needs to also be curatable and discussable at any point. Maybe you've heard of the Agents on the social media channels at Anthropic—kinda like that, we need to be able to hand off and share and basically collaborate on these workflows, and also curate outputs, etc. The whole thing is pretty complex, I know, but actually the amount of components and the systems required to make that happen should be pretty straightforward and fit like gears together with minimal code, making it as easy as possible for us and as maintainable as possible to build the perfect frontend later, where we can have:
- Good search functionality
- Good interactive design for the users working with the app
- Intuitive design (so definitely use the Frontend Design Skill from Anthropic if you want to also create a mockup)
- And we should also have the thing be performant and multitaskable. I would take T3 code as some kind of example of what the Thread Overview could look like.

So from my perspective, we need some frontend solutions with auth and user management, and possibly some Mongo collections and data models for those structures. Then we need some LLM Provider local connector on the PC that people can connect to with their subscriptions, etc., as a proxy, and we also need an overall plan for LLM interfacing with rate limits, thread history, and so on, yada yada yada, while the App Thread and process flow needs to be its own component, having a hierarchical kind of tree structure for the thread and workflow procedure. Then we need good data management for the versioning system and the overall data storage for consistency layers with the Ontology modules and shapes, where we probably employ SHACL for TBox changes, as we want to make data models as Ontologies; it's the best design I can come up with so far.

And last but not least, we need some example process instantiated with all the MCP servers and skills used that we can use for the LLM's access to the various data and components that it needs. Like the whole haiu process would be nice to condense down to a simple python script or two or three instead of the whole big backlog, we need to skin this down to its core

I want to have an overview of how things work before we actually start so can you continue

## Reference notes (added by the recorder, not part of the statement)

- `haiu` is "HisQu AI Utilities", a dependency of OPA
  (`legacy/pipelines/OPA/pyproject.toml`, line 48); a review copy has about 53,000
  lines of Python under `legacy/dmw/datamodel-workflow/.local/review/haiu-main/src`.
- NRESE is the Rust RDF triplestore with OWL reasoning and SHACL in
  `Documents/OWL-RS` (its `README.md`).
- The v1 NER and OPA pipelines are `legacy/pipelines/NER` and `legacy/pipelines/OPA`.

## Answer to Q-12 (where mass-extraction LLM calls run), same day, verbatim

Yes the Datamodelling and the extraction can run locally, but the extraction runs will have to be done differently: The Extraction runs will first be vetted on a view runs, and then we might actually use an agent orchestrator that the user can call with a single call to properly set up the overall runs. After all its best if the agents can orchestrate themselves, and that is also in the terms of use, the user will just call the shots, after all its just an abstraction and the overall harness will help to navigate how to make the extraction as cheap as possible, using jsut the right model for each job while compacting and condensing context wherever possible. The overall workflow building is as much a result as the datamodellign itself.

But ofc, runnign with the own API keys also works. The thing is, we will need some safe space to store those per user without any leakage that is dangeorus

## Answer to Q-13 (collaboration and the agent comparison), same day, verbatim

the anthropic agent was like an agent that is in Slack, and listens to the humans. We need some interactive layer where we not only have commenting but also
- thread hand off
- users writing in the same shared threads
- and overall having the workflow support multiple users interacting with agents on such type of chat thread continuously
But the main purpose is still to model the workflow overall and be able to safe it based on what types of prompts are used. But also the talking aboutthe datamodel might be more loose, and it might not always resemble something worth to safe when its just the humans interacting, as a workflow process, maybe though as memories so we can reference those when something goes different directions

## Answer to Q-14 (what reruns when a Thread is forked), same day, verbatim

No it is just like a thread fork in ChatGPT, where you can recontinue that instatiated workflow but with othjer process nodes, and therfore opther inputs and versions of the rest of the artifacts, liek a newer datamdoel, or description of what annotation labels might be important, or a better compaction method in use etc etc or other skill servers, etc.

## Answer to Q-15 (what curating an output does), same day, verbatim

Asked with options (a) rate it, (b) accept it as data, (c) make it an example,
(d) promote its prompt. Johannes quoted option (b) and answered:

Kinda that but not always, it could also be a send back to do again, it is more like a reviewer on a git pull request giving feedback if thigns are not ready or merging it, or even scrapping it as redundant/obsolete or outdated or sth like that.

## Answer to Q-21 (what one review covers), same day, verbatim

A Review is only then necessary if something is cahnged that warrants a version change of any kind. Andd different processes might have different curators for permisions.
-> anythign that  gets a version system assigned by the operators7users of the plattform that gets made into a datable thing, may it be the process, workflow, the ontology datamodel itself, Fewshot examples for said version or just some annotation label list, it could all warrant a review

## Answer to Q-22 (reviewing linked version changes together), same day, verbatim

if the changes all appear all together they are reviewed together

## Reply to Q-8 (source of truth for the datamodel), same day, verbatim

We should instead of having Github as the sole object to push to, maybe have our own git instance we can control on our server, but maybe thats too much? What do you think on this. If it should be fully locally runable then wem ight as well have the git host option included

## Follow-up on Q-8 (built-in source control), same day, verbatim

i would like to just have some git like source control build in with the collaborative stuff too, after all we need things like comments nad issues etc too so that is kidna an issue for us. Is there an easy version for this to set up? free? or should we implement that ourselves, the git features we need are fairly limited and we ave have UI for those anyways

## Decision on Q-8, same day, verbatim

So yes we take it

## Answer to Q-9 (login), same day, verbatim

Quoted option (a), "DMW's own accounts. Email and password, with invitations. This works fully offline and locally.", and answered:

We need thios but since the CQ Manager integration and other possible Software Integrations are integral part of the design (maybe we don't need the CQ Manager, as Competency Questions would be easier manged inside DMW? But who knows, you can take a look at its design too) we still need the option to have oAuth shared between apps so that they can live udner one hood and diectly transfer data with one another and have a shared authentification system

## Answer to Q-23 (competency questions inside DMW), same day, verbatim

(a) then, we already have SHACL and we will need to probably have some way of also checking CQs later as SPARQL against the datamodel built

## Reply on Q-4 (check engine), same day, verbatim

Quoting Claude's lean "(b) moving into (c)", Johannes answered:

I lean towards that too, however maybe we can use something that actually supports reasoningtoo? Like konklude on its branch + oxygraph or sth?

Follow-up message, verbatim:

or just hermit or openllt

## On Konclude and NRESE (Q-4), same day, verbatim

Konkldue: I got in contact with the author you can check my emails there i think the correct fork is tracked by the nrese project for reference too, not sure though. But the author of the conclude andreas steigmüller sent me some idea and reference. But honestly, on many things we are already even on nrese so its only a matter of time to be able to use that :)

(Recorder's note: the emails were not opened, under the privacy rule in AGENTS.md.)

## Constraint on Q-4 (no Java, low memory), same day, verbatim

We don'T want Java if possible, anythign thats RAM hogging is not possible for us, so thats why we leaned towards QLever isntead

## Decision on Q-4 and question about ROBOT, same day, verbatim

well ROBOT is nice, so what could we do if we needed somethign like it? Is ROBOT compeltely repalceable by NRESE in the future? If so can you give me a target list of checkpoints it must reach first?
in a markdown block:

But for now we can probably live with your proposed solution yes

## Answer to Q-6 (what the connector runs), same day, verbatim

look at t3 code, i just want something that works in the way like t3 code for the connector for the thread management overall, is that hard to do? i don'T need all the brimborium like context hand off i just need the barebones functionality really

Follow-up message, verbatim:

and the API keys i would like basically added on top and then the route be choice

## On provider traffic and Q-24 (agent permissions on the PC), same day, verbatim

-> the connector and all needs to run from the users PC so the Users IP actualyl connects to the Providers servers

And for the questions: That should be configurable by the user: Configurability is a big plus here, and having local workspaces set up can have huge benefits for some actions the agents can otherwise not do as they don't want to do data accesssing o nthe server. We sutill need to check that the users udnerstand the models limits however, so it must be fairly assessed which tasks can be done with which models

## Answer to Q-25 (assessing models for tasks), same day, verbatim

both but honestly, we first just need to sort not to have non reasonign models to do reasoning, non text models to do text, or any model that can'T interact with MCP or skills to use skills. We just need to sort on raw capabilities first

## Answer to Q-19 (who runs the agent in a shared Thread), same day, verbatim

shared threads need to be shared by a host, so the host runs it, and it becomes offline/saved and only pickup possible for people from the cloud/server backup -> that is a fork however and not a shared thread when its offline that runs live. So yes, we need to route that properly, so that we don't get data desyncs

## Answer to Q-26 (hand-off and the host role), same day, verbatim

Both possible!

## Answer to Q-19 (when the agent answers), same day, verbatim

yes (c) with (b) as default

## Answer to Q-20 (what becomes a memory), same day, verbatim

i was more thinking of just a bunch of threads in the history that can be searched and found and references to other models/agents by skills or mentions

## General guidance, same day, verbatim

Given in reply to the question confirming that API keys are stored only on the user's PC (Q-17):

less fragmented overall components are probably better

## Answer to Q-17 (storing API keys), same day, verbatim

so yes ofc we can keep keys locally with the option of the user storingthem on their accoutn keychain hashed, encrypted on the server

## On key storage and the level of detail, same day, verbatim

it should be state of the art, i believe those questions are already very detailed right? Are we still focussing on overall intent, goal and design?

## What must never happen, same day, verbatim

Asked with candidates: evidence getting lost; results that can't be traced back to their source; leaked API keys; failures nobody notices; a merged version changing afterwards.

well evidence getting lost and nontrackable results are both two sides of the same coin.
- we need both provenence in the datamodel
- we need the whole process itself being FAIR and following FAIR rules
and the other suggestiosn are also obvious i think: But  the last two sound weirdly written, the failures that nobody notices, thats more like we need a consistant error model and no hidden swallowed missbheaviour
and a merged version changing is not about the merged, its about v ersioning: Versions are fixed and should be always enough to satisfy FAIR so FAIR is really the key here

And first and foremost: The DMW should not be hard to use: It is atool at the core designed to make it easier to use and actually better than the standard way for designing Ontologies

## The standard way and DMW's approach, same day, verbatim

Asked what "the standard way" of designing ontologies is today and what is most painful about it:

Well it is not about my team: It is about the industry way: Which is mostly XD (Extreme Design) and the top down method is hard for domai nexperts as they often can't figure out how to get to the Competency questiosn or be happy with being complete with what they want. They want to work onthe data and discover what can bei important themselves, thats why we offer this constructive two sides aproach wehre w capture Intent of the Domain experts with the Competency questiosn and give them tools to actually work their way up from the Data

## How to notice DMW does better than XD, same day, verbatim

Well, they first and foremost can work alongside their own workflows, that the usually apply for answering research questions, then fit that to the datmodel, automatize it and extract data on large scale
-> this comes naturally when also makign sure they are consistantly doign these with the existing standards and datamodel mopdules already there and set up to be satisfied

But what we need to make sure is, that we don't overdo the corsett type of thing where the users are locked into exactly one workflow, that would be too strict and we would loose to standard LLM Chat Apps immediatly. The main selling point from the designers perspective is the collaborative one, where its now possible to not have One human expert Ontology Designer do everything and be the bottleneck to the scalability of Ontologies, instead the system gives you a proper way to do this process of putting consistant ontologies together, and apply them right away to see if it is actualyl working as intended and also giving feedback over what was already decided that now is conflicting, to desicde and maybe discuss togheter if that is a good design or bad design choice when a change comes in. With ofc someone to review and approve it ultimately, but the permission system needs to be flexible enough that the admins can decide who does that

## What DMW is not, same day, verbatim

Asked with candidates: not a full ontology editor like Protégé; not the place where finished data is browsed and queried; not a general chat app or coding agent; not a document management or OCR system.

well, protege is another thign to use, but hoenstly proteges main fucntionaliteis shoudl all be part of the frontend in the end, so the underlying backend fucntionality ofc needs to be there
-> the DMW is also an annotation tool if you want it to be

In the end it is hard to differentiate it from any of these that you named, it conencts with all of them and somehow even integrates some of these on some level, what it is not is a tool that can do processes for everythign for every source, its specifically a workflow creator and user for creating datamodels from textual sources that are documents that have some similarities among them

## From v1: keep, drop, change, same day, verbatim

Asked about seven candidates from the v1 retrospective: 1 one recipe, one runner; 2 frozen preparation; 3 exact references; 4 provenance from recorded facts only; 5 TBox, shapes and CQs versioned together; 6 usage reserved and settled; 7 the UX.

these stand as they were stated so yes to 
1, 2, 
3 i am not sure what you mean with, but the soruce can ofc be updated too. The Overall version of the document corpus is also a version. But it mostly is the same, and we will only have to rehash what is changed. They version + the ID would link the source and it can be hierachically split, like the RG for exampel has documents that are then split into head and subentries where its all one petentenvita, and head + subentry pairs are basically the summary of an actual document from the source that has ome sort of impact. And we should let the user be the decider what kind of segmenting and referencing they need, they are the ones shaping their workflow.
4 -> yes! and we have a good ontology draft for that: The one that we have in the core brnach on the ontology-development repo (might have been revisioned/slightly fixed already with a PR)
5 yes please, where combined7linked versions make sense, we can combine to one instead, would even argue even the few shot examples if we have any might be also versioned with the ontology, cqs shapes and tbox togehter, where we need to keep in mind, that we want to use some sort of lazy storage wehre we do git style of changes stored rather than copying everything (i would hope the whole versionign can be done through something like git)
6 we should have metadata where possible yes
7 We have the Frontend and don'T touch it, the problem with doign frontend right away is lockign in too early to a specific design. I would probably expect at least
- Threads
- Workflows
- Ontology
- Source
Be views that we need, and in different combinations, and their interlinkage work too. But i am not sold yet that we can finalize that first. Especially for the intuitive way. What just needs to work is at least the frontend we have now with added threads and workflows conencted, But we can do that ocne we rebuild the whole backend without all that tech debt and with properly split concersn and properly components and performance intensive stuff being redone in compiled rust or sth better than jut plain python. But overall we might use pyo3 or sth for that. In the end it needs to be just good code quality, state of the art minimum and we don'T want to reimplement everything, where we can use good opensoruce solutions without lockign in too hard on huge dependencies we should use them, like for fronted display of the workflows we could use react flow or sth like that. But overall we want the dependency lockin always be somethign we can isolate, somethign we can component wise swap out, no ahrdcoded defaults everywhere, just configurability to the core. Thats also why we had multiple languages and the different deisgns, so we can make sure the app has centralized proper management of those systems, but that should be at least the standrd for all such systems that penetrate throughout, so we can make sure its instead properly referenced and collected, condensed centralized per concern so its easy to understand, fix or even swap out

(Recorder's note: the `core` branch exists in HisQu/Ontology-Development. Open PR #68 "Fix Benefice domain reference" from branch `coreApplied` may be the fix he mentions. Not yet confirmed.)

## Review of the requirements draft, same day, verbatim

i want an MVP built soon, so i would like that being the target next

Here my answers
> FR-DATA-5

Yes forward and backward is a must but we can omit the connection to research space and have the forward conenction built for now, we ll just need to make sure if its easier to just plug it in correctly right away to do that, else we need to make sure it is not so ahrd later on

> FR-ACCESS-2

Ye that is a must too, we need the ability to have some sort of auth system that can connect especially locally with other apps to make the whole setup easier for everyone, and just share data in one space together

> FR-MODEL-5

For example for the consistency checks alone and SHACL as ell, we need logical checks, so reasoning is one way to achieve some parts of that, so yes that is a must
-> but ye if its out of scope for the MVP we can find a good solution how to add that later maybe with NRESE but we need at least basic consistency checks from some connected tool or reasoner 

And ofc we need to have if we have somethign liek that, clear bounds for memory footprint in case the app woudl otherwise run out of ram we need some clever design/effcicient internal scheduling, wthout any overhead, but ye maybe thats also out of MVP scope, jsut make sure its not too hard to add later!)

> Protégé's main functions in the frontend

Yes later, we have already good chunks of it in the existing v1 frontend from patrick on the dev branch

> Annotation

That is just one formed out instantiated workflow process and havign annotation export formats would be something we might offer too, annotations are a core feature however for any type of text corpus work so we should have the tooling build in to support those types of process steps!

> Mirroring to an external Git host

Well v1 does that already so yes that is a feature we should have anyways and we should be able to replace v1 later so we should be able to have both the git local stuff and on the server as well, and also mirroring that on the server with a github instance and proper linkage with customizatability ofc again at the forefront for the design with differentiation of concerns!

> FactGrid export

Well that is later, we don'T want to hardcore for factgrids data model so the export functionality to research space should cover the parts that we need anyways

> Final views, T3-style overview, React Flow

For the MCP Mockup we should reuse the existing frontend and wire that on top, and make sure we have a consistent overall look at the existing frontend to see what can be improved for intuitive like a UX designer would look at it from the users perspective to understand how you work with the App

> FR-VERSION-5

a conflict is something that does conflict with the datamodel first and foremost, that mostly applies for the fewshot examples. I think that can be mostly just said for: A class has changed that was used or something like that, we need to properly work that out when we get there, but for now we should just mark any changes to the datamodel, the main core version, trigger a conflict check for exisitng stuff that is connected, so that people can review that, and we can maybe find out what the schemas/patterns are for what actually counts as a conflict vs. what is just an empty checkup. Maybe you have already some good default ideas for me on what to mark conflicting by a good choice in design
i am trusting you to also come up with some good solutions throughout the app design whiel implementing!

(We can ofc discuss more later, but going deep on a narrow design decision now is often worse than finding the best solution that fits when we get to that problem!)

> FR-CORPUS-2.
correct

> FR-THREAD-5

Yes and ofc we need all the linked infromation versioned and FAIR (so reproduceable) The linakge of the systems is one of the core engineering components and design challenges!

yes and yes to the rest, let's go

## Approval of the architecture decisions and quality bar, same day, verbatim

yes go ahead, even if it is an MVP, try to properly do the thigns, the first time, don'T slack, top quality for code, and we want to already think ahead and make space for the thigns to come in the MVP it is not an MVP for how to get the fastest thing out, its an MVP for completion of making the architecture and system design properly. If you think python + fast API fits that, sure. I would say we need soemthing robust, we had so many desync problems in v1 we probably want proper handeling of status stuff and have statless where applicable to not recode or dublicate code in any way, we want to properly have differentiation of concerns and actulally care about the code to be strongly typed and explicitly named for any fucntionality. Tests for the crucial parts, not efor thigns like is 1+1 = 2

THe thigns that matter the most are the most important to get  right :)

## Answer to Q-28 (frontend changes in the MVP) and code organisation, same day, verbatim

Quoting options (a) "Only remove broken parts and wire it to the new backend" and (b) "Also make the structural fixes the new views need: a route per item, a data layer split out of the 1,073-line App.tsx, the error model, and the EN/DE fixes. The look stays the same.":

both!

Also try to get the files under 500 liens where applicable and more modular. A folder with 20 parallel files is often overflowing and not organized enough. You are allowed to fix/reduce and condense code where applicable as long as the functionality still works and the code is cleaner overall!
