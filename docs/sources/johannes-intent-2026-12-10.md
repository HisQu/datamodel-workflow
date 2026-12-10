# Johannes's words, 10 December 2026

Recorded verbatim from the orchestrator thread. Times are Berlin time.

## Live data steps, the paper and his credentials (00:44)

Answering "Load the process ontology project on live. … Please reply "go" and give me the e-mail of the account that should own it":

> Yes do that for me i ll start work tmr but get everything done for me that needs to be done for the paper pls its of utmost important dont get blocked i grantyaou permission to use my credentials till end of next week

Answering "Make Daniel a curator. You do this in the app under Project → Members.":

> You can do all those steps for me

## A Neon reviewer for the paper (01:42)

> you may also use one Neon reviewer to check everyxthign we have so far for the paper and iterate on what it may find

## The class hierarchy: no uncontrolled growth, unified properties (11:09–11:10)

Answering the briefing's line "Every workflow, step definition, prompt, skill, tool and rule is an item with fixed versions.":

> i thought we have these all under the artefact subclass? can you explain to me the hierarchy how thigns are modelled because i don'T want wildwuchs and want to make sure reasoning over the stuff is actually possible by unified properties where it makes sense

> ok becuase in the graphic i did not see Artifact

## Imported ontologies in the data model view (11:11)

Looking at the process ontology project's data model on live:

> in the DMW i don'T see the used ontologies like prov-o and p-plan? is that a bug?

## The top of the class hierarchy and where its reasoning lives (11:14)

> weird that so many classes sit right under entity that is good design? Like where do i have the reasonign for how its designed, can you give me a rundown i can defend or tear apart, because i don'T see item here either and waht is an item thats not owl:entity

## Fix the ontology's shortcomings, have helpers look for more (11:16)

After the rundown of the top of the hierarchy and its weak points:

> pls fix all these obvious shortcomings, have subagents check for more and bring them back to me if they need decision otherwise fix them, we have good ontology examples all aroudn and best practices, we would look like clowns if we publish this
>
> I thought that was CLEAR when i asked for making this paper ready, aparently it wasn't. You may also use neon for suggestions and checks on what we can do to improve the state inside the DMW, how it is built on the Process ontology and how the ontology is built itself will streamline and make the whole process defined, that is the point of this ontology

## Import, don't redefine; industry-leading ontology design (11:18)

Sent while the helpers for the word above were being briefed:

> and other things are definitely we need to import not redefine stuff that woudl be a big yikes otherwise, as it is not by best ontology design standards, i expect industry leading ontology design standards and make sure to pus hthe implementation around and question is, until it will fill the roles it has, and it gets more robust!

## Versioning in related work, and whether we reuse it properly (11:35)

> how did viewsari do this, what other ontoloies are ion related works that have the versioning idea did we reuse the concepts properly

## A unifying layer above the specific properties (11:37)

Quoting the briefing's line on `pins` and its subproperties:

> And can i ask about what it uses directly, as a top category over al lthe subproperties like usesDefinition etc? That would be necessary no, like some unifying layer of the higher level concepts that bind thigns together, cehcking if they already existed in the top level ontologies, check if NEON can give input on these as its usually good in abstracting

## Entailed statements outside the checks (11:41)

Quoting the answer "The graph states only the specific property (usesPrompt). The general pins statement appears only where the reasoning rules run, which today is inside the checks. A plain SPARQL query elsewhere has to walk rdfs:subPropertyOf* itself. usesBuiltInTool is not under pins.":

> Is that industry leading design and if yes explain else fix

## The decisions are the orchestrator's; the implementation follows the ontology (11:50)

Answering the three provisional answers to the imports coder and the open question on the six-family property layer:

> The main thing is with you to decide and we need the implementation to follow course without breaking user space
> In the end the implementation is just installation of the ontology if we do it right and we ll just need to imagine the full force of that while we so just build the core considtantly

## History links for dataset packages: follow the leading standard (14:22)

Answering the one stored-format question of the ontology work (state each dataset version's predecessor and family either in a catalogue beside the package, or inside the package through a new writer version):

> pls explain what industry leading stadnard woudl do, then take therecommendation on that

## Tell him when it is live (14:23)

> let me know when the updated implementation is live and the ontology is navigateable in the DMW online so i can review it again

## Nanopublications (14:24)

Quoting "Nanopublications: a published assertion never changes. A newer one says it supersedes the older one.":

> i think nanopublicatiosn would be the way then
>
> What do you think?

## The abstract must argue, and reach 5 of 5 (15:12–15:18)

On the abstract's "an established benchmark with nine core provenance queries":

> Established where?

On its last sentence, "Historians use DMW to build a knowledge graph from the Repertorium Germanicum, a reference work on late-medieval papal registers.":

> This sentence also soudns like a lazy addon, how are weactually arguing, whats the main argument for the abstract, that we present in the paper, somethign that actually is actionable and presentable then in the paper, the abstract will set the tone for us to deliver

> we need a 5/5 on all review categories fro the abstract else we ll not submit yet, can ou get that done?

> do we present a benchmark ourselves, is that a benchmark used elsewhere, what is the actual problem we solve with this part, do we solve a problem, like we need to make sure we are on point 5/5

## Licences of the held vocabularies (15:29)

Answering "to show PROV-O, P-Plan and SKOS with their real definitions and to reason with them, DMW keeps an exact copy of each file in the ontology's project. [...] licences are yours, so I need a yes from you" (recommendation: hold all three, unmodified, with their notices: P-Plan 1.3 under CC BY 4.0 as its file states; PROV-O and SKOS as W3C namespace documents under the W3C document licence), he quoted "and licences are yours, so I need a yes from you." and wrote:

> Yesa

and again:

> yes
