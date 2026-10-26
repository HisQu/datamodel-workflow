# Johannes's intent, 26 Oct 2026: frontend (verbatim)

His words from the frontend companion thread, unedited. The decisions drawn from them are in
[decisions-frontend.md](../decisions-frontend.md) as `F1`, `F2` ….

## How frontend decisions are passed on

> accumulate decisions before elevating any to the main orchestrator, i ll sign off on that :)

## Projects page and the grid icon (F1)

He asked what the grid icon next to the project dropdown does:

> i wantedx to ask what this symbol does […] On the porjects overview page and how to get to this view regularly? Where do i go from this view, what is the user flow?

After the answer (the icon links to `/projects`; options A: entries in the project dropdown
as in Linear or Vercel, B: a labelled icon, C: as is):

> Where is the main menu and how to come back to this page, when i need to, what would be good ui/ux for it
> -> and yes i take the recommendation on that the one like linear or vercel

## Quellen and Daten as one place (F2)

> i have now created a new project, first thing: I would like some way that Quellen and Daten is not like two pages. Why are t here two in the first place? I Woudld expect the import dialoge to be reachable through daten, you barely use it, it should not really need its own top tab/page
>
> And that button already exists anyways
> Maybe though i am missunderstanding something, so what is the difference between that dialoge and the Quellen dialoge, what Quellen are we importing there, is that sources for code?
> -> it makes it hard to understand
> Also how would a Dataimport work, do we have material, docs that are easy for onboarding to get through?

"That button" is **Neuer Datensatz** on the Daten page (his screenshot).

## Releases on the Ontology page, the section's name, and the setup card (F2 to F4)

His reply to the explanation that Daten is the output and "Neuer Datensatz" creates an empty
release rather than importing anything:

> Ok then this is missleading, and i would also not add a tab for that, i would expect that to be covered by the Ontology page and have a button there that says like export7or release or something, you ll figure out a good design for UI/UX and propose that to me then we can add that maybe to the changes wish list we are documenting here
>
> Quellen is a good term in german for the english sources, but i like korpus or Data or Documents more, Documents actually makes the most sense, what do you think
>
> also please review this card from a ui/ux designers perspective, what here is reudnant, what can be folded away and what makes sense. I would expect two options of import: Cloud (repo connection) or local
> -> and creating a workspace, is that really something for this view? Is that something the Sources panel should own? What is a workspace

"This card" is the card "Quellen und Arbeitsbereich einrichten" on the Quellen page.

## Releasing to a connected ResearchSpace (F2, F5)

On the proposed release dialog's third step, "**Where:** download, QLever or NRESE":

> And which of these would be connected to the researchspace, i would have expected we just release to a connected research space instance if there is one
> - and to be able to spin one up for our needs from the project setting, as it woudl run on the server right?

## Why a user sees the workspace and its mounts (F4)

On "**Projektarbeitsbereich**: creates the project workspace and "mounts" a hosted copy into it, with paths and an update rule":

> Can you explain why a user needs to see this or know about this, why is this not done passively, i want to udnerstand the ideas here

## Hosted source, mirror and connection; the target design (F4, F6, F7)

On the two forms "Quelle mit einem Korpus verbinden" and "Gehostete Quelle und Spiegel":

> I also don'T understand the difference between this and [the hosted source and mirror]
>
> I would have expected that we have our own git instance silently managed in the back, that we can create  a safe point from on the server. We have the ability to connect a git instance from the cloud, probably in the project folder that we can mirror our data and project workspaces to, privately by default, but owned by the owners conencted git account or organization. Thats probably a project wide setting
>
> For the Source itself i would have expected to be able to conenct either a cloud source repo, that is basically just imported from, we have no export flow back to it as far as i know? (We migth need to think about that if people want to makecorrection to the source data in our platform so that might become an option) Or we have it as a local folder to import documents from, for that we need a specified layout. And there should be a linked help articial from a DMW internal wiki/trivia page,that you might also access via a button next to the Projects button, liek a Help icon or something, or maybe in the Profile, maybe you can figure out a good UI/UX for that
>
> But i can'T really unerstand how  that is mirroring what is built here so far, how do we get to the target design, if that makes sense, else explain why it does not make sense if it doesnt

## Answers on names, ResearchSpace, the workspace, write-back, permissions and the backup (F1 to F10)

On "shall I record "Dokumente / Documents" as the section's new name?":

> Yes please

On ResearchSpace reading from QLever, and NRESE being a different store:

> We can remove the nrese or QLever entirely and just export to Research space, the user will know it runs on whatever triplestore abckend, thats our design choice we might later change the QLever out for NRESE then we don't want the user to Worry about how that is set up, that can be somewhere in the system design docs

On ResearchSpace's configuration being regenerated and restarted by hand after an export:

> That soudns complicated, i would hope the DMW can handle all the Researchspace connections seemless, it owns it as a frontend/export to plattform anyways

On export targets being set in the installation's config file, not per project:

> Is that realyl a requirement? If that is hard to do explain why

On ResearchSpace being started by hand with `just rs-up`, five containers:

> Good i woudl like it to just keep running and DMW handle all the interims of restarted components, no manual console input after that unless we power down the whole DMW itself. DMW shoudl also seemeless udpate for anything  is just frontend or easy to repalce backend parts
>
> Only then we achieve proper modualrity and ownership design

On "DMW's server doesn't start containers … It needs an ADR that you accept":

> Sounds like i just accepted and asked for the design stage of that :)

On "one ResearchSpace per installation":

> Yes ofc not more than one!

On the explanation of the workspace, hosted sources, mounts and why mounts aren't passive yet:

> Now let's do it right! Expl,anation top, just get it recorded as soemthign we should do properly now and UI/UX as reflected needs to match that
>
> on the questions we ll get to that in a moment then we can discuss them and i can accept a proposal or give my own
>
> Can you though make sure to check waht i already wrote as intent and answer the questiosn that aare answerable by it

On "No spec writes back to the original repository … Writing them back upstream would be a new feature":

> I fear we ll need that, so there should be some button/switch in the permission system and prov-o and process vocabulary for that, i hope it would not be a difficult change as the groundwork should be done by the amazing already existing backbone, if not, let me know. It should be default off though. And need to depend on the read + write git permissions of the owner who connects some form of access to the DMW: Also the help wiki needs to include that. So far i haven'T seen any ways to reach the permissions page or the help/wiki trivia (that is ofc nopt built so record that please) butthe permissiosn mut be somewhere, where would i find them?
>
> Iwould expect them inthe proejcts page. but i can't really get to the projects page yet. and the button being next to the dropdown is still confusing for me, maybe it can be next to the project switch inside the dropdown with like an arrow or like a submenu for the settings of the project. what do you suggest

On the path to the target (one import card with Lokal or Cloud, the workspace created with the project, the backup, help) and the "?" help menu:

> and i like your porposals here

On F6, whose backup:

> Where i decide C but you need to check how that is implemented currently, you can ask the orchestrator on it if necessary

## Sign-off: wiki, backup out of scope, permissions, settings page; hand over (F1 to F10)

On the help wiki having to explain writing back:

> The wiki jsut needs to be general overall wiki on the functionality of the DMW and have some good articles easy to read for humans and to understand how to use the DMW no fillers or edundancies

On export targets being installation configuration for security reasons:

> Yes thats why only one Researchspace for now. We can still work on that later if necessary

On neither backup being built, and DMW holding no credentials for outside repositories:

> We ll put it out of spec for now then, to connect to another github/gitlab instance, otherwise we ll chase this too long, it should jsut be kept in midn to be possible later. We need the save checkpoint for a proejct anyways and already have forking projects use that, so we can make that to disk for now, users then just doing the sync by hand for now

With a screenshot of the projects page as Cora in RG_test (members, two invite forms, a permission history of fifteen "became curator of every …" lines):

> I don't see a permission overview button yet, so i have no idea how to do that permission thing, like i can'T configure defaults for stuff either.
>
> I would have expected somethign that is tate of the art

On the project menu with "Einstellungen" at the top:

> Yes settings are useful to have at its own page
> - so yes industry standard handeling where possible for components that should be standard ;)
> Now i want to move on to actualyl connecting and importing data (äääh documents)
>
> But i feel liek there is too many thigns already so please propagade the thigns to do to the main orchestrator and you ll hear back from me when they are done and the instance that is running is updated (let it know to let me know :))

## The download beside ResearchSpace, and which permissions are installation-wide (F2, F10)

On "whether a plain file download stays next to "In ResearchSpace veröffentlichen" (F2)":

> Yes

On "which permission switches stay installation-wide (F10)":

> that depends on what the permission are for, can you give me an overview? I would say just  follow industry leading standards on that

On "the service-supervision ADR (F9), which the orchestrator will bring to you to accept":

> Good i ll check with her in her thread

## Passing on the download and the permission split (F2, F10)

On "Shall I pass the download (F2) and this permission split (F10) to the orchestrator now, so they're built with the rest?":

> you may pass on those directions
