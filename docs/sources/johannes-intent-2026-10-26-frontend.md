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
