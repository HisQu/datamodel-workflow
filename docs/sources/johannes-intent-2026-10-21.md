# Johannes's answers on the morning of 2026-10-21

**Source ID:** SRC-JOHANNES-2026-10-21. **Date:** 2026-10-21.
**Context:** answers in the repository chat to the morning summary of 2026-10-21 and its
follow-up (agent features, project API keys, the course, the start package, the bridge,
tool approvals, the curation page, ADR-0022, OMQ-7, Q-122 to Q-130, PS-13). Each answer
follows the quoted passage it replies to. The research reports for R4 and R5 came back
with this message (`docs/research/2026-10-21-r4-r5/`).
**Status:** Johannes's own words, recorded verbatim. Not edited, not interpreted.

## Verbatim

On memory (Q-20):

> Coming back to that decision we should revise it a littl: I wuld like the ability for keeping some memories but having some cleanup runs of those that were not used for a long time and having a process built in to clean them up, or even if they were used recently we need to be able to see their cataloge and also for the user to clean them up. That way we can shorten the load on the reading threads process, and that is only an option for things that we definitely need verbaitm from a thread. The systems work complementing each other

On skills:

> Is that something we are expected to build through DMW? I would like some core DMW Skills to be shipped with the app that go beyond inspect model, list skills, read skill or dmw authoring, Anythign thats 100% necessary for the app to actually work effectively and be scaleable should be included right from the start so get on it and take good eeferences from pstack to see how skills could be made, a skill make skill and such and a verification creator skill are probably something basically anyone would need right? Or something to propose vocabulary changes for the DMW to build on your own DMW-Project internal vocab for you own workflows etc?

On the dedicated profile replacing the user's own agent setup:

> I am unsure if thats the call, don'T we want our skills to extend the users choice, just like in T3 instead of replacing everything? Please check the implications and make a good recommendation

On D-1 and FR-CONN-3 (provider keys):

> Yes i revise that decision now. I saw the need for it. But it can only be setup by an administrator who has those keys and the server can only call through API keys not through a conenctor, thats the difference, that way we have no trouble with the terms of service and the app stays functional from the browser at demo stages or for first use.
>
> -> we still need the keychain on PC ofc for people to use. And the keys in the cloud should only be useable for elegable users that were signed off for key use permission by an admin, that way we can make sure the budgets don't get overrun immediately

On KISSKI:

> I believe that is exactly the case for the one supplied right now, which was mandated for this use anyways

On the server calling providers itself:

> Then can we serve those users anyways that want a quick demo and get approved just for that? Or do we rule out that usecase alltogether, like a free tier somehow?

On the Gemini free tier:

> We are fine with them using this data its just historical data and userdata here that actually would be nice if they improved their models with

On the course and the user stories:

> I think it is a good point to start on that to imprint the user stories with it and also test the app in those ways to see if all intended functionality actually works, when writing it includign screenshots 8cutout for the explicit element to use) and such would be nice, so we can have the guide be friendly to any enduser and be supplied as html webpages -> we can have those then included on the starting page or through a link on the profile and open in new tab/window so they can be used alongside the main page if necessary
>
> -> it will decrease the burden i have when i now try it out myself (and we can revise it once more once all the changes are in that come then afterwards from my reviews and usage of the DMW)

On the start package:

> If so, can't we make the install package not contain any projects, and have the install isntructions also isntruct how to load that project into the DMW, that way we can make sure the conerns are differntiated where they should be

On the old RG core `rg:`:

> I am unsure what this should be, we already said we would work with the agreed upon state that Daniel had committed as 0.7.0 and 0.5.0 and the refering other parts and modules alongside it he marked as draft and no old core ontology like 0.1.0
>
> And we would have one DMW Ontology too right? The vocab used for the workflows that can be extended, that we published? That is missing in the listing of 5. maybe i am missing something?

On the RG extension `rgx:`:

> Sure that are thigns you propsoed during workign with the DMW right?
>
> after all we need to make sure the foundation for the RG Project builds on Daniels draft, the DMW has its own extendable vocab that can be extended by projects in their own namespaces for their own workflows and the **Historians' taxonomy** (v1 categories) are only a reference item for the RG workflows as a data that is frozen and can be accessed by the tools and skills set up for it so the model can directly search it/find things useful to it and make sure that we don't duplicate things, so the tooling for the models here is the main factor to getting that useful, rather than overloading context with 150k tokens or what we have there

On tools and the sandbox:

> Why is it not a sandbox? Shoudn'T we jsut have a sandbox set up for the workspace for the DMW that woudl make it so much easier

> Yes but in the workspace of the DMW for said project right?

> I approve the tools present but i am unsure: if i see the proper workflow graph that shows how tools access resources with the properties for them, i can then judge if they are handled the correct way and we actually have efficient context management, which should be something for a priority for the DMW; its kidna one of the main selling points of it

On the curation page:

> I would like theright column as well as the left column be collapsable jsut like the left column on all the other pages
> -> and we need to be able to split view on all pages to have two pages at once by our choice so we can see for example the source or the ontology side by side with the decisions, otherwise we might be unable to make the decisions on each of the pages without the right context available to us

On the thresholds (0.80 / 0.85) and the field defaults:

> I accept

On what the curation page has not built yet (presence, review requests, label lists in review, bulk actions, the inbox sections):

> Whats holding us up?

On "No splitting a change set":

> The approval is done in one bulk you mean? Or what exactly i don'T see the below yet, please not too many forward references its hard to follow then

On similar few-shot examples (vector plus keyword ranking, fused, top 3):

> Not sure what that means, Few shot examples were never selected by keyword ranking as far as i know. Wasn't there an established process in the embeddign repo for this that we reused for it as reference for the process step that was built? Maybe something has gone wrong here please investigate

On the optional plan step (STRICT and SUGGEST):

> This was overrules we said earlier, maybe you missed it to write it in the spec, that we have two workflows that we need to set up. which are partly the same, that is also a test of how we can efficiently store derived workflows overall, so that its easy to find them linked with the internal vocabolary:
> - the first workflow and most prominent use case of the DMW is the build out of the Datamodel, it basically works similar to the suggest mode where we actively based on the experts input on what they want modeled, say they picked a few regestas or petentenvitae or whatever and want to check what is missing for modelling them in the current data model, then they can use those as the starting point and model them with this workflow and suggest terms, and consolidate those suggestions, create CQs with another workflow and so on.
> - And the second workflow is the step where the datamodel is complete and we strictly only extract terms and modeled data from petentenvitae by actually batch running the same kind of workflow that was run perviously for creating the model. But here we might be able to make efficient use of caching and have a bunch of vitae extracted together and modelled by multiple steps, no new suggested terms, and only the ABox extension. The overall Ontology will be modular anyways, so we can make sure those abox entries and also then referenceable few shot examples actually get properly stored and reviewable on their own if necessary, as i stated Daniel proposed some ABox review interface in the issue he presented on the datamodel-workflow, i hope you know which i mean, it is the most recent one i believe, you can check again if it was missed in the references for the spec
>
> If you now feel like the spec missed this, we might do another interview/question round with me, but otherwise make sure to follow the spec!

On the ontology-move answers OMQ-1 to OMQ-12:

> Some of these seem to contradict my intent, can we sort those especially again and discuss them once more

On ADR-0022:

> The important part is, that we only really need to checkout what we change/work on, we can still keep frozen stuff in the database like sources to access that way we won't download multiple megabytes of data every time we open the DMW, an efficient design would be advised that also builds on the strengths of gits source control, we can have the requirements then also mapped in its own requirements_sourcecontrol.md and hand that to the nrese agent to check the source control implementation can match those and even make it more efficient

On OMQ-7 (where RGO decided differently):

> Yes we candiscuss these with Daniel but i need reasons why they might be different and why we don'T take daniels proposed ones?

On the OMQ-7 change set for Daniel:

> We can do that as an MVP 4 case for another demo with Daniel thank you!

On the RG VI 02029 head question and the OMF findings:

> These need to be properly explained for that demo in a demo file so i can actually confront him about it properly and have being educated about it first
>
> (the research prompts are no running in the background)

On Q-122 (where a source's primary copy lives):

> We agreed earlier to set up our own git in the DMW and have Github only as a mirror for backup but not to mirror every change but only once in a while so that we can be sure its there and accesssible to outside, would probably mean we do a new DMW-data repo under hisqu for all hthings realted and sort it with subfolders and branches for the different checkouts we handle and projects. Need to properly set this up so githubs computing and rate limits wont be exceeded

On Q-123 (what a cloud workspace is):

> One project is one cloud workspace, users can have multiple of these attached with them, and workspaces can have user specific data as well. Ofc the Projects can be worked on by many users that is the whole point, and the merging, syncing and so on has to be done through the source control mechanisms, and it must be easy to adopt each others changes. I thought the discussion feature was built around it, or is that missed so far?
> -> collaboration is one of the key aspects of the platform after all!

On Q-124 (whose connector runs an automatic source update):

> Yes the curator can can do the final nspection and merges only, that way we have the inbox of changes incoming for them prepared and it will be easier towork liek that, the users can work on their premerged states and propose merges, and the curator works just like the one with PRs for github can send the changes back with comments or accept them or even make small fixes themselves, all ofc recorded with the provenence that produces so what changes were made by who, and those being squashable on the final commit so that we don't overload the ontology in the end, by a useful way that still preserves the information functionally and by a good standard that can be expanded to the actual changes graph again later if necessary

On Q-125 (where DMW's Git host runs for MVP 3):

> That is untrue, we already have all the texts published they are on RG Online and we work directly with the DHI so they are already giving us permissio nfor this, we can have that all setup on the server. Its only a technicality, so the server being able to premerge stuff for  user workspaces that need to be synced makes a lot of sense no? Please find a good solution here, don't get blocked by stupid studfff that does not actually block us

On Q-126 (segment text in exported source graphs):

> I would say it needs to either do that or link to the source with a published source. I would have assumed the source graph will jsut carry the full text for each Petentenvita with their hierarchical subproperties and it all being referenced in the graph directly. We can still omit and push that outside the graph later if necessary, but that i feel like is the msot convenient

On Q-127 (building the ResearchSpace side before R4 and R5 return):

> The research came back so we don't need to wait for it for the research space set up

On Q-128 (the ResearchSpace write token):

> What ever is the performant and most easy and less tiresome (jsut any good smart) fix we can do!
> -> just make it work :)

On Q-129 (which types people edit in ResearchSpace):

> For now sure we can limit it, but isthere no generic way to just make it everything by default with a generalized approach for the form that gets setup autoamtically?

On Q-130 (splitting a change set during review):

> Ah here we are now. The change set of what though?

> I like that proposal lets do that we can work on it later if we find it inadequate

On PS-13 and its exception for imports:

> I don't udnerstand this, i might have missed the part of the process being explained. Because this alone makes not much sense, i would have expected it to be as intended as i explained for the different parts above with no problems if there are conflicts in the ontolgoy and extensions if they are not to the referenc vocabulary. Its only referenc for proposing new terms in cases where we actually propose new terms and if they are new we can ofc also make sure we don't fix some hardcoded behaviour that wasn't intended

On what to start:

> i llwait on that until the list has been cleared and all that has been resolved, before i set up anything. That way i save some work and i have plenty time till after noon

> From my perspective you can decide best what to work on now and please go ahead and set it all into motion

## Follow-up, same morning, verbatim

On the old RG core `rg:` and the bridge:

> Good yes, we are still in the early prototype stage its ok to throw everything away occasionally with looking forward though we ll build on the source control to handle such cases of upgrading core components and versioning should cover this rather than a bridge to explain things. All runs should stay fine then, as old data can then still be referenced from an older version. Does that make sense? That way we will have to work up the contradictions through the processes in the DMW itself rather than hotfixing it from outside, that makes also the research cycle and processes more complete and FAIR

On a sandbox for tools:

> Ok but the set up needs at least the toolign you would expect for those programmin jobs like rust python and lua possibly and maybe the ability to extend it, if necessary, is that hard to do?
>
> If we need containers then do that, i am not sure though, maybe you can check what solutiosn are the msot lightweight and fit for the job and give me a research tasks for it i can defer and give back to you before you make final decisions on it
>
> -> we want something that is industry standard enough and also swapable enough later that we don't have a bad feeling about it. Or we do it just like T3 code does it

On approving tools at the connector terminal:

> I am typing yes here, i am unsure why i need to do another y somewhere else?

On collaborating on unfinished work across PCs:

> How long until that is in?

On the three revised ontology-move answers (OMQ-11 drop the bridge, OMQ-3 re-run the build-out Workflow instead of carrying classes over, OMQ-2 the FCO mapping as RG project data):

> i approve your 3 suggestions yes! Make sure we clean up after ourselves in the spec so no poisones stains remain

## ADR-0024 and ADR-0025, same morning, verbatim

On ADR-0024 (ResearchSpace sign-in through Ory Hydra in front of DMW's own accounts) and ADR-0025 (each ResearchSpace edit becomes a reviewable proposal in DMW):

> Approved :)

## Tool approval, same morning, verbatim

On an approval page served by the connector itself and approving a whole reviewed library version in one go:

> Tools built should be approvable easily, maybe even autoapprovable but sure you can also do such a process i approved the ones we have so far

## Server keys, batching, memory, profiles, source control, same morning, verbatim

On moving the API tool loop into GTA:

> If thats the best choice for non redundancy yes, we may do exactly that!
>
> Also we can assess if python is a bottlneck anywhere and if so bring that to my attention so we know if we need some replacement for thigns that are performance intense

On batch size in the extraction Workflow:

> Needs to be configurable as you suggested it depends really on the size of vitae, for some it might even be best to split the vitae across middle or in three parts where each gets the head appended fo the extraction and some reference material of the runs before it, it could be its own workflow process step to assess that actuallyfor the batching. That woudl make a lot of sense as it needs to be manageable by the agent who does the work and they vary very much in length and complexity

On who creates memories:

> I think both can be valid, how does T3 code or Claude or Codex handle this, find out whats state of the art, implement that!

On extending the user's own agent setup:

> Yes i already wrote that as spec so yes accepted

On source control (ADR-0022 and the requirements):

> NRESE is the OWL-RS Opus thread in the Harness project.

> I find all of those acceptable, you can ofc also check for industry standard design patterns here where applicable

On the effort for server-side keys (ADR-0023):

> How can that be that much effort? I thought we had most of the groundwork layed out already, it should be a simple fix/change and routing thing, if its complicated find a smarter solution! Or popose somethign that just works out right, we had already models routed with API keys directly fro mthe server on the v1, not sure why its so difficult to replciate with all the groundwork we have. Or is that somethign else holding up?

On the Gemini free tier and KISSKI:

> Both agreed, we only have this for research purposes and the gemini free tier people can bring themselves with a little guidance. So we won't have to provide that for the website ourselves.

## "si neutri" and building on Daniel's versions, same morning, verbatim

On keeping "si neutri" as its own provision form in the re-run until Daniel answers, and offering Daniel a single "provision form" list (simple, nova, si neutri, si nulli):

> Yes i agree with your assessment but we should strictly build on 0.5.0 and 0.7.7 version for now and work on top of that afterwards, we can have the proposed changes though in the dmw itself for review ;)

(Orchestrator's note: Daniel's pinned commit `d084bada` carries RGO 0.5.0 and FCO 0.7.0; no 0.7.7 exists in his repository, so this is read as FCO 0.7.0.)

## Skills: missing tools and the process assistant, same morning, verbatim

On building the missing pieces (an MCP tool to read a change set, a way for agents to search DMW's own vocabulary, a field to type Workflows with project vocabulary terms) and on letting the general process assistant propose shapes, competency questions and ontology modules itself (every proposal still reviewed):

> yes and yes

## Python performance, same morning, verbatim

On whether parts would be more memory- and CPU-efficient elsewhere (preliminary answer: no rewrite of the Python server; move SHACL checks from pyshacl to a Rust engine, rudof now or NRESE later, behind the existing check contract; fix the heaviest loops, term matching, the corpus diff and seeding, by algorithm and batching rather than language):

> Also any idea on the python botzle neck question, would we be more memory and cpu efficient if we d done some parts else where and is that worth the effort

> Please get those in order as well i approve the suggestions

On pyoxigraph (RDF storage and SPARQL) and `reasonable` (OWL 2 RL), both Rust, in DMW's check engine:

> Can also assess if this could be replaced with nrese to be more efficient

## NRESE check-engine A/B harness, same day, verbatim

On adding a bounded A/B test harness (DMW's check engine against NRESE over HTTP on approved RG exports, RL-parity and DL modes compared) once the SHACL engine work lands:

> I approve

## Signed reviews before automatic approval, same day, verbatim

On whether signed reviews must come before anyone switches on automatic tool approval (until then, the local page, one click per version), the curation page's remaining parts, and the unverified "Approve on this PC" button:

> Yes to all the recommendations
> We move forward

## Server keys: the server host, who pays, GTA, same day, verbatim

On whether "the server as a host" (the connector protocol run inside the server, admin-held API keys only) is what was meant by "not through a connector":

> Yes just ment as connector running on server kinda, but you can set it up responsibly

On who pays in a shared Thread (the Thread host's grant pays for every turn today):

> Can we make that a thread setting, but really we can't have that because we need to make sure the client sending the message pays or its from global pool. Because otherwise it is against the TOS and we can get banned
> -> so configurable for those services where its not against ToS

On pushing the GTA tool-loop branch:

> The dev branch of GTA is all yours take it and use it you can merge there too

## Tool approval and paid live runs, afternoon, verbatim

On running the RG extraction live, which needed the PC owner's tool approval and a paid agent turn:

> I approve the tools goddamnit!!!!
> And paid as codex sol agents in the app should be fine no?
> What's holding us up

(Orchestrator's note: Johannes owns this PC. This is his explicit approval for the DMW library's reviewed tool versions to run on this PC's connector, and for live agent turns through the connector with Codex on his own login.)

## Who accepts instance data, and deciding within a chain, afternoon, verbatim

On the orchestrator's two proposals: (1) in their own Thread anyone running an extraction reviews and accepts their own result as their working state, and merging into the project's shared knowledge data needs a curator of that data (dataset or module), not the curators of the producing step; (2) a curator may accept any version of a result's chain, the page says when a newer proposal exists, and accepting an older one closes the newer pending ones with a reason in the same action:

> Yes sonthe ux and this design needs to match, i accept the proposal
