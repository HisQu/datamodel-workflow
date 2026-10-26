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
