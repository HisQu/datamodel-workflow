# Frontend decisions

Johannes's decisions on the web app's screens, as `F1`, `F2` …. His words are verbatim in
`sources/johannes-intent-<date>-frontend.md`.

These decisions are collected here first. None goes to the orchestrator until Johannes signs
off on it ([his words](sources/johannes-intent-2026-10-26-frontend.md#how-frontend-decisions-are-passed-on)).
Each item's **Passed on** line says whether it has. He signed off F1 to F10 on 26 Oct,
evening, and asked for them to be handed over ([his words](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10)).

## F1 · Where "manage projects" lives

**At stake.** A grid icon next to the project dropdown in the top bar links to the projects
page (`frontend/src/shell/TopBar.tsx:52-54`). Its only label is a tooltip, so its meaning
isn't visible. The projects page is otherwise reached only through "choose a project" links
or once after the first administrator's setup. The page lists projects (the same job as the
dropdown), the chosen project's members, invitations and permission history, inviting
someone to DMW, and creating a project (`frontend/src/projects/ProjectsPage.tsx:31-67`).
It has no next step: after creating a project you stay on the page. v1 had no projects.

**Options.**
- A: remove the grid icon. Add "Projekte verwalten…" and "Neues Projekt…" as the last
  entries of the project dropdown, as in Linear and Vercel.
- B: keep the icon and give it a visible label.
- C: leave it as it is.

**Decision (26 Oct).** A, as in Linear and Vercel.
[His words](sources/johannes-intent-2026-10-26-frontend.md#projects-page-and-the-grid-icon-f1)

**Not decided yet.** What the projects page leads to next, for example opening the new
project's Quellen after creating it, and whether "invite someone to DMW" (an installation
job) moves off this page.

**Extension, open (26 Oct, evening).** He still finds a button next to the dropdown
confusing and suggests reaching each project's settings from inside the dropdown, with an
arrow or a submenu. He expects permissions on the projects page.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)
Proposal: the dropdown becomes a menu. The current project at the top with "Einstellungen";
the other projects below, each with a gear icon on hover for its settings; at the bottom
"Alle Projekte…" and "Neues Projekt…". No flyout submenus, which are fiddly with a mouse and
fail on touch. Slack and Linear put "Settings" in the workspace menu the same way.

**Decision on the extension (26 Oct, evening).** Settings get their own page, reached from
the project menu as proposed; standard components follow industry practice.
[His words](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10)

**Passed on.** Yes, 26 Oct, evening.

## F2 · Releasing and exporting move to the Ontology page

**At stake.** Daten has a button **Neuer Datensatz**
(`frontend/src/features/knowledgeData/DataIndexPage.tsx:44-55`). It doesn't import
anything. It creates an empty dataset (name, licence); later a version of it freezes
picked accepted results and exports them as a download or to QLever or NRESE
(`knowledgeData/datasets/DatasetPage.tsx:21-24`, `ExportDialog.tsx:16-19`). In German
"Datensatz" reads as "one record", so the button looks like an import. He first asked why
Quellen and Daten are two pages
([his words](sources/johannes-intent-2026-10-26-frontend.md#quellen-and-daten-as-one-place-f2)).
Quellen is the input (the corpus's documents, to read and annotate; v1's regest list,
`legacy/dmw/datamodel-workflow/frontend/src/components/drawer/RegestList.tsx`). Daten is
the output (extracted facts waiting for a curator, and their releases).

**Decision (26 Oct).** The button is misleading. No tab for releases. Releasing and
exporting belong on the Ontology page, as a button such as "Export" or "Release".
[His words](sources/johannes-intent-2026-10-26-frontend.md#releases-on-the-ontology-page-the-sections-name-and-the-setup-card-f2-to-f4)

**Proposal for the design (not yet accepted).**
- A **Veröffentlichen…** button at the top right of the Ontology page, like GitHub's
  "Draft a new release" beside its tags.
- It opens one dialog in three steps: what (the model version, preselected, and the
  accepted results), metadata (title, licence, taken from the last release), where
  (download, QLever, NRESE).
- The releases are listed in the Ontology sidebar beside the model versions. The first
  release creates the dataset, so nobody creates an empty one first.

**Decision on "where" (26 Oct, evening).** Release goes to ResearchSpace only. QLever and
NRESE disappear from the screen; which store ResearchSpace runs on is a system design choice
for the design documents, and QLever may later be swapped for NRESE. DMW handles the
ResearchSpace side without any manual step.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)
**Decided (26 Oct, late evening):** a file download stays beside it ([his words](sources/johannes-intent-2026-10-26-frontend.md#the-download-beside-researchspace-and-which-permissions-are-installation-wide-f2-f10)). Passed on
26 Oct, late evening ([his words](sources/johannes-intent-2026-10-26-frontend.md#passing-on-the-download-and-the-permission-split-f2-f10)).
Confirmed: only one ResearchSpace for now; per-project targets can come later if needed
([his words](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10)).
Export targets per project: today the targets are in the installation's config file
because each holds an address and a write token; letting project members enter addresses
would let the server send data anywhere. With one ResearchSpace per installation (F5) a
project needs only an on/off switch, which is easy.

**His earlier expectation on "where" (26 Oct).** Release to a connected ResearchSpace, if there is
one, rather than choosing among stores.
[His words](sources/johannes-intent-2026-10-26-frontend.md#releasing-to-a-connected-researchspace-f2-f5)
Today ResearchSpace has no export target of its own: it reads the QLever store it runs on
(`docs/components/knowledge-data.md:272`). Targets are installation configuration
(`[[data.exports.targets]]`, `knowledge-data.md:253-254`); the demo's is labelled
"ResearchSpace QLever". After an export, ResearchSpace's configuration is still regenerated
and the service restarted outside DMW (`docs/demo/mvp3/README.md:63-75`: "Exporting alone
does not switch the installed configuration").

**Passed on.** Yes, 26 Oct, evening.

## F3 · The name of the Quellen section

**At stake.** "Quellen" (Sources) is the section with the corpus's documents. The same
word also names a Git repository on the setup card ("Gehostete Quelle"), so it means two
things. The glossary already calls the unit a document (`docs/glossary.md:12`).

**Options.** Dokumente / Documents; Korpus / Corpus; Daten / Data (clashes with the Daten
section); keep Quellen.

**Decision (26 Oct, evening).** Dokumente / Documents.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)
Earlier he leaned to it: "Documents actually makes the most sense".
[His words](sources/johannes-intent-2026-10-26-frontend.md#releases-on-the-ontology-page-the-sections-name-and-the-setup-card-f2-to-f4)

**Passed on.** Yes, 26 Oct, evening.

## F4 · The setup card on Quellen: import Local or Cloud, workspace elsewhere

**At stake.** The card "Quellen und Arbeitsbereich einrichten"
(`frontend/src/features/sources/connections/SourceSetup.tsx`) holds three forms: a hosted
Git copy and its mirror (`MirrorSetup.tsx`), the project workspace and what is mounted in
it (`WorkspaceSetup.tsx`), and linking a hosted copy to a corpus through an update
Workflow (`ConnectionSetup.tsx`). Importing a file is a separate page. The workspace is the
project's one shared cloud folder that the connector brings onto members' PCs
(ADR-0022, SC-2, Q-123). SC-2 says every project has exactly one, yet the card offers a
"create workspace" button.

**His expectation (26 Oct).** Two ways to import: Cloud (a repository connection) or
Local. He doubts that creating a workspace belongs in this view.
[His words](sources/johannes-intent-2026-10-26-frontend.md#releases-on-the-ontology-page-the-sections-name-and-the-setup-card-f2-to-f4)

**Proposal (not yet accepted).**
- One **Importieren** button above the document list opens a choice: **Lokal** (upload a
  file) or **Cloud** (connect a Git repository). This is how Label Studio and Vercel do it.
- Cloud is one form: repository URL, target corpus, automatic or on request. Branch,
  fetch interval, paths and the update Workflow fold under "Erweitert". Behind it, the
  hosted copy, its mirror and the link to the corpus are created together.
- The connected repositories stay on the page as a list with status and "Jetzt
  aktualisieren", the one action that's needed often.
- The workspace leaves this view. It is created with the project; what goes onto the PCs
  is set in the project's settings or follows from the connected repositories.

**His target for a source (26 Oct).** Two kinds of source: a cloud repository that DMW
only imports from, or a local folder with a specified layout. A linked help article
explains the layout. Nothing flows back to the cloud repository today; corrections made in
DMW might later need a way back.
[His words](sources/johannes-intent-2026-10-26-frontend.md#hosted-source-mirror-and-connection-the-target-design-f4-f6-f7)

**How the built pieces map onto it.** The engine fits; the screen shows one form per
server call instead of one per task. "Gehostete Quelle" is DMW's own Git copy of the
repository, and "Spiegel" pulls new commits into it from a public URL (public `https://`
only, no credentials: `docs/components/content.md:936-937`). "Mit einem Korpus verbinden"
is the import: each new commit is converted by a Workflow in an update Thread and becomes a
reviewed corpus version. One "Cloud" form can create all three. Writing corrections back
upstream is in no spec yet; corrections in DMW become new source revisions
(`docs/glossary.md:14`).

**Why mounts are visible today (his question, 26 Oct).**
[His words](sources/johannes-intent-2026-10-26-frontend.md#why-a-user-sees-the-workspace-and-its-mounts-f4)
A mount puts chosen files of a hosted repository, read-only and at a fixed commit, into the
workspace on every member's PC, so tools and agents there can read them as files
(`docs/mvp3/build-plan.md:426-434`). It asks for paths because a full copy is forbidden
(SC-5, SC-6), and for automatic or on request because files never move during a run.
ADR-0022 already points to the passive way: "A tool requiring files receives only its
pinned inputs through the existing source-scope/cache path, rather than a mount of the
whole source" (`docs/adr/0022-hosted-workspaces-and-a-source-control-port.md:104-106`).
The mount form is part of M3-11, built provisionally and awaiting acceptance
(`build-plan.md:420-423`).

**Decision (26 Oct, evening).** Do it properly now, and the screens follow:
- the workspace is created with the project and runs silently;
- tools get the files they need per run, pinned and recorded, as ADR-0022 says; the mount
  form goes;
- the card becomes one **Importieren** with **Lokal** or **Cloud**, the hidden parts created
  together.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)

**Passed on.** Yes, 26 Oct, evening.

## F5 · A ResearchSpace for the project, started from its settings

**At stake.** He wants to start a ResearchSpace from the project's settings, running on the
server. Today it is started by hand with `just rs-up` (`justfile:185-198`) from
`compose.researchspace.yml`: ResearchSpace (a Java service, 2 GB limit), QLever (2 GB),
Postgres, Hydra and a gateway. DMW's server doesn't start containers. Letting it do so is
an architecture decision (an ADR), not only a screen.

**Options.**
- A: one ResearchSpace per installation, started once by the administrator. Each project
  switches "publish to ResearchSpace" on in its settings and gets its own graphs and pages.
  This is how GitHub Pages works: a switch per repository on shared hosting.
- B: one ResearchSpace per project, started from the project's settings. Projects are fully
  separate, but each costs about 4 GB of memory.
- C: connect only to a ResearchSpace run elsewhere (enter its address).

**Decision (26 Oct, evening).** A: one ResearchSpace per installation ("not more than
one!"). Projects switch publishing to it on in their settings.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)
Who starts and keeps it running is F9.

**Passed on.** Yes, 26 Oct, evening.

## F6 · Backing up a project to the owner's Git account

**At stake.** He expects DMW's own Git host to run silently, and a project-wide setting to
connect a cloud Git account or organisation that owns a private backup of the project's
data and workspaces.
[His words](sources/johannes-intent-2026-10-26-frontend.md#hosted-source-mirror-and-connection-the-target-design-f4-f6-f7)
The spec has DMW's Git host as primary (Q-114, ADR-0022), as he expects. The backup differs:
SC-20 and SC-21 describe one backup for the whole installation, an allowlisted aggregate
repository such as `HisQu/DMW-data`, set by an administrator, at most once a day
(`docs/requirements-source-control.md:166-189`). It is not built ("configured off, no
repository created", `docs/components/content.md:941-942`). Savepoints (ADR-0027, accepted,
not built) snapshot a whole instance, not a project.

**Options.**
- A: per project, as he describes. The project's owner connects their Git account or
  organisation in the project settings; private by default. Changes SC-21.
- B: per installation, as the spec says. One administrator-owned backup repository.
- C: both. The installation's backup stays; a project may add its own.

**Decision (26 Oct, evening).** C: both. The installation's occasional backup stays, as he
said on 21 Oct (one `DMW-data` repository under HisQu, mirrored only once in a while,
[his words](sources/johannes-intent-2026-10-21.md)); a project may add its own private backup to its owner's Git account or
organisation, as a project setting.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)

**As implemented (checked 26 Oct).** Neither is built. The server has no backup code (no
match for "backup" in `server/src`); `docs/components/content.md:941-942` says "the GitHub
backup mirror (configured off, no repository created)". DMW's Git host also holds no
credentials for outside repositories: the mirror reads public `https://` URLs only
(`content.md:936-937`). The per-project part changes SC-21.

**Revised (26 Oct, evening).** Connecting to an outside GitHub or GitLab is out of scope for
now; the design keeps it possible later. A project's backup is its save checkpoint (the
mechanism project forks already use, ADR-0027 and D13), written to disk; users sync it by
hand for now.
[His words](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10)
Follows from this, to confirm with him: the installation's GitHub mirror (SC-20, SC-21) and
F8's write-back also wait, since both need the outside connection.

**Revised (27 Oct).** "Out of scope for now" was said to stop chasing it on 26 Oct ("otherwise
we ll chase this too long, it should jsut be kept in midn to be possible later"). The next
morning he asked for the connection: "I would like github auth connection"; on its design,
ADR-0035: "Ok good enough for now"
([verbatim](sources/johannes-intent-2026-10-26.md), 27 Oct). ADR-0035 is built provisionally,
awaiting acceptance. The project backup to an outside account and F8's write-back no longer
wait on scope; they are re-opened on ADR-0035's connection. Until then the save checkpoint to
disk stays the backup.

**Revised (2 Nov, about 09:10).** For the MVP he chose **"Download only (Recommended)"**: "Anyone who reads a project
downloads its whole Git as one bundle file, and can mirror it to their own Git when needed. Nothing for you to set up.
The automatic push mirror comes later, when someone needs it." This replaces J-02 (a)'s push-only copy to the owner's
own account in the MVP: that copy is designed in and built after the MVP (requirements §11).
[His words](sources/johannes-intent-2026-10-26.md) (the 2 Nov, about 09:10 entry, line 2349).
Built: Settings › General › Export › "The whole project", a Git bundle (batch 49).

**Passed on.** Yes, 26 Oct, evening.

## F7 · Help inside the app

**At stake.** He wants a help article for the local folder layout, from a DMW wiki or
reference page, reachable from a help button next to the projects button or in the profile.
[His words](sources/johannes-intent-2026-10-26-frontend.md#hosted-source-mirror-and-connection-the-target-design-f4-f6-f7)
Today the help is the guide (three lessons and a glossary, `frontend/public/guide/`). It is
linked only from the landing page and the profile
(`frontend/src/features/profile/ProfileLayout.tsx:41`).

**Proposal (not yet accepted).** A **?** button at the right end of the top bar, as in
GitHub, Linear and VS Code's Help menu. It opens a short menu: "Hilfe zu dieser Seite"
(the article for the current section), Anleitung, Glossar. Forms link their own article at
the field that needs it, for example "Wie muss der Ordner aussehen?" next to a local import.

**Decision (26 Oct, evening).** The proposal, accepted. The help pages are a DMW wiki or
reference that isn't built yet; it must also explain writing corrections back (F8).
**Refined (26 Oct, evening).** One general wiki on how DMW works: good, easy articles for
people learning to use it, without filler or repetition.
[His words](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10)
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)

**Passed on.** Yes, 26 Oct, evening.

## F8 · Writing corrections back to a cloud source

**At stake.** Corrections made in DMW become new document revisions
(`docs/glossary.md:14`); nothing writes them back to the original repository. He expects
people will need that.

**Decision (26 Oct, evening).** Wanted. A switch in the permission system, off by default;
the action is described in PROV-O and the process vocabulary like any other step; it works
only when the owner who connected the repository gave DMW read and write access; the help
explains it.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)

**How hard (assessment, 26 Oct).** The backbone carries the permission switch, the review
and the provenance: every change to data is a process step with review (D1, D2). Three
parts are new:
- **Write access to outside repositories.** DMW holds no Git credentials today
  (`docs/components/content.md:936-937`); F6's project backup needs the same thing.
- **A converter in the other direction.** Converters turn the repository's files into
  documents (`tools/rg` for RG). Writing back needs one that turns a corrected document
  into the repository's file format, per source format, as a reviewed tool.
- **Upstream changes in between.** If the original changed meanwhile, the write-back
  becomes a branch or pull request there, not a direct push.

**Passed on.** Yes, 26 Oct, evening.

## F9 · DMW runs and supervises its own services

**At stake.** ResearchSpace runs as five containers started by hand (`just rs-up`,
`justfile:185-198`, `compose.researchspace.yml`). After an export its configuration is
regenerated and it is restarted by hand (`docs/demo/mvp3/README.md:63-75`). DMW's server
starts no containers.

**Decision (26 Oct, evening).** After DMW is started, no console work until DMW as a whole
is shut down. DMW keeps ResearchSpace running, restarts its parts when needed, and updates
itself without interruption where only the frontend or a replaceable backend part changes.
He asks for the design stage: an ADR for him to accept.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)
On containers he said on 21 Oct: use them if needed, lightweight, industry standard and
swappable, with a research task first if unsure ([his words](sources/johannes-intent-2026-10-21.md)).

**Passed on.** Yes, 26 Oct, evening.

**Design.** [ADR-0030](adr/0030-dmw-supervises-its-services.md), proposed 26 Oct, for his acceptance.

## F10 · Permissions on screen

**At stake.** Roles per project are on the projects page (members, "Projektadministration",
"Mitwirkende Person", history). The permission switches are not on any screen: they are in
the server's config file, for example whether members may create projects and whether
creators curate (`server/src/dmw/kernel/config/accounts.py:125-132`). D3 already says
merging one's own change is a project setting. The help wiki is not built either.

**Decision (26 Oct, evening).** Permissions belong with the project's settings, reached
from the project menu (F1). F8's write-back switch lives there, off by default.
[His words](sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10)
Not decided yet: which switches stay installation-wide (for example who may create
projects) and where an administrator sets those.

**Added (26 Oct, evening).** He finds no permission overview and cannot set defaults. He
expects a state-of-the-art permission screen in the project settings.
[His words](sources/johannes-intent-2026-10-26-frontend.md#sign-off-wiki-backup-out-of-scope-permissions-settings-page-hand-over-f1-to-f10)
Defects in his screenshot of the projects page (RG_test): the permission history shows
internal names (`ontology_module`, `few_shot_example`, `capability_overrides`,
`knowledge_data`, `label_list`, `competency_question`), and creating the project writes
fifteen "became curator of every …" lines instead of one.

**Passed on.** Yes, 26 Oct, evening.

**Installation-wide or per project (26 Oct, late evening).** He asked for an overview and
decided: follow industry-leading practice.
[His words](sources/johannes-intent-2026-10-26-frontend.md#the-download-beside-researchspace-and-which-permissions-are-installation-wide-f2-f10)
The permissions today (`server/src/dmw/accounts/domain/permissions.py`,
`server/src/dmw/kernel/config/accounts.py:55-140`): account roles administrator and member;
project roles reader, contributor and project administrator; curators per item kind;
switches in the config file for sign-up approval, members creating projects, a project
limit, and creators curating every item kind; server key use granted by administrators.
Decided elsewhere and not built: merging one's own change per change kind as a project
setting (D3, ADR-0028), personal skills in shared Threads as a permission setting
(20 Oct), F5's ResearchSpace switch and F8's write-back switch.

**The split, passed on as his direction (26 Oct, late evening).** As GitHub and GitLab do it: the installation
sets defaults and limits, and each project chooses within them.
- Installation, administrators: accounts and sign-up approval; who may create projects and
  how many; server keys and who may use them; ResearchSpace and other connections; the
  defaults for new projects (base role of new members, creator curates, merge rules).
- Project, project administrators: members and roles; curators per item kind; merge rules
  per change kind; ResearchSpace publishing on or off; write-back on or off; personal
  skills in shared Threads.
- Personal, each user on their own PC: which tools may run there (D7, D38) and the
  connector's permission profile.

Passed on 26 Oct, late evening ([his words](sources/johannes-intent-2026-10-26-frontend.md#passing-on-the-download-and-the-permission-split-f2-f10)).

## F11 · No Data tab: the data lives under the Ontology page

**At stake.** After batch 3 the top bar still has **Data** (`frontend/src/shell/appSections.ts:24`).
F2 only moved releasing and exporting to the Ontology page; the Data page kept the
extracted facts and their states (`features/knowledgeData/DataIndexPage.tsx:44-47`), the
ABox, provenance and datasets (`features/knowledgeData/abox/`, `provenance/`, `datasets/`).

**Decision (27 Oct).** No separate Data screen. The data created lives in the ontology, so
the Ontology page holds it as sub-screens, designed the intuitive, industry-standard way, and
that is also where Daniel's regest viewer is incorporated, first as a prototype. Export lives
under the Ontology page and also under the project settings.
[His words](sources/johannes-intent-2026-10-27-frontend.md#adding-members-publishing-importing-rg-and-the-data-tab-f11)

**Not decided yet:** which sub-screens the Ontology page gets, and what the export in the
project settings offers.

**Passed on.** Yes, 27 Oct, night, for the morning demo.

## F12 · The last project administrator's controls are greyed out

**At stake.** The server refuses to demote or remove a project's last project administrator
(`server/src/dmw/accounts/services/members.py:129-140`, tested in
`server/tests/accounts/test_projects.py:32`). The settings page still offers the role
dropdown and **Remove** (`frontend/src/projects/settings/members/MembersSection.tsx:107`,
`:126`), so the refusal only shows after the attempt. GitHub and GitLab disable the option
for the last owner and say why.

**Decision (27 Oct).** For the last project administrator, **Remove** and the other roles are
greyed out, with the hint "Make someone else project administrator first". The server check
stays as the safety net.
[His words](sources/johannes-intent-2026-10-27-frontend.md#greying-out-the-last-administrators-controls-f12)

**Passed on.** Yes, 27 Oct, night, for the morning demo.

## F13 · "Report a problem" in the help menu

**At stake.** An error box ends with "If you report this, quote the reference …" but offers no
link (`frontend/src/errors/ErrorNotice.tsx`). Reporting a problem lives on the profile page
(`features/profile/IssueReportForm.tsx:13`). The help menu sits right of Profile.

**Decision (27 Oct).** The link to report a problem moves into the help menu (the question
mark, top right), and the help menu moves left of Profile.
[His words](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16)

**Proposal (not yet accepted).** The error box's reference line becomes a link that opens
"Report a problem" with the reference filled in, as Sentry's and GitHub's error pages do.

**Passed on.** Yes, 27 Oct, night, for the morning demo.

## F14 · Avatars: generated, uploadable, shown in Threads

**Decision (27 Oct).**
- Profile in the top bar becomes an icon with the person's avatar.
- Each account gets a generated avatar at creation: curvy wave patterns, a little like
  GitHub's identicons but with wave functions, like Zebratlas's and with more variety.
  Its seed is username plus ID, so it is unique. It stays as the fallback while an
  uploaded picture loads.
- A person can upload a picture up to 2 MB and choose the part shown, as other apps do.
- Threads show the avatar beside messages, the person's own on the right, as chat services
  do; this matters most in shared Threads.
- Light touch-ups, not a heavy implementation.
[His words](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16)

**Evidence.** Zebratlas has a 72-line, dependency-free generator: three sine-wave stripes in
a circle from an FNV-1a hash of the username
(`C:/Users/Johannes/Documents/Zebratlas/web/lib/zebra/profile-avatar.ts`). Reusing it is
small code DMW only needs, so under `reuse-components` it moves under DMW; the options go to
him before it is copied. DMW has no avatars today apart from the reviews' presence bar
(`features/reviews/context/PresenceBar.tsx`).

**Added (27 Oct).** The avatar opens and closes the profile menu by clicking it. A Sol helper
researches industry practice for that menu and ideas for touching it up overall
(`.local/ux-review/profile-menu/report.md`); he reviews it next time.
[His words](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18)

**Research back (27 Oct).** The Sol report (`.local/ux-review/profile-menu/report.md`, sources
inline) recommends option A: the avatar is a button that opens and closes on click or tap, with
Escape and a click outside closing it (WAI-ARIA menu button). The menu holds identity (avatar,
name, email), Profile and account, Personal preferences, Connectors, Administration for
administrators only, and Sign out. Language and theme leave the top bar for the preferences;
Help stays left of the avatar; a lost connection stays visible on the bar. B adds a quick theme
choice to the menu; C changes only the avatar. **Open:** his choice of A, B or C, at his next
review.

**Chosen (27 Oct).** Option A. [His words](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)

**Passed on.** Yes, 27 Oct, night, for the morning demo.

## F15 · Adding members: one field with suggestions

**At stake.** Project settings have two cards, "Add someone who has an account" (exact email)
and "Invite someone new to this project". No search exists, and no spec asks for one.

**Decision (27 Oct).** One field, as GitHub, GitLab, Linear and Notion do it: typing a name or
email suggests matching accounts of this installation; if none matches, the same field
invites by email. Suggestions appear after a few characters and only to people who may add
members, so the installation's accounts can't be listed.
[His words](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16)

**Passed on.** Yes, 27 Oct, night, for the morning demo.

## F16 · The import dialog: a lean form that runs the import Workflow

**At stake.** The proposal of 27 Oct: (1) new projects start with an import Workflow;
(2) a name field only, until the project has a corpus; (3) splitting as plain choices, JSON
under Advanced; (4) a blocking reason shown beside the button; (5) an "Import a corpus"
article in the help index; (6) importing with an agent, later, as its own Workflow.

**His direction (27 Oct).** Too much technical detail is visible; the corpus field is
pointless without a choice; he asks why the button is grey; he wants a help article on
importing a corpus in the help index, and a Thread where an agent does the import as an
alternative. That covers (2) to (5). (1) waits on the tool library question; whether (6)
comes now or later is open.
[His words](sources/johannes-intent-2026-10-27-frontend.md#help-menu-avatars-adding-members-publishing-tools-segmentation-f13-to-f16) ·
[earlier words](sources/johannes-intent-2026-10-27-frontend.md#adding-members-publishing-importing-rg-and-the-data-tab-f11)

**Found while answering.** Two settings decide how documents split. The dialog's segmentation
(`dmw-segmentation/1`, `features/sources/import/corpusImport.ts:55-77`) is stored with the
new corpus; for text documents it must be "Segments from the converter". The converter then
follows the project item "Segmentation rules" (`dmw-text-segmentation/1`,
`server/seed/text-corpus/README.md`), which the update Workflow reads. The update Workflow
is chosen under Advanced, and only shows when the project has one
(`UpdateWorkflowField.tsx:12-13`).

**Decided (27 Oct, later).** The import dialog shows the concrete import Workflow: its tool by
name, with a button that opens the tool so you can see how it works, or create a new version
of it through a prepared kind of process step for making tools in DMW. The dialog gets leaner:
you choose the import tool, and "Connect and import" becomes a button that runs the Workflow.
It starts a Thread, which teaches that an import is a Workflow run you can review afterwards.
This replaces the proposal "Split by: Segmentation rules (change)". It also settles (6): an
agent-led import is another import Workflow to choose.
[His words](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18)
He wants to continue on this form in the morning demo, after the batch is built, and give
another feedback round if it is not up to standard.

**The tool library (27 Oct).** He expects a small tool library out of the box, and later a shop
people can publish tools to. No new Library page: "we have so many pages". The Documents page
must somehow tell libraries apart.
[His words](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18)
Recommendation, as his direction for (1): every new project pins the DMW library (ADR-0021),
and "Ingest text documents" moves into it, so the import works on the first click. **Open:**
what "the Documents page tells libraries apart" means, and how a shop across installations
works.

**Passed on.** Yes, 27 Oct, night, for the morning demo.

## F17 · A permission of its own for releases

**At stake.** Making a release needs only `PROPOSE_CHANGE`, so every contributor may release
(`server/src/dmw/api/routes/data/releases.py:64`).

**Decision (27 Oct).** Releasing gets its own permission gate.
[His words](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18)
**Recommendation (not yet accepted):** a project permission "make releases", granted to
project administrators by default and settable per role in the project's Rules (F10).

**Decided (27 Oct).** The recommendation: only project administrators may make releases by
default, and the project's Rules can change that per role. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night, for the morning demo (not needed by then).

**Changed (1 Nov).** With permissions revision 3, accepted by Johannes on 1 Nov, "Make and
publish releases" is a permission of a group; the project's Administrators have it by default
(accounts.md "Groups as permission sets").

## F18 · Permission groups

**At stake.** Roles and curation are assigned person by person
(`frontend/src/projects/settings/members/MembersSection.tsx`). ADR-0028 (accepted, D24)
already says who may accept which kind of change is configurable "per person, per group, or by
general rules", and notes that groups don't exist in module A yet.

**Decision (27 Oct).** Groups that users fall into, set up once, so permissions are not
assigned to every user one by one.
[His words](sources/johannes-intent-2026-10-27-frontend.md#import-as-a-workflow-run-a-release-permission-no-library-page-groups-f14-to-f18)
**Recommendation (not yet accepted):** as GitHub teams and GitLab groups: administrators
manage groups for the installation, and a project administrator gives a group a role,
curation or merge rule in the project; a person gets the most a membership or group grants.

**Decided (27 Oct).** The recommendation: administrators create groups for the installation, and a
project gives a group a role, curation or merge rule, as GitHub teams do. He added: groups can have
several levels within the installation, and there can also be groups for certain projects.
[His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night, for the morning demo (not needed by then).

**Changed (1 Nov).** Permissions revision 3, accepted by Johannes on 1 Nov ("signing off the
recommendationd on perm changes"): a group carries its own permission set, groups stand in one
ordered list per scope that decides who manages whom, the roles become starter groups, and a
project may switch an included installation group's permissions on or off there (PD-3 (b);
accounts.md "Groups as permission sets").

## F19 · Four pages: Documents, Threads, Workflows, Ontology (or Datamodel)

**At stake.** The top bar has seven sections (`frontend/src/shell/appSections.ts:18-25`).
Reviews is the change-set review page with an inbox of what waits for you
(`docs/components/curation-ui.md`, CU-10); change sets come from Threads, Workflow edits,
Ontology edits and imports. Memories is the catalogue of kept notes and Thread passages
(`docs/components/memory.md`). F11 already folds Data into the Ontology page.

**Decision (27 Oct).** Only four pages: Documents, Threads, Workflows and Ontology. Memories
and Reviews are not pages; they, like the other sub-pages, become functions built into
those four. He suggests renaming Ontology to "Datamodel", a better fit for other projects.
[His words](sources/johannes-intent-2026-10-27-frontend.md#four-pages-several-corpora-tools-in-chats-and-prompts-memories-f19-to-f21)
**Open:** where reviews and memories live inside the four pages; whether the rename is decided.

**Reviews live in Threads (27 Oct).** Threads are the inbox of what waits for you. A review
step lives in its Workflow and runs in its Thread, so the review view moves into the Thread,
which gets a "sub-inbox" of the reviews its step needs. A Thread is one run of a Workflow,
its entries grouped by step. This replaces the proposal of an inbox icon.
[His words](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)
**Open:** change sets that no Thread makes today, from editing the Ontology or a Workflow
directly; the proposal is that such an edit also opens a Thread with a review step.

**Decided (27 Oct): a direct edit also runs in a Thread.** Editing the Ontology or a Workflow
directly is recorded with its provenance like every other change, and runs through a process
step that is set up automatically, so every review lives in a Thread and the Reviews page can
go. [His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)

**Decided (27 Oct).** Ontology is renamed "Data model" ("Datenmodell" in German). [His words](sources/johannes-intent-2026-10-27-frontend.md#data-model-the-current-step-as-the-place-to-edit-editing-or-deriving-a-workflow-f19-f33)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F20 · Several corpora on the Documents page

**At stake.** A project can hold several corpora; the Documents sidebar shows one at a time
through a single choice (`features/sources/sidebar/SourcesSidebar.tsx:25`, `CorpusSelector`).

**Decision (27 Oct).** The Documents page tells several corpora apart: a search can run in the
context of one corpus, and corpora can be deselected so the sidebar's preview and fetching
leave them out. (His "libraries" meant corpora.)
[His words](sources/johannes-intent-2026-10-27-frontend.md#four-pages-several-corpora-tools-in-chats-and-prompts-memories-f19-to-f21)

**Changed (27 Oct).** Search runs over all corpora at once or a chosen selection, so it lives
in the search tool, not in the sidebar's corpus choice.
[His words](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)
**Correction to his assumption.** v2's corpus search was not modelled on the regest search of
v1 PR #177 (`feature/onboarding-documentation`, the commits Simeon writes). v2 has a plain
full-text search per corpus version: SQLite FTS5, every word must occur
(`docs/components/content.md` D-16). #177's query syntax (phrases, `AND`/`OR`, fuzzy `~n`),
its filter by annotation label and its ontology search are under "Consider later", with its
parser tests as acceptance cases (`docs/carry-over/v1-branches.md:38`, `:66-68`). Vector
search exists separately, for few-shot selection and equivalence checks
(`docs/components/vector-search.md`, `HisQu/Embedding`), not in document search.

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F21 · Inserting tools and skills in Threads and prompts (direction, under discussion)

**His direction (27 Oct).** Tool libraries belong with Workflows and Threads. In Threads and in
prompts you insert a tool by typing `@Toolname`, with suggestions narrowing as you type, as
other tools do it; possibly a written form with parameters such as
`{{Toolname:propertya:propertyb}}`. It should use exactly what the parser behind the prompt
uses. He sees skills as a special case of a tool, a macro that inserts Markdown with
parameters, and memories as a kind of skill, and wants the Memories page gone in a proper
setup.
[His words](sources/johannes-intent-2026-10-27-frontend.md#four-pages-several-corpora-tools-in-chats-and-prompts-memories-f19-to-f21)

**How it works today.**
- The agent is Claude Code or Codex on the person's PC, through the connector. DMW gives it
  its tools over MCP (`POST /api/mcp`, Streamable HTTP, `docs/components/mcp-endpoint.md`).
  The model calls a tool by name with JSON arguments that match the tool's schema (standard
  function calling); a step decides which tools are visible.
- Skills are `SKILL.md` folders (Agent Skills format, P-8). The connector puts them into the
  agent's own skill folder, or the agent reads them through DMW's MCP (`list_skills`,
  `read_skill`; P-10). The agent loads one when it fits.
- A step's prompt has `{placeholders}` such as `{corpus}` and `{guideline}`, filled from the step's
  bound inputs (`server/seed/library/items/prompts/`).
- In a Thread, `@` suggests the agent and members (`features/threads/composer/MentionSuggestions.tsx`).
  The spec lets a message request a skill as `/<name>` for the next reply
  (`docs/components/processes.md:371`); the composer suggests no skills or tools.

**Not decided yet:** the syntax and what an inserted tool or skill does.

**Added (27 Oct).** Some Thread steps are only tool calls, fully controlled by the user, so
they need parameters; these are DMW's own scripts and tools, not the MCP server's. Tools can
also be passed to the agent. So DMW must tell a prompt from a tool, and, for a tool passed to
the agent, whether the user fixed its parameters or the agent decides them.
[His words](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)
**Today:** a tool step runs one tool version with `parameters` the Workflow author sets;
omitted ones take the tool's defaults (`docs/components/processes.md:92-100`). For tools offered
to an agent the agent chooses all arguments; fixing some of them in advance is not specified.

**Decided (27 Oct).** The recommendation: `@` suggests people, the agent, documents, tools and
memories; `/` suggests skills and prompt templates; the agent fills in a tool's parameters;
parameters the user wants fixed are set in a tool step, or pinned when the tool is handed to the
agent. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F22 · Split view: one section bar on top (decided by delegation)

**At stake.** In split view the right pane gets a second section bar under the top bar.

**His direction (27 Oct).** One bar on top. In split view it highlights both open sections; it
is clear which is on which side, and the swap button still works. He offered two ways to
choose which pane a click replaces, and asked me to decide on one.
[His words](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)

**Decided on his behalf (27 Oct): the pane you last used.** A click in the bar replaces the
pane you last worked in, as VS Code's editor groups and the browsers' split views do. The
active pane carries a clear outline, and in the bar its section is fully highlighted while
the other pane's section is lightly highlighted, with a small left or right marker. Clicking
inside a pane makes it active. No extra "pick a pane" click is needed.

**Added (27 Oct).** In the section bar, the active pane's section stands out clearly more
than the other pane's; a light highlight or an outline alone is not enough. Proposal: the
active pane's section is the filled, selected button with an accent line under it; the other
pane's section only has a thin outline and its left or right marker, no fill.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-active-pane-stands-out-f22)

**Refined (27 Oct).** Both open sections are filled. The active pane's section has an outline
and a brighter fill; with no split, one section is filled as today. A small "L" or "R" in the
bottom left or right corner of each filled section says which pane it is.
[His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F23 · Memories are made and reviewed by Workflows that ship with DMW

**His direction (27 Oct).** As Lords Command showed, one constant design is better. Adding a
memory is a process Workflow that can be attached to any step or Thread and is triggered by
a memories skill; both ship with DMW. Memories are reviewed in a memory-edit Thread with its
own process step. The vocabulary for such built-in processes, and the skills that come with
DMW, use DMW's own methodology at its core. No Memories page (F19).
[His words](sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)
**Evidence.** The DMW library already ships a Workflow "Clean up memories" with built-in
tools (`server/seed/library/items/workflows/clean-up-memories.json`; `docs/components/memory.md`
MEM-B5, built provisionally). Memories themselves are kept by the module
`dmw.threads.memories` (memory.md).

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F24 · The Documents start page and the source card

**At stake.** With no document open, the page says "Pick a document to read it or start a
Thread on it." with nothing to click. The source card shows "Upstream at b5b325e …, imported
b5b325e …", then policy, host and branch, then "Up to date" and **Update now**; it never shows
where the source is.

**Decision (27 Oct).**
- The hint offers the action: a link that opens the left panel if it is closed.
- The card shows the repository as a link, with "Up to date" beside it. Commit hashes and the
  two technical lines (upstream and imported, policy, host, branch) move to the bottom,
  collapsed, so they don't take focus.
[His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F25 · A way back to the Documents overview (left out for now)

**His words (27 Oct).** After clicking a document, the left panel offers no way back to the
overview page; perhaps the last version could be clickable. He asks for the best design.
[His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)
**Proposal (not yet accepted):** a breadcrumb at the top of the panel and page, "Documents ›
Repertorium Germanicum › 10100193", each part a link, as GitHub's file browser and most
document tools do. "Documents" goes back to the overview.

**His question (27 Oct).** What a breadcrumb is, where exactly it goes, and whether there is space.
[His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40) Still open; see the answer of 27 Oct in the thread.

**Decided (27 Oct): not now.** No breadcrumb, neither above the title nor in the sidebar. He is not
sure there is space or that it helps the app's navigation, and will consider it later.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-breadcrumb-is-left-out-for-now-f25)

**Passed on.** Yes, 27 Oct, night: nothing to build.

## F26 · No second split inside the document: use the split view

**At stake.** "Open ontology beside" opens the ontology inside the document's own pane
(`features/sources/document/DocumentAtVersion.tsx:26-53`, `?beside=ontology` with its own
`ResizableSplitPane`; a Thread can open there too, `?beside=thread`), while the app already has
a split view in the top bar (`frontend/src/shell/splitView/`). Two components do one job.

**Decision (27 Oct).** The split view is for exactly this. Opening the ontology next to a
document uses it: it replaces the other pane, or opens one if there is none. His preference:
remove the "Open ontology beside" button altogether, since the top bar's split button already
does it, with fewer edge cases.
[His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F27 · A focused segment: one set of buttons

**At stake.** Clicking "Segment head" opens a segment card above the document
(`features/sources/document/SegmentFocus.tsx`) with "Start a Workflow on this segment", beside
the document's "Start a Thread with this document". The card exists so a segment reference
opens that exact segment (FR-CORPUS-4), for example from a link in a Thread, and lets a
Workflow start on the segment alone.

**Decision (27 Oct).** With a segment in focus, the page shows that segment and a way back to
the whole document. The existing buttons stay, and "Start a Thread with this document" becomes
"… with this segment" while the segment is in focus. No second start button.
[His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F28 · Starting a Workflow: inputs decide what can start, and the form follows them

**At stake.** "Start a Thread" lists every Workflow of the project, whatever it was started
from (`features/threads/start/StartThreadDialog.tsx`). Steps already declare what they read:
an input slot has `accepts` (part kinds) and `required`, and the `subject_text` selector reads
a document or a segment type (`docs/components/workflows.md` W-4, lines 122-141). The dialog
uses none of it. The "Content version" list shows every merged change set of the project; it
is the version of the Workflows, prompts and ontology the Thread runs on (W-5). The "Entries"
section (search, document, segment path, Add entry) lets a Thread work on up to 200 entries;
the first is the subject.

**Decision (27 Oct).**
- DMW's process vocabulary captures inputs and outputs. Each step states its inputs and
  outputs: what is required, the default when not set, and each output's data type. If the
  vocabulary doesn't capture that yet, it is fixed.
- Starting from a document offers only Workflows whose first step takes a document (or that
  kind of segment); a Workflow is viable only if its inputs fit the data types at hand.
- The start dialog is initialised with its context and shows only what that context needs.
  Started from the Workflows page, you pick the Workflow first, then each input it needs.
- The form is generated from the Workflow's input requirements.
- The content version list shows only versions that actually differ for this content,
  told apart by name.
- Errors: when a tool or Workflow step fails, the user can run it again, pass its results to a
  recovery step, or improve the step so it doesn't fail, and try again; designed from the
  user's side.
[His words](sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F29 · Versions people can read: semantic versions, aware of their changes

**At stake.** A Thread binds a content version (the project's Workflows, prompts and ontology),
a corpus version and a Workflow version (`docs/components/workflows.md` W-5). On screen they
are long IDs with commit hashes: the "Content version" list in the start dialog shows every
merged change set, and a Thread's first entry shows "Workflow / Content version / Corpus
version" as `<id>@<hash>` under Details. v1 bumped a semantic version with a changelog when an
ontology file was uploaded (`legacy/dmw/datamodel-workflow/frontend/.../OntologyViewerPage.tsx:203-236`,
cited in `docs/ux-review.md:293`).

**Decision (27 Oct).**
- Hashes mean nothing to most users. DMW uses semantic versions: everything starts at 1.0.0
  when the project starts, and updates bump the version number; the person updating decides
  the bump. This fits the provenance model. Hashes stay underneath for provenance.
- Versions are aware of their changes: starting from a document, you can see whether a version
  changed something that concerns it. The version list shows only versions that actually
  differ for this content, told apart by name.
- The Thread's Details block doesn't show raw hashes to the user.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Open questions (for him):** what carries its own version (each item, the project content as
a whole, each corpus, each Workflow); who picks major, minor or patch (the person merging, or
proposed from the kind of change of ADR-0028: editorial, process, data model …).

**Research (27 Oct, R-9).** Semantic versions follow semver.org: major for incompatible changes,
minor for compatible additions, patch for compatible fixes, relative to the declared inputs,
outputs and purpose. A prompt change isn't automatically a patch, since it can change the method.
Proposal: project content and each Workflow start at 1.0.0 in their own namespaces; a draft shows
"Draft based on 1.0.0"; DMW suggests the bump and the author confirms and explains it; choices read
"Extract claims 1.2.0 · Better date handling"; each label maps to one exact reference, and hashes
stay copyable under Details.

**Decided (27 Oct).** Yes to the recommendation: every item, corpus and Workflow gets its own
semantic version from 1.0.0; DMW proposes the bump from the kind of change (editorial: patch;
adding: minor; removing or changing meaning: major), and the person merging confirms or changes
it. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F30 · Starting from a document that already has runs: fresh or resume, as a tree

**Decision (27 Oct).** When you start from a document that already has Workflow runs, you
choose: start fresh, or start inside one of its earlier runs at any step that can start again.
Earlier runs are offered in a different colour, with their version number. Resuming forks the
Thread, so the runs form a tree.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Backbone (exists).** Forks: `fork(thread, at entry n, title, bindings, Workflow override)`;
with another Workflow version, `fork_origin` names the step to continue with, and the fork keeps
the unchanged steps before the first changed one (`docs/components/threads.md` T-10, lines
248-262, and "As built: fork continuation and reruns", 26 Oct). A parent lists its forks.
What's missing is the start screen that offers them per document.

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F31 · Starting work opens the Thread view, not a modal form

**At stake.** "Start a Thread" is a modal with content version, Workflow list, entries (search
by key or title, document select, previous and next matches, segment path, Add entry) and
title. "Ask the agent" and "New prompt with the agent…" open further modals that start a free
Thread. After Start, the Thread opens with its own document pane, not in the split view.

**Decision (27 Oct).**
- No input-blocking modal forms. Starting work opens the Thread view next to your document: in
  the split view if it is open. If not, the only question is "Open in split view?" with Yes and
  ×: Yes opens the split view, × starts the Thread in the single view, and clicking outside
  cancels the whole action.
- The Thread view shows the document's context and names the current Workflow step. The inputs
  are entered there, in a wider space than the modal's card, generated from the Workflow's
  inputs (F28); the Workflow list doesn't belong on the input card.
- More inputs: one field to add what the Workflow allows; a set of documents can be an input,
  so you add documents to the collection through a search field that uses DMW's one search,
  with its advanced options. The three separate controls (search, document select, segment
  path with Add entry) go.
- The title is generated and can be renamed afterwards.
- "Ask the agent" and "New prompt with the agent…" open the same Thread view (F37).
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Facts for him.**
- The start dialog's search looks up keys and titles only, in the corpus entry index
  (`frontend/src/features/threads/start/searchEntries.ts`). The corpus full-text search is a
  different one: SQLite FTS5, one index per corpus version, every word must occur
  (`docs/components/content.md` D-16). v1's MongoDB Atlas Search with phrases, `AND`/`OR`,
  fuzzy `~n` and a filter by annotation label (PR #177) is under "Consider later"
  (`docs/carry-over/v1-branches.md:38`, `:66-68`). Vector search exists for few-shot examples
  and term matching (`docs/components/vector-search.md`), not for documents. So the spec has no
  MongoDB search and no vector option for documents; that is his assumption, not the spec.
- Renaming a Thread is not built: no route or control for it was found.

**Open question (for him):** the search engine: keep SQLite FTS5 behind the `CorpusSearch` port
and add #177's syntax and a vector option, or move to MongoDB's search.

**His objection (27 Oct).** Why SQLite when DMW runs MongoDB and its native search; did I check
Simeon's branch? He asked for a Sol benchmark, and Simeon will own further search work once this
version ships and the refactor is complete. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)
**Facts.** Simeon's branch was checked: `feature/onboarding-documentation`, last commit `7d072dff`
(20 Oct), recorded as row 4 of `docs/carry-over/v1-branches.md`. It uses MongoDB Search (`$search`),
which, as its own documentation says, "runs in a separate process called `mongot`, alongside
`mongod`" and builds a Lucene index (`docs/fulltext_search.md:215-221` on that branch). `mongot` is a
Java process, which collides with the rule to prefer native, memory-light dependencies (NFR-10;
Johannes, 19 Oct). That is the likely reason D-16 chose SQLite FTS5; the spec doesn't state it.
MongoDB's built-in `$text` index needs no extra process but has no fuzzy matching.
**Benchmark running** (`.local/search-bench/report.md`): SQLite FTS5, MongoDB `$text` and MongoDB
`$search` with `mongot` on the RG corpus: build time, size, memory, latency, quality, features,
operations. The engine is decided after it.

**Delegated (27 Oct).** He leaves the engine choice to the companion, decided on the benchmark.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-search-engine-is-the-companions-call-f31)

**Benchmark (27 Oct, night)** (`.local/search-bench/report.md`, scripts beside it; 72,070 RG
documents, three trials each, 19 word, abbreviation, AND and accent probes, p95 of common queries):

| Engine | Memory while searching | Common-query p95 | Fuzzy | Phrase, AND/OR | Extra service |
|---|---|---|---|---|---|
| SQLite FTS5, v2's adapter as built | 43 MiB | 723 ms | no | engine yes, adapter no | none, in process |
| MongoDB `$text` | 326 MiB (`mongod`) | 195 ms | no | weak, no general AND | none |
| MongoDB Search, `$search` + `mongot` | 1,286 MiB (900 of it Java) | 7.5 ms | yes, 1 and 2 | yes, plus highlighting | Java/Lucene `mongot` |

Rare words are fast in all three (1–8 ms). SQLite is slow only on very common terms ("dioc.",
"cler.", "Johannes"): its query sorts every matching segment by BM25 across the version joins
(`USE TEMP B-TREE FOR ORDER BY`), which is fixable. Self-managed MongoDB Search and Vector Search
have been generally available since 1 July 2026 (SSPL). Vector search needs `mongot` and stored
embeddings, roughly 0.2 GiB of raw vectors per document embedding of the RG, 0.66 GiB per segment.
Semantics differ: v2's adapter requires every word in one segment, while v1 and both MongoDB
variants allow AND across a document's subentries.

**Decided by the companion on his delegation (27 Oct, night).**
- **One search, two engines behind the existing `CorpusSearch` port.** One search operation over
  all corpora the user may read, or a chosen selection. One typed query parser, independent of
  the engine, with Simeon's syntax: quoted phrases, `AND`, `OR`, fuzzy `~1`/`~2`, and his parser
  tests from `7d072dff` as acceptance cases. AND works at document level, across subentries, as in
  v1.
- **SQLite FTS5 stays the default.** Native, about 43 MiB, no Java, no extra service, which fits
  his rule to prefer native, memory-light tools and runs on a plain PC. Its common-term bottleneck
  gets fixed, with a measured target of p95 at or under 100 ms for the common probes on the RG,
  rerun with the bench scripts. Phrases, OR and prefix come from FTS5 itself. Fuzzy matching on
  SQLite is built natively if a tested approach meets the same target; otherwise fuzzy is offered
  only by the second engine. A search across several corpora merges results with a defined rank
  fusion and gets its own benchmark.
- **MongoDB Search as an optional second engine**, switched on per installation, for complete
  fuzzy matching and, later, vector search. It costs about 0.9 GiB more memory and runs Java, so
  it's off by default. The setting says so plainly. This is the natural home for Simeon's further
  search work after this version ships.
- **Not chosen:** MongoDB `$text`. It has no fuzzy matching, no general AND and no highlighting,
  so it can't carry Simeon's syntax.
- **Why this way round.** His "i thought its cheap to do the mongo search thing" is true for
  money (no fee self-managed) but not for memory: the Java process alone takes about 900 MiB. The
  default stays light; the fast, complete engine is one switch away.

**Changed by Johannes (27 Oct, night).** The configurability stays, with one change: **MongoDB
Search (Simeon's version, `$search` with `mongot`) is the default.** An option added to the start
command selects the light version, SQLite FTS5, instead. Later, other features may join a "light
operation mode" for DMW, bundled with SQLite's reduced feature set. This is his choice over the
native, memory-light preference for this one component: the default costs about 0.9 GiB more
memory and runs Java; the light mode keeps the native path.
[His words](sources/johannes-intent-2026-10-27-frontend.md#simeons-search-as-the-default-sqlite-as-the-light-mode-f31)

**Added (27 Oct, night).** The search can be switched out later; Simeon handles it, as the expert.
DMW keeps the engine behind the `CorpusSearch` port so that a later switch stays his decision and
stays cheap. [His words](sources/johannes-intent-2026-10-27-frontend.md#simeons-search-as-the-default-sqlite-as-the-light-mode-f31)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F32 · The connector: onboarding, a visible state, and cloud models only with permission

**At stake.** A Thread can be started without a connector: it is saved on the server, and
nothing runs until it goes live on a connector, or on a server key an administrator granted
(`docs/components/provider-routes.md:36-55`, key-use grants). The guided connector setup for a
first sign-in is designed but not built (`docs/components/onboarding.md`, C-A1, "proposed,
awaiting Johannes's sign-off"); today only Profile › Connectors shows connectors.

**Decision (27 Oct).**
- Onboarding offers installing the connector at the first sign-in, and the button glows while
  the connector is being installed, so the user learns where it lives.
- Wherever a model is picked as a step's input, a button leads to the connector setup while no
  connector is connected; it goes away once one is.
- Without a connector, cloud models are usable only if an administrator allowed it; that
  permission is required.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F33 · The Thread view of a running Workflow: the current step first

**At stake.** The Thread shows the Workflow "Modelling mode: annotate and model" as eleven step
cards at once (1.1 to 11), each with "Due" or "Not due" and Run, then Leave Workflow and Show
graph, above the entries and the message box. There is no way to open the Workflow on the
Workflows page from there.

**Decision (27 Oct).**
- The view puts you at the step you are at. Later steps are listed under the message box.
- Run is disabled for a step whose inputs are missing, so the "Due" label isn't needed.
- The Thread shows what the current step needs: a review step shows the review; an agent step
  shows its required inputs and its directive prompt, prefilled from the prompt template and
  editable.
- A step whose inputs are all defaults can run on its own, unless it has inputs the user must
  choose by design. Over time more inputs become fixed defaults, which the user sets.
- Mid-run you can go to the next step or swap the next step for an edited version.
- A link opens the Workflow on the Workflows page.
- He asked for a smarter design, checked against industry practice by a Sol helper
  (`.local/ux-review/thread-run-view/report.md`, running).
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Research back (27 Oct), proposal for his decision** (`.local/ux-review/thread-run-view/report.md`,
sources inline: GitHub Actions, GitLab, Azure DevOps, Airflow, Dagster, Prefect, n8n, Zapier,
Make, Retool, Node-RED, ComfyUI, Unreal, Houdini, LangGraph Studio, Dify, Flowise, Jupyter,
Observable, JSON Schema forms).
- **Layout (R-11).** Document in one pane, Thread in the other. The Thread pane, top to bottom:
  a small header (title, Workflow name and semantic version, run status, History, a "Step 4 of
  11" link to the full outline or graph); the conversation and settled results; the **current
  step** (name, kind, state, one sentence of instructions; an agent step shows its required
  inputs, the prefilled editable prompt and a "Preview filled prompt"; a tool step its inputs and
  parameters; a person step the review or answer itself; a running step its live output and
  Cancel; a failed step its problem and recovery actions); the message box, with the step's named
  Run separate from Send; then **upcoming steps** as quiet rows with a reason or start policy, and
  "Show all 7 upcoming". Alternatives: a notebook layout (every step collapsible, only the current
  one open) or the graph with an inspector; both rejected as the default.
- **States (R-4).** "Due" only means the sequence reached the step; readiness also needs inputs and
  prerequisites. User-facing states: Upcoming, Needs input, Ready, Ready · starts automatically,
  Waiting for you, Queued, Running, Done/Skipped, Failed/Cancelled, Kept from earlier run.
  Connector offline and missing permission are conditions, not input errors.
- **Inputs (R-5).** Forms generated from the declared inputs and tool parameters: label, type,
  required, value and where the value comes from ("This document", "Workflow default", "Project
  setting", "Step 2 result", "Changed for this run"). One document search adds documents as chips.
  Run is enabled only when the server can prepare the request. Today's Workflow has no top-level
  input contract, and the step-run API takes no input values or prompt edits (`useStepRunner.ts`,
  `threadsApi.ts`): both need a server contract.
- **Editing the prompt (R-5), two routes.** Recommended: save the edit as a new step version through
  a change set and continue with it through a fork, shown as awaiting review where review is
  required. Later, if wanted: a one-off run override recorded in provenance as an override.
- **Defaults (R-5).** "Use as default next time" names its scope: this attempt, the rest of this
  Thread, new Threads in this project (a versioned preset), or the Workflow itself (a new version
  through review). A step with all-default inputs runs on its own only if its saved start policy
  is automatic (W-7, T-7); a filled form never counts as a person's approval.
- **Changes and errors (R-6).** Separate actions: Try again (new attempt, same definition); Run
  again from this step (later results reopen); Skip; Use a recovery step (gets the failed attempt's
  result and problem); Edit and try again (new version, fork). No automatic retry of paid calls
  (T-11).
- **Fresh, continue or branch (R-7).** Starting from a document with runs: Start fresh, Continue an
  existing Thread, or "Branch from step…" (a fork). The server's fork preview decides what is kept.
  A history tree of Threads, first as an indented list.
- **No modal (R-8).** Start opens the split workspace at once, with setup in the Thread pane;
  opening it calls no model. Modals stay for short consequential confirmations.
- **Build order:** 1 focus and notation; 2 prepared inputs and inline start (server contract);
  3 change and recover; 4 defaults and release labels.

**Decided (27 Oct).** The researched layout is accepted, with one change: the step's controls sit in
the place of the current step, not after the message box. There you can edit the step in place,
swap it for another step with the same input and output, or with just the same input, from an
expanded list, or create a new step with that input. Changing a step this way can split off a new
Workflow derived from the old one. Prompt edits: option a, recorded. Whether a change edits the
existing Workflow or creates a new one must always be clear. [His words](sources/johannes-intent-2026-10-27-frontend.md#data-model-the-current-step-as-the-place-to-edit-editing-or-deriving-a-workflow-f19-f33)

**What the backbone supports (27 Oct).**
- **Edit the Workflow:** a changed step makes a new step version and a new version of the Workflow
  that pins it, in one reviewed change set (`docs/components/workflows.md` W-5). Threads keep the
  version they started with. Built.
- **Continue the run with the changed Workflow:** a fork with another Workflow version keeps the
  unchanged steps before the first changed one and continues there (`threads.md` T-10 and "As
  built: fork continuation and reruns", 26 Oct). Built.
- **Split off a derived Workflow:** P-16 (`processes.md`, his request of 21 Oct) designs it: a new
  Workflow with `derived_from` naming the exact source version, sharing the pinned steps with no
  copies, `dmwp:derivedFrom` in the process vocabulary, and "Derived from" links both ways. Only
  proposed: today `derived_from` holds a Thread entry only (`core-skills.md:194`); the format,
  vocabulary export and reverse lookup are follow-ups.
- **Offer steps by matching input and output:** needs the typed inputs and outputs of F28. Not built.
- DMW's rule so far: reuse unchanged is a pin, a copy only on purpose with `derived_from`
  (`process-governance.md:297`).

**Decided (27 Oct).** Editing a step in a run asks one question with two named actions:
"Update ‹Workflow› to 1.3.0" (a new version of the same Workflow, for everyone after review; the
default when you curate it and its purpose stays) or "Save as a new Workflow derived from
‹Workflow› 1.2.0" (its own name, starting at 1.0.0; the default for a library Workflow you don't
curate, or when the method changes). Either way the current run continues as a branch.

[His words](sources/johannes-intent-2026-10-27-frontend.md#update-or-derive-as-two-named-buttons-f33)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F34 · One top bar, sidebars beneath it, and no private navigation

**At stake.** The Thread view has its own "Document" and "Ontology" buttons and its own document
pane; the split view's right pane has its own section bar; the sidebar starts at the top of the
window.

**Decision (27 Oct).**
- The Thread's "Document" and "Ontology" buttons go: the top bar's navigation and the split view
  do that job.
- The top bar is fixed and full width from the start; sidebars start under it, so the split
  view can have two sidebars.
- Profile › user settings gets a choice of sidebar layout, and language and theme move there too
  (as F14 A).
- A Sol helper audits the whole app for this "split-brain" pattern, for the orchestrator
  (`.local/ux-review/split-brain/report.md`, running).
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Audit back (27 Oct).** The Sol audit (`.local/ux-review/split-brain/report.md`) found 22 places,
SB-01 to SB-22, each with file:line, owner, fix and size:
- **Private splits and second navigation:** the document's own split (SB-01); the Thread's own
  document and ontology split and its buttons (SB-02); the `?beside=` link protocol beside the
  shell's split and swap (SB-03); the ontology addressed two ways (SB-04); the framed right pane
  mounting a second shell and section bar (SB-05); the Reviews page dropping and restoring the
  shell's state (SB-07).
- **Work that starts in a modal instead of the Thread view:** "Start a Thread" and "Run this
  Workflow" (SB-08); the segment's own start button (SB-09); "Ask the agent" from items, Workflow
  pages and graph cards (SB-10); "New … with the agent" in the Library (SB-11); "Write with the
  agent" on top of edit forms (SB-12); two components that create Threads, with separate
  first-message handling (SB-13); two answers to "which Workflow fits these inputs" (SB-14); the
  import dialog that never opens its update Thread (SB-15); Open, Edit and Ask as three surfaces
  for one item (SB-16); direct edits with their own change-set flow and a separate Reviews page
  (SB-17); "Keep as memory" as a modal plus the Memories section (SB-18); "Run on many
  documents" (SB-21); the fork dialog (SB-22).
- **Duplicate presentation:** the Library shown in the sidebar and on the page at once (SB-19);
  the step strip and the graph shown together in a Thread (SB-20).

**Root cause.** The shell has a split view but no way for a feature to say "open this route
beside"; the only `open()` takes no route (`shell/splitView/useSplitView.ts:22`). The older specs
asked for the duplication: `docs/components/web-app.md:29` keeps the Thread's private beside
split, WA-2 (`:47`, `:54`) requires a framed app with its own section bar, `threads.md:725` asks
for a separate segment start action, and WA-9 (`:242`, `:261`) requires an import dialog that ends
in its own summary. Nothing in the lint rules says who may render another route or start work.

**Proposed contract (for the orchestrator).** One workspace owner places every page; features
ask it (`workspace.open(route)`, `split.open(route)`, `split.close()`, `split.swap()`), and
`threads.prepare(intent)` opens the Thread view in preparation mode for run, edit, import, batch
and fork. A check rejects `beside` state and work-starting modals outside the owner, starting from
a shrinking baseline. Order: the boundary first, then the two private splits and old links, then
starting work, then import, direct edits, reviews and memories; the specs WA-1, WA-2, WA-9, the
segment action and the authoring entry points are rewritten around the one owner.

**Decided (27 Oct).** The audit's contract is accepted: one owner places every page, starting any
work opens the Thread view in a preparation state, an automated check with a shrinking baseline,
and the old spec sections rewritten around the one owner. "Easier to maintain and overall more
robust." [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Clarified (27 Oct).** Nothing starts in a modal: every one of those actions starts in the Thread
view, and their modals go. The only modal left is the simple question when opening the Thread view
would replace a pane of the split view. Remove as many popups that block the rest of the app as
possible.
[His words](sources/johannes-intent-2026-10-27-frontend.md#no-work-starts-in-a-modal-f31-f34)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F35 · v1's random, previous and next buttons

**His words (27 Oct).** They were at the top of v1's sidebar and are missing; bring them back.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)
**Fact.** They exist in v2 above the document list in the Documents sidebar
(`frontend/src/features/sources/sidebar/SourcesSidebar.tsx:67`, `DocumentNavigationControls.tsx`).
In his screenshots the sidebar was closed, so they were hidden.
**Open question (for him):** also show them on the document page when the sidebar is closed.

**Decided (27 Oct).** No: the buttons stay at the top of the Documents sidebar only. The sidebar is
for navigation; the page stays focused on the regest. Consistent design. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F36 · The Library: steps, fewer categories, and one way to open a step

**At stake.** Workflows › Library has eight tabs: Workflows, Steps, Prompts, Tools, Skills,
Artifacts, Capabilities, Label lists. In RG, Steps says "This project has none yet" although the
Workflows have eleven steps: the Library lists only the project's own items at `main`
(`frontend/src/features/workflows/library/libraryItems.ts:9`), and RG's Workflows run steps from
the DMW library it pins (`docs/components/process-governance.md` PG-5; RG keeps only its bindings
and data, line 293). Steps are separate, versioned items that Workflows pin by version (W-5), so
they are saved and reusable one by one, contrary to his reading. A graph card offers "Open the
step", "Edit…" and "Ask the agent".

**Decision (27 Oct).**
- The data model is consistent: any step a project can use shows up, including those from the
  libraries it pins.
- Fewer categories: many of the eight are the same thing.
- "Open the step" and "Edit…" are one: opening a step opens it editable, in the edit-a-step
  Thread view. "Ask the agent" is that same Thread view; in it you choose which Workflow (with
  an agent, or by hand) to use, among those whose step input and output fit.
- A separate Steps view in the Workflows panel is not needed: the Workflow view lets you browse
  the step library to see which steps you can add.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Open question (for him):** which categories remain.

**Decided (27 Oct).** The Library overview page goes completely. Steps are seen within the
Workflows; resources are reached from within the Workflows too. A step is created through a
step-proposal Workflow, edited from within the Workflow, and added to a Workflow by choosing from a
list (a dropdown, or an industry-standard design to propose). Editing or creating a step opens the
Thread view at the first step of that Workflow's run. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F37 · Making a prompt or another item is a Thread, by agent or by hand

**At stake.** "New prompt with the agent…" opens the modal "Ask the agent" (Workflow: Free
Thread; first message "Please write a new prompt for this project and propose it in a change
set:"); Start does create a Thread.

**Decision (27 Oct).**
- No modal: it opens the Thread view directly.
- Besides the agent, a manual Workflow can make the same item: same input type, same output type.
  Anything with matching input and output types is offered as a choice.
- The step description says exactly which inputs to give and which outputs to expect; that
  description builds the Thread's first view.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F38 · Artifacts: search and filter by type

**At stake.** Library › Artifacts is a flat list with "Filter by name".

**Decision (27 Oct).** A real search over artifacts, like the documents' one, with an advanced
semantic (vector) option only if that isn't too costly, following industry practice; and a
filter by type. The flat list doesn't scale.
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F39 · Model capabilities: fetched, kept with the models, and a connect button

**At stake.** Library › Capabilities holds "capability overrides" items such as "Context sizes the
host checked". Capabilities are already discovered: reported by providers, probed and observed;
overrides only fill or correct gaps, because DMW never guesses an unknown value such as a context
size (`docs/components/capabilities.md`, sources `override_project`, `override_host`,
`reported`, `probed`, `observed`, lines 48-94). The guide's step 1.7 asks for such an override
when `context_tokens` is unknown.

**His direction (27 Oct).** Fetch what can be fetched. Model metadata belongs where the models
live, with the connector, not as a Library category. Where a model is picked, a button connects
the connector if none is connected (F32).
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Open question (for him):** keep project-level overrides at all, and if so, set them where the
model is picked rather than in the Library.

**Decided (27 Oct).** Yes: the Capabilities tab goes; where a model's context size is unknown, DMW
asks where the model is picked and saves the answer as a reviewed project setting; facts about one
PC stay in its connector. If the information can't be retrieved, entering it there in input fields
remains valid. [His words](sources/johannes-intent-2026-10-27-frontend.md#answers-breadcrumb-versions-search-navigation-buttons-library-capabilities-chat-insertions-release-permission-groups-the-split-brain-fix-f17-to-f40)

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F40 · The Workflow graph: typed ports, required or optional, and a clear legend

**At stake.** Ports are named by each step's own input and output names (D1 of the graph design,
accepted 26 Oct): "corpus", "expanded", "guideline", "labels". The legend explains four lines:
solid "An earlier step's result, into the input it fills"; dashed "Read from the project, or
prepared beforehand"; thin "Then: runs next, nothing passed"; dotted "runs only when someone
starts it" (`frontend/src/features/workflows/graph/edgeKinds.ts`, `en/workflows.json:328-333`).
Each output has a dot where its edge starts; an input row on a card's left edge also has a dot
where an edge lands, which the legend doesn't show. Tabs on a card's top edge are inputs read
from the band above; rows on the left are inputs an earlier step fills; rows on the right are
outputs; an output no later step uses is hollow. A card opens to Does, Prompt, Reads, Gives,
Agent, with "Open the step", "Edit…", "Ask the agent".

**Decision (27 Oct).**
- Each port shows its data type, and whether it's required (solid outline) or optional (dotted
  outline).
- The legend explains every mark that appears, including the dot where an arrow lands.
- Each step card links to the step and lets you edit it (one action, F36).
[His words](sources/johannes-intent-2026-10-27-frontend.md#starting-from-a-document-the-thread-view-the-library-the-workflow-graph-f29-onward)

**Missing information (to propose):** each input's type, required or optional, and default;
which inputs a person must give at the start; the step kind at a glance; in a run, each step's
state.

**Research (27 Oct, R-10).** A port shows purpose and type together ("Candidate claims ·
Annotations"); required ports have a solid outline, optional ones a dotted one (DMW's own
convention: no tool establishes it); type as visible text, colour optional; connection state is a
third fact ("Default", "Missing", "Waiting for step 2"). Legend: Passes a result (solid); Reads a
saved input (dashed); Then (thin); Waits for Run (dotted, with a chip); Required input; Optional
input; Data type; Output not used later (hollow). One rule beneath: "Circles are ports. Arrows show
direction. Crossings do not connect. Run states use labelled badges." Today's legend draws a dot
only on the result sample and uses different arrowheads; the samples should be drawn by the same
components as the canvas. The card title links to the step; Edit is visible without scrolling.

**Passed on.** Yes, 27 Oct, night (F19 to F40 handoff).

## F41 · Previous, random and next at the very top of the Documents sidebar

**At stake.** After batch 5 the buttons sit below Document ID, the search, Import and the corpus
name, above the document count.

**Decision (27 Oct, demo round).** Move them to the top of the sidebar, above everything else.
This refines F35 (they belong in the sidebar, not on the page).
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45)

**Passed on.** Yes, 27 Oct, before lunch.

## F42 · The split question: buttons that say what they do, and × cancels

**At stake.** The dialog reads "Open in split view? Yes shows it beside this page; × opens it here
instead." with a Yes button, so × means "open here". That followed F31's spec ("if not we just
start the thread in their mono view").

**Decision (27 Oct, demo round).** He corrects his own spec: both choices are buttons named for
what they do (for example "Open beside" and "Open here"); × closes the dialog and cancels the
action; a click outside the dialog cancels too. Supersedes F31's "× starts in the single view".
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45)

**Passed on.** Yes, 27 Oct, before lunch.

## F43 · A clean demo before the next build

**Decision (27 Oct, demo round).** Before the next demo build, not now: clean up so the old test
Threads (testmodelling, Draft competency questions…, Ready A …, Update Repertorium Germanicum
to…, Build the annotation guideline …) are gone, and the demo starts clean.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45)

**Passed on.** Yes, 27 Oct, before lunch.

## F44 · Settle and snooze Threads, as in T3 Code

**Decision (27 Oct, demo round).** Threads can be settled (archived), as T3 Code does it, and
snoozed: a snoozed Thread wakes again after a chosen time and shows a "Woke" badge, as in T3 Code.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45)
**Reference:** T3 Code's own model: a settled thread leaves the active list and can be listed
again; a snoozed thread wakes early only when it asks for something or fails, and completed runs
keep it snoozed (the T3 thread-list tool's description in this session).

**Passed on.** Yes, 27 Oct, before lunch.

## F45 · Split view: each pane scrolls on its own

**At stake.** In split view the whole page scrolls instead of the pane under the pointer, so the
panes scroll away and leave the lower half of the window empty (his screenshot of a Thread beside
the Documents list).

**Decision (27 Oct, demo round).** A proper fix: each pane scrolls on its own, the page itself
doesn't scroll, and nothing can be scrolled out of view. It belongs to the one workspace owner of
F34 (the shell's layout), not to each page.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-feedback-round-27-oct-morning-sidebar-buttons-the-split-question-a-clean-demo-settling-threads-the-split-scroll-bug-f41-to-f45)

**Passed on.** Yes, 27 Oct, before lunch.

## F46 · The Connectors page leads with "Set up my PC"

**At stake.** Profile › Connectors shows a "Setup guide" button at the top right, then "To pair a
PC, run this on it and approve the code it shows: `dmw-connector pair http://localhost:5173`" and
"Enter a code", then one card per connector with Revoke.

**Decision (27 Oct, demo round).** A "Set up my PC" button at the top, not hidden away; the pair
command stays below it as the alternative. If a guide is needed, that button runs it
automatically; no separate guide button.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-set-up-my-pc-first-f46)

**Fact for him.** Revoke is final for that connector: the server marks the device revoked and
refuses its signature afterwards (`connector_revoked`, `docs/components/accounts.md:31`, `:83-84`,
`:121`). Nothing is kept to reconnect it; it has to be paired again with a new code.

**Added (27 Oct, demo round).** The box "What a connector does" at the bottom of the page is
redundant there and goes. Explanations like it live behind the "?" help menu (F7, F13), as the
page's help article.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-set-up-my-pc-first-f46)

**Passed on.** Yes, 27 Oct, before lunch.

## F47 · Getting the connector: as simple as possible

**At stake.** The setup guide's step "Get the connector" asks the user to install Node.js 24 LTS,
then to get the connector from an administrator or build it from the DMW repository (`npm ci`,
`npm run build`, `npm link`). How users get the connector is the open question OB-Q1
(`docs/components/onboarding.md` OB-3, lines 203-232): (a) the DMW server serves a built,
hash-pinned bundle; (b) an npm package; (c) a GitHub release download; (d) clone the repository.
All four still need Node 24 on the PC. Signed installers and running as a background service were
planned for after the MVP (`docs/components/connector.md:502`).

**His direction (27 Oct, demo round).** This is too tedious for end users. Make it as simple as
possible. DMW runs on a server and its frontend in the user's browser; the connector "just needs
to work".
[His words](sources/johannes-intent-2026-10-27-frontend.md#getting-the-connector-must-be-simple-f47)

**Proposal (not yet accepted).** The DMW server serves the connector itself, as OB-3 (a) proposed,
without the Node prerequisite:
- "Set up my PC" (F46) detects the PC's system and shows one command to copy, with the server's
  address and a one-time pairing code already in it (PowerShell on Windows, a shell line on macOS
  and Linux), as Tailscale, ngrok and GitHub's self-hosted runners do; plus a plain download link.
- The command fetches a self-contained connector (its own runtime bundled, so no Node install),
  checks its SHA-256 against the server's manifest, installs it for the user without
  administrator rights, pairs it with the code (the user only confirms in the browser), and
  starts it in the background and at sign-in.
- The page then shows the connector online and checks the agents: Claude Code or Codex installed
  and signed in, with links to their official installers if not.
- Updates come from the server, so the connector always matches its protocol.
- Later: signed installers. The trade-off OB-3 names stays: the server is the trust anchor for
  the download, which fits a self-hosted installation whose operator is trusted with the data.
- To check before building: whether the connector's native parts (such as `@napi-rs/keyring`)
  bundle into a single executable on Windows, macOS and Linux.

**Added (27 Oct, demo round).** If Codex or Claude Code is not installed, the setup asks and
installs it automatically, asks whether the user has an account with that provider, and guides
them through setting it up (signing up if needed, then signing in). The connector's CLI already
has `agents login` (`docs/components/onboarding.md:35`); the installers would be the providers'
official ones. His reply builds on the proposal above; whether that proposal counts as accepted is
asked in the thread.
[His words](sources/johannes-intent-2026-10-27-frontend.md#getting-the-connector-must-be-simple-f47)

**Decided (27 Oct, demo round): no console for the user.** Historians must never have to open a
console. The copied command is only the backup. The main path is simpler than Tailscale's.
[His words](sources/johannes-intent-2026-10-27-frontend.md#getting-the-connector-must-be-simple-f47)

**Proposal for that main path (not yet accepted),** as Zoom, Slack, Dropbox or GitHub Desktop do it
for non-technical users:
1. "Set up my PC" offers one download button for the PC's system: a normal installer (Windows
   `.exe`, macOS `.pkg`, Linux AppImage), installed per user without administrator rights.
2. The user double-clicks it. The installer sets up the connector with its own runtime, registers
   a `dmw-connector://` link, starts it in the background and at sign-in, and shows a small tray
   icon with its state ("Connected to DMW").
3. Back in the browser, a "Connect this PC" button opens that link with the server's address and a
   one-time pairing code, so pairing needs one click and one "Approve"; the user never types a
   code.
4. The agent setup follows in the same guided way (installing Claude Code or Codex, the account
   question, signing in), with buttons, not commands.
5. The copied command and a plain download stay as the backup for technical users.
**Needs his decision:** code signing. Unsigned installers trigger Windows SmartScreen and macOS
Gatekeeper warnings ("unknown publisher"), which historians will read as danger. Signing needs a
Windows code-signing certificate and an Apple Developer account, both paid yearly.

**Defect (27 Oct, demo round).** Following the guide fails: `dmw-connector pair
http://localhost:5173` answers `command not found`, because nothing installs the command; the demo
runs its connectors from the build folder (`connector/dist/cli/main.js`).

**Decided (27 Oct, demo round): a downloadable installer that manages everything on the PC side.**
This settles the main path of the proposal above: the user downloads an installer and runs it,
and it sets up, pairs and starts the connector and the agents. OB-Q1 is answered this way. Still
open: code signing.
[His words](sources/johannes-intent-2026-10-27-frontend.md#following-the-guide-fails-a-downloadable-installer-instead-f47)

**Decided (27 Oct, demo round): unsigned for now.**
[His words](sources/johannes-intent-2026-10-27-frontend.md#code-signing-unsigned-for-now-f47)
**What that means, and the usual ways around it (to verify before real users):**
- **Windows:** an unsigned installer shows SmartScreen's "Windows protected your PC"; the user
  clicks "More info", then "Run anyway". The setup page shows that with a picture, so it doesn't
  look like danger. Cheaper ways to sign later: a code-signing certificate through the university
  (German universities can get them through DFN and GÉANT's certificate service; ask the IT
  department), Microsoft's cloud signing service (a small monthly fee, no hardware token), or
  free signing for open-source projects (SignPath Foundation).
- **macOS:** an unsigned, unnotarised installer is blocked; since macOS 15 the user has to allow it
  under System Settings › Privacy & Security › "Open Anyway". The only clean fix is Apple's
  Developer Program (paid yearly) for signing and notarisation; worth it once Mac users exist.
- **Linux:** an AppImage needs no signature.

**Kept on record (27 Oct).** He asked to keep the university route for signing: a code-signing
certificate through DFN and GÉANT's certificate service, via the university's IT department, before
real users get the installer. Also saved in the companion's project memory (`connector-code-signing`).
[His words](sources/johannes-intent-2026-10-27-frontend.md#keep-the-signing-route-a-tray-icon-for-the-connector-f47-f50)

**Passed on.** Yes, 27 Oct, before lunch.

## F48 · Actions are buttons, not text links

**At stake.** "Enter a code" on the Connectors page is a green text link. Several such links sit
close together on some pages, which makes them hard to tell apart and to hit.

**Decision (27 Oct, demo round).** Things like this become proper buttons. As common practice
puts it: a link goes somewhere, a button does something. An action the user starts (Enter a code,
Import, Render, Report a problem …) is a button; plain text links stay for navigating to another
page or document, and not several in a row.
[His words](sources/johannes-intent-2026-10-27-frontend.md#actions-as-proper-buttons-not-links-f48)
**To do with it:** a check through the app for actions shown as links, as part of the F34 cleanup.

**Passed on.** Yes, 27 Oct, before lunch.

## F49 · Connectors shown per provider, as in T3 Code

**At stake.** Profile › Connectors shows one large card per paired connector (in the demo, "Clickpath
pc1" and "Clickpath pc2", two connectors on the same PC, made for the two-PC demo), each with
system, version, key fingerprint, presence, pairing time and a table of routes. Both list only
Codex: the demo's `connector.toml` configures only `[agents.codex]`. Adding Claude Code means
editing that file on the PC (`[agents.claude-code]`, `docs/components/connector.md:126-132`);
nothing on the page offers it. The connector runs any agent that speaks ACP (Agent Client
Protocol) and API routes for OpenAI, Anthropic, Gemini and OpenAI-compatible servers; OpenCode is
not in DMW's docs or tests.

**Decision (27 Oct, demo round).** Like T3 Code: simple, condensed cards, one per provider (Claude
Code, Codex, OpenCode and so on). Each card shows whether that provider works and lets you connect
it there; it says plainly where to connect Claude and how to add OpenCode.
[His words](sources/johannes-intent-2026-10-27-frontend.md#one-card-per-provider-as-in-t3-code-f49)
**Follows from F47 (no console):** enabling an agent happens from this page, not by editing
`connector.toml`. The PC and connector details (fingerprint, version, Revoke) become secondary,
for example a small "This PC" line under the cards.
**To check:** OpenCode through its own ACP mode, as a supported provider.

**Passed on.** Yes, 27 Oct, before lunch.

## F50 · The connector in the tray: always visible, in the user's control

**At stake.** After pairing, the user can't tell where the connector runs. The pairing page says
"The connector notices this on its own at its next check; you can close this page." In fact
`dmw-connector pair` ends after "Paired" (`connector/src/cli/commands/pairCommand.ts:45-49`) and may
ask the user to add `[[servers]]` to the configuration file; nothing runs until `dmw-connector run`
is started in a terminal, and it stops when that terminal closes. Nothing on the PC shows its state.

**Decision (27 Oct, demo round).** A tray icon or something similar, as is standard, so the user
sees where the connector runs and stays in control.
[His words](sources/johannes-intent-2026-10-27-frontend.md#keep-the-signing-route-a-tray-icon-for-the-connector-f47-f50)
**Proposal (not yet accepted),** as Tailscale, Dropbox, Docker Desktop and Ollama do it: a tray icon
(menu bar on macOS) whose colour shows the state (connected, working, offline, needs attention),
with a menu: the server it is connected to and the account; the agents and whether each is ready;
"Open DMW"; "Pause" and "Resume"; "Start at sign-in" on or off; tool approvals waiting, with a
notification; "Show logs"; "Quit". The installer of F47 puts it there; the pairing page then says
"Look for the DMW icon next to the clock".

**Passed on.** Yes, 27 Oct, before lunch.

## F51 · The Workflow graph: view first, Edit on every card opens a Thread

**At stake.** Clicking a card in the graph opens a modal for editing the whole Workflow. Opened
cards offer "Edit…" and "Ask the agent".

**Decision (27 Oct, second demo round).** The standard action is simpler: viewing the Workflow.
Every card, steps and inputs alike, has an Edit button for that one element. Edit opens a Thread
(the edit Thread of F36), not a modal; inside a Thread a modal is acceptable, as discussed (F34's
split question). "Ask the agent" goes: the edit Thread offers the agent or the manual way (F36).
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F52 · "Run this Workflow" carries the Workflow into the Thread

**Defect (27 Oct, second demo round).** After "Run this Workflow…" the Thread view doesn't load the
chosen Workflow as the one being run. Decision: the chosen Workflow carries over as the context; the
Thread view may still offer going back to choose another one.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F53 · Closing the split keeps the active pane

**Defect (27 Oct, second demo round).** The split button, with both panes open, closes the right
pane. Decision: closing keeps the active pane (F22) open and closes the other.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F54 · Thread states named as in T3 Code

**Decision (27 Oct, second demo round).** "Waiting for you" ("Wartet auf Sie") becomes "Input"
("Eingabe"); Thread states use the same names as T3 Code throughout.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F55 · Going live happens on its own

**At stake.** A new Thread is "Saved" and says "Put the Thread live on your connector to run its
steps"; the user has to press "Go live…" and pick a connector and agent.

**Decision (27 Oct, second demo round).** When a connector is connected, this is automatic for a
Thread you open or start yourself. Only taking over someone else's Thread makes an explicit step
sensible. He asked why the design exists and what the industry standard is; that explanation
follows after lunch.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)
**For the build (interpretation):** use the connector and agent the person used last, or the only
ready one; show which one runs it in a small line with a "Change" button.

**Decided (27 Oct, after lunch).** Your own Thread runs automatically on your last-used connector
and agent, or the only ready one; a small line "Runs on: ‹PC› · ‹agent›" with **Change**. Someone
else's Thread: you read it, and **Take over** (with a short confirmation that it then runs on your
PC and subscription) makes the agent work for you. With no connector online, one line with "Set up
my PC". Why the old design existed: the agent runs on the host's PC, subscription and files, and in
a shared Thread everyone's requests spend the host's subscription (`docs/components/threads.md`
T-8, T-9); that holds for someone else's Thread, not for your own.
[His words](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7)

**Passed on.** Yes, 27 Oct, after lunch (decided version).

**Decided (29 Oct, about 04:05 Berlin; W-07).** Option (a): the line says only where, "Runs on:
‹PC›" with **Change** for the PC; the LLM has its own "Runs with" row. His words: "(a) … Yes its
basically same as in T3 code no?"

## F56 · The current step: generated input cards, prefilled

**Decision (27 Oct, second demo round).** The current-step view is simpler: the step's input cards
are generated, and everything that already has a value is prefilled, for example a prewritten
prompt. This sharpens F33. He doesn't understand many of the view's lines ("Nur Menschen lesen
das", "Ausführen wartet auf: units", "Aus dem Projekt", "Fehlt" …); a clarification follows after
lunch, and the wording is to be cut down.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Decided (27 Oct, after lunch).** The view shrinks to the step, one question where an input is
missing (for example "Which entry?" with a document picker), a Run button and the message box.
"Gespeichert" and "Von Ihnen gehostet" become the "Runs on" line (F55); tool-call density moves to
settings; "Leave Workflow" moves under "More"; inputs found automatically fold under "Filled
automatically (n)"; Skip, Edit this step, Swap and New step sit under one "Change step" button; "Nur
Menschen lesen das" becomes one clear switch, "Message to: people / agent". Things can come back
when a need shows. Lay it out thoughtfully for the use cases it serves, and design it modularly,
derived from the underlying data model and machinery.
[His words](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7)
**Found while explaining:** "units · Fehlt" in his screenshot is the text of the entry being worked
on. The Thread was started from the Workflows page, so no document was ever chosen (F28, F31).

**Superseded in part (28 Oct, design pass K-06).** "Leave Workflow" under "More" is superseded by
F67 ("nothing crucial under More"), which is newer; there is nothing to build for it. The "Message
to: people / agent" switch is superseded by F70, which removed it.

**Passed on.** Yes, 27 Oct, after lunch (decided version).

## F57 · The connector flow, and the demo's revoked connectors

**Findings (27 Oct, second demo round).**
- He revoked the demo's two connectors while testing ("2 widerrufene Connectors"); both demo
  connector logs now end with "This PC was revoked in the web app. Pair it again to use it."
- His own "Kraris-GPTler connector" is paired but not running: `dmw-connector run` is not
  installed, and pairing asked him to add `[[servers]] origin = "http://localhost:5173"` to
  `%APPDATA%\DMW\connector\connector.toml` by hand; that file does not exist. So nothing runs.
- The flow has too much text and too many steps: the guide, the "Agent und Connector" dialog and
  the Connectors page each explain it differently.

**Decision (27 Oct, second demo round).** Much simpler (F47 to F50): pairing writes its own
configuration and starts the connector; no manual file edits, no terminal commands; one short
message in one place.
**For the demo now:** re-pair or replace the two revoked demo connectors so Threads can run again.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F58 · Fork, with GitHub's fork icon

**Decision (27 Oct, second demo round).** "Abzweigen" reads as a literal translation. The button
shows GitHub's fork icon, with a clear label or tooltip.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F59 · A vertical layout for Workflow graphs

**Decision (27 Oct, second demo round).** A setting to switch the graph to a vertical layout: the
main line runs top to bottom on the left, the inputs and extras sit to the side. For phones, other
devices and the split view.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F60 · A shorter legend

**Decision (27 Oct, second demo round).** The legend has redundant entries (for example "Wartet auf
Ausführen" shown twice, once as a chip and once as text). Keep what is useful and make it concise.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)

**Passed on.** Yes, 27 Oct, before lunch.

## F61 · Card kinds in the graph: three step kinds, one typed input card

**His words (27 Oct, second demo round).** He doesn't understand the "Corpus description" artifact
card (Edit, Ask the agent, "Erstellt von: Von Hand erstellt", Version 429729, "Typ nicht
deklariert"). He asks what artifacts, sub-workflows and label lists have in common, whether the
architecture can be unified, and expects tool steps, agent steps and person steps. Step kinds should
differ slightly in colour, fitting the theme. He also asks what "corpus · Item" means.
[His words](sources/johannes-intent-2026-10-27-frontend.md#second-demo-round-27-oct-before-lunch-the-graph-run-this-workflow-split-close-labels-going-live-the-step-view-the-connector-fork-layouts-card-kinds-f51-to-f61)
**Workable now:** a slight colour per step kind (tool, agent, person) that fits the theme.
**After lunch:** what the input cards are, whether they unify, what "Item" and "Type not declared"
mean (with ADR-0032's revision to open, ontology-defined types).

**Decided (27 Oct, after lunch).**
- **Steps** on the main line are tool, agent or person, each with a slight colour of its own. A
  sub-workflow is a collapsible group of steps on the main line, not an input card.
- **Inputs** in the band above share one card style for everything read from the project. Each
  shows its type from DMW's ontology (for example "Corpus description", "Label list", "Guideline")
  instead of "Item" or "Type not declared", its version (1.2.0, F29), "made by hand" or "made by
  ‹Workflow›", and **Edit**, which opens a Thread.
- Input cards may grow complex; they must be built from modular, reusable parts, with no repeated
  work in different places.
[His words](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7)
**Explained:** "corpus · Item" is the slot the prompt fills (`{corpus}`) and a generic kind meaning
"some versioned project item"; "Typ nicht deklariert" means the item has no data type yet;
"Version 429729" is a hash.

**Passed on.** Yes, 27 Oct, after lunch (decided version).

## F62 · The DMW core project is protected, greyed out and for administrators

**Decision (28 Oct, demo round 3).** In the project list, the DMW basis (the project "DMW", the
read-only core of ADR-0037) is greyed out, reachable only for administrators, and marked by a
slightly different colour or a marker that says it is protected basis tooling.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward) · [his question](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-27-oct-late-evening-the-project-list-f62-onward)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F63 · Project-specific tooling lives in its project; the DMW basis is inherited and swappable

**At stake.** ADR-0037 D4 moved RG's own Workflows and tools ("Update the source", "Render the
regests") out of the DMW library into a separate project "RG library", which RG pins. He asks why
they don't live in the RG project itself: it inherits the DMW basis, it already sorts items by
kind, it will build its own tooling and vocabulary through the process, and further projects would
do the same. The companion's sentence "you don't work in them, your projects only use them" was
wrong for the RG library.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)
**Proposal (not yet accepted):** RG's own items move into the RG project; a separate library project
exists only for items several projects share. The DMW core stays a library.

**Decided (28 Oct).** Yes: RG's own items move into the RG project; library projects only for what
several projects share. Added: inheriting the DMW basis is set up by default when a project is
first set up, and shown on the projects overview. A project can move to a newer DMW basis
seamlessly by swapping it, or add another basis (for example "DMW v2") itself; project-specific
items keep growing inside the project. [His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)

**Built (29 Oct, the move of RG's items).** The RG seed carries "Update the source" and "Render the
regests", their steps and tools, as RG's own items (`server/seed/rg/items`), with their item IDs; no
"RG library" project is made or pinned. The default basis on setup and the swap stay open.

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F64 · The regest viewer belongs fully in the Documents page

**Decision (28 Oct, demo round 3).** Daniel's regest viewer is incorporated fully into the Documents
page. This moves it from F11's Regests tab on the Data model page.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)

**Sharpened (28 Oct).** The regest viewer is not a tab on the Data model page. It sits on the
Documents page: a regest shows what has been added to it (annotations, extracted data) when there
is something, the way v1 showed annotations on an entry. The "Regests (prototype)" tab goes. It was
built from F11 and the companion's answer to the release-workflow helper (27 Oct), before F64.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F65 · The top bar: sections that read as one, centred

**His words (28 Oct, demo round 3).** "Data model" with its space reads like two sections. He asks
for a design that fits better, and for the sections and the split controls to sit in the middle of
the top bar where possible.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)
**Proposal (not yet accepted):** keep "Data model" (German "Datenmodell" is one word anyway) and make
each section a clearly bounded button in a segmented bar, so no label can read as two; centre the
bar and the split controls in the top bar.

**Decided (28 Oct).** Yes: "Data model" stays; each section is clearly bounded, keeping the
consistent design of the bar, not as regular buttons; the sections and the split controls are
centred in the top bar. [His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F66 · The avatar without a square frame

**Decision (28 Oct, demo round 3).** The profile picture in the top bar has no extra square around it.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F67 · The Thread view, round 3

**Decisions (28 Oct, demo round 3).**
- Remove "Shows the library at main. Proposed items appear once merged." from the Add… popover.
- Replace "The host has not chosen an agent yet." with a button that connects or opens the connector
  menu. The host is the person whose PC runs the Thread; when that is you, the text says so.
- Details show no commit hashes, Python versions or similar. For a tool, show a short description of
  what it does and a way to look at its code.
- The Problem entry is shorter.
- The way from a Thread to its Workflow, to edit it or save it with a changed step, must be visible.
- Header controls on one level, without extra text beside them; nothing crucial hidden under More.
- The first entry's Details, repeating the header's information, go.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)

**Defects found.**
- Add… with the filter "Tool" in RG finds nothing. RG's tools live in the RG library and the DMW
  core, and the library search reads the project's own content index
  (`server/src/dmw/content/services/process/process_discovery.py:50-79`, read, not run).
- The Thread went live on the connector "Clickpath pc1" but no agent route was chosen, so a message to
  the agent fails ("The host has not chosen a route for this Thread yet"). F55 says your own Thread
  uses the last-used or the only ready agent.
- A tool step shows "Agent working: Convert the source", though no agent runs a tool step. There is no
  sign of how long it takes.

**Added (28 Oct).** The missing agent is a consistency defect in how the Thread view's input forms
are generated from the step's specification: the agent or route is an input the form should have
offered. Progress: a step over a document-based corpus shows a progress bar (share of documents
done, refreshed about every second) and the elapsed time. [His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F68 · Threads list: smaller row buttons, and renaming

**Decision (28 Oct, demo round 3).** The pin, snooze and archive buttons on a Thread row are too big
and overlap the title; make them small and clear of the text. Threads can be renamed, so the title
fits the work (asked already in F31; not built).
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F69 · The More menu: Go offline, Agent answers every message and Close go

**His words (28 Oct, demo round 3).** Explain and challenge these three.
[His words](sources/johannes-intent-2026-10-27-frontend.md#demo-round-3-continued-28-oct-after-midnight-bfo-the-rg-library-the-top-bar-the-thread-view-f62-onward)
**What they do today** (`docs/components/threads.md` T-8): Go offline detaches the host's connector,
so the Thread is saved and no agent runs; Agent answers every message switches the reply mode from
"when addressed"; Close makes the Thread read-only (forking still works).
**Proposal (not yet accepted):** remove Go offline (it happens by itself when the PC disconnects,
and Pause, if wanted, belongs beside "Runs on"); remove Agent answers every message (the composer's
"Message to: People / Agent" decides per message); merge Close into settle (F44), since both put a
Thread away.

**Decided (28 Oct).** Yes. "Go offline" goes: it isn't the Thread's to own. "Agent answers every
message" goes entirely. "Close" goes: a Thread is settled, as in T3 Code, the reference for this
behaviour; no duplicate. User settings get a configurable auto-settle time.
[His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F70 · The chat is for working with the agent

**Decision (28 Oct).** The Thread's message box is for communicating with the agent and using
DMW's tools to do the work. "Message to: People" goes, with "Agent answers every message". People
don't chat in Threads; curating and reviewing happen through their Workflows.
[His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)
**Consequences to settle (not yet decided):** F21's "@ suggests people", the "@agent" convention,
messages only people read, and how shared Threads (Take over, F55) show other people's work, were
designed for people writing in Threads.

**Added (28 Oct).** People do appear in a Thread, for example as the person who confirmed a review
step, with their avatar, but without free chat. He doubts "@" is how they're reached, and asks
for the industry standard and what is consistent with DMW's design. His expectation for "@": a
shortcut for documents, artifacts, tools and memories. [His words](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories-and-people-in-threads-v4-v7-f70)
**Proposal (not yet accepted):** "@" inserts context only (documents, artifacts, tools, memories);
"/" inserts skills and prompts. People are reached through the Workflow, not by mention: a person
step is assigned to its curators or a group (F18), shows in their "Input" list (F54), and the
Thread shows who answered it, with their avatar. That is how GitHub review requests, BPMN user
tasks with assignees and Camunda's task lists work.

**Decided (28 Oct).** Yes: "@" inserts context only (documents, artifacts, tools, memories); "/"
inserts skills and prompts. People are reached through the Workflow: a person step is assigned to
its curators or a group, shows in their "Input" list, and the Thread shows who answered it, with
their avatar. No people in free chat. [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F71 · User settings as short option cards

**Decision (28 Oct).** All user settings are short, easy, intuitive option cards, like language and
theme in the profile menu. Among them the auto-settle time (F69).
[His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F72 · Reasoning before shapes and competency questions

**Decision (28 Oct).** The process checks first run OWL reasoning, so the SHACL shapes and the
competency questions work on the entailed closure, in the OWL 2 profile configured for the tooling
(OWL 2 DL or another dialect and complexity), which the user can configure. Today the process check
runs shapes and questions with no consistency check (`docs/components/process-governance.md`, the
process check section). The profile that fits is part of the vocabulary review.
[His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F73 · The DMW project is realized: its own data model, the process vocabulary

**At stake.** The DMW project's Data model page says "This version has no ontology module": the
process vocabulary `dmw-process.ttl` lives only in the server's code. ADR-0029 (accepted 26 Oct,
not built) decided V-c: the core stays in code, and the process-model project pins it as an
upstream module at the server's release commit and SHA-256, the way Daniel's ontologies are pinned,
plus reviewed extension modules.
**His question (28 Oct).** How to view the Turtle of DMW's own data model, and why it is missing in
the DMW project. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73)
**Proposal (not yet accepted):** build ADR-0029's V-c pin with the vocabulary rework, so the DMW
project's Data model page shows the vocabulary (Structured and Turtle) from the one file (V5).

**His direction (28 Oct).** Not as file links: the vocabulary is the output of the DMW project
itself, and is seen there, where it belongs. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73)
**Proposal, refined (not yet accepted):** the DMW project's data model *is* the process vocabulary.
With each release, the installation's load (ADR-0037 D1) writes the release's `dmw-process.ttl` into
the read-only DMW project as its ontology module, versioned like a release (F29), and the server
reads the same file, so there is one truth. Every project inherits it with the DMW basis (F63) and
extends it in its own extension module (ADR-0029 V-c). This settles ADR-0029's V-question within
ADR-0037's read-only core.

**Decided (28 Oct).** The DMW project as the project of DMW itself is realized: it carries its data
model, the process vocabulary, which is today "null and void" there. Every term is fleshed out with
English and German labels, a definition and a usage example (V4). He asks where intention and
platform disconnected. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-regests-tab-and-the-dmw-projects-own-data-model-f64-f73)
**The disconnect, found:** ADR-0029 was accepted on 26 Oct and nothing was built; it is on no
backlog (`.local/relay2/next-packages.md` has no entry). PG-1 kept the vocabulary deliberately in
code as server internals. ADR-0037 then built the DMW project from the library seed: Workflows,
steps, prompts, tools, skills, and the process shapes and competency questions that check the
process model, but not the process model itself. Nobody saw the vocabulary on screen, so its
missing labels went unnoticed.

**Added (28 Oct).** Accepted ("I assumed that already accepted now"). The point of having the
vocabulary in the DMW project: a project updates to a newer vocabulary live, with the same update
button as an upstream ontology. A project setting may replace the inherited vocabulary with its own
version, to separate things out. [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F74 · The ownership findings, all twelve

**Decision (28 Oct).** The twelve findings of the ownership audit (`.local/ux-review/ownership/report.md`,
OW-01 to OW-12, source-only, not tested live) are fixed as the report proposes: actions bound to the
named PC (OW-05, OW-06); duplicate decision controls merged on their owner (OW-07 memory review,
OW-08 retry, OW-09 hand-over, OW-10 review navigation); "Use as default next time" carries the changed
values or goes (OW-03); one editor per input in the start form (OW-04); no Close in an embedded editor
(OW-11); explanations move to Help (OW-12); the composer's recipient switch goes (OW-01, F70). The
density switch is F76. [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)
He asked whether they were tested live: no. He wants live checks, and a Lords Command note that
Terra can do very quick computer-use tasks from a specific prompt, releasing the computer when done
(passed to the orchestrator).

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F75 · Ontology references open beside the regest viewer

**Decision (28 Oct).** The regest viewer on the Documents page (F64) uses Daniel's newest version of
his viewer. Its links to ontology terms open the ontology beside it when the split view is open;
when it is closed, DMW first offers to open it in the split view, otherwise opens the ontology in
the same view. A user preference with three options: ask each time (default), always split view,
never split view. [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F76 · View density: owned by the view, default in preferences

**Decision (28 Oct).** The density switch (Compact / Standard / Detailed) belongs to the Workflow page
it sits on and applies to that view only; the user's preferences hold the default for views not yet
set. Not per card. As project tools do it: GitHub Projects and Linear keep display options per view,
Gmail's density is a global default. [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)
Supersedes OW-02's proposal to remove the switch from the toolbar.

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

## F77 · The Data model page: one level, v1's layout, real versions

**At stake (the orchestrator's reading of the code, `frontend/src/features/ontology/page/dataModelTabs.ts`).**
Two navigation rows: five parts for every project (Model, Instances, Checks, "Regests (prototype)",
Releases), and within Model six term kinds (Classes = OWL classes; Relations = object properties;
Values = data properties; Annotations = annotation properties; Individuals in the model = named
individuals the ontology declares, such as fixed values; Relation map = a graph of how classes
connect). The DMW project has no data model (F73), so each tree shows only OWL's empty roots
(`owl:Thing`, `owl:topDataProperty`) instead of saying so. The version label is a Git commit
message ("Seed library: retire the items it no longer ships"), from the library installer. The tree
card has a fixed height, does not fill the page, and repeats the kind as a heading row with a root
indent. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-data-model-page-f77-relayed-by-the-orchestrator-28-oct-about-0130-berlin)

**v1 for comparison** (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/viewer/OntologyViewer.tsx`
and `OntologyViewerPage.tsx` on `dev`): one header with the title and its source (branch and
version), a Structured / Raw (Turtle) switch at the top right, **one** row of term kinds (classes,
object properties, data properties, annotation properties, relations), and a resizable split: the
tree on the left, the selected term's details on the right. Versions were release tags chosen in a
version selector, and an upload bumped major, minor or patch with a changelog.

**Proposal (not yet accepted; the orchestrator's, checked against v1):**
- One navigation level, as in v1. Instances, checks and releases are reached from where they belong
  (the regest view is on Documents, F64; releases as a Workflow; checks with the change), not as a
  second tab row.
- Plain names for the term kinds with a one-line hint each.
- A real empty state when a project has no data model.
- Versions labelled by release (F29), falling back to the date; never a commit message.
- The tree fills the page's height, without the repeated heading or root indent; v1's resizable
  tree and details split.

**Added (28 Oct, from the orchestrator's "model" sweep, `wt/say-which-model`;
`.local/ux-review/model-ambiguity/report.md`).** The only bare "model" left in the UI is this page's
**Model** tab: 6 of the 10 remaining texts are that label or texts naming it (the regests intro, the
data-model help articles). The builder proposes renaming it **Terms / Begriffe**, with its `model`
path segment, since the app already calls these "terms". With one navigation level the tab row goes
anyway; then the page itself is the Data model, its term kinds are the only row, and the remaining
texts say "terms".

**Decided (28 Oct).** Yes, "just like the old one": one navigation level, release numbers instead
of commit messages, a tree that fills the page with the details beside it. [His words](sources/johannes-intent-2026-10-27-frontend.md#f77-accepted-namespaces-the-m-points-his-orcid-f77-m-1-to-m-5-vr-8)
**His five screenshots to the orchestrator (00:14-00:16 UTC, DMW project, `localhost:5173/data-model`),
read by the companion:** the page header "Data model" with the five tabs; the version shown twice,
as the "Model version" select at the top right ("Seed library: retire the items it no longer ships
(Oct 27, 2026, 9:5…") and again as the line "Latest · Seed library: retire the items it no longer
ships · Oct 27, 2026, 9:51 PM" with a copy button; "Modules: This version has no ontology module.";
the second row Classes, Relations, Values, Annotations, Individuals in the model, Relation map, with
Structured / Turtle at the right; the tree card about 440 px high on a page that leaves the lower
half empty, showing only `owl:Thing` (Classes) or `owl:topDataProperty` (Values) and, for
individuals, a heading row "Individuals" indented inside the card; the details pane listing "No
labels. No definitions. No parents. No children." for those OWL roots.

**Passed on.** Yes, 28 Oct, with the vocabulary brief.

**Term-kind labels (28 Oct, design pass H-22, following his V23 rule).** OWL's own labels: "Data
properties", "Object properties", "Annotation properties", "Named individuals". The hints come from
the data model, on hover or focus, and behave the same throughout the app. "Relation map" is DMW's
own view, so it keeps a plain label.

## F78 · The Connectors page: text written for developers, test names, a PC list he doesn't need

**At stake (28 Oct, his screenshots).** Profile › Connectors as seen by Cora:
- Under **Set up my PC**: "This server offers no connector download yet … run npm ci, npm run build
  and npm link (Node.js 24 LTS)", then "Or, in a terminal on the PC, run this …
  `dmw-connector pair http://localhost:5173`". Developer instructions and a console, against F47
  ("no console").
- **Agents and API keys:** no API-key card shows. The card names mix a technical id ("claude-code",
  "opencode") with a product name ("Codex"). Each card repeats "Agent" and one line per PC
  ("Clickpath pc2: Not installed"). "Set up on this PC" while two PCs are listed, and "The PC's
  own page says how to install it." doesn't say which page (`connectors.json:127`).
- **Your PCs:** "Clickpath pc1" and "Clickpath pc2" are two demo connectors on this one PC, paired by
  the demo script with the label 'Clickpath ' + pc (`scripts/demo/pc.mjs:16`). "Clickpath" is the
  name of the internal click-through test harness. The row shows the system, the connector version
  and "Online now", not the computer's name.
**Companion's sketch, input for the orchestrator, who designs it:**
- A PC's name is the computer's own name by default; the user can rename it. The demo pairs no
  test-named connectors.
- With one PC, show one line, "This PC: <name>, connected", as F49 already asked. List PCs only when
  there are several. System, version and fingerprint go behind Details.
- Every text on the page tells a historian what to do next. No npm, no terminal, no unexplained
  "own page".
- Provider cards use product names (Claude Code, Codex, OpenCode).
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80)

**Accepted (28 Oct):** "F78 and F79 accepted".
**Added (28 Oct): the page's order.** On the intro sentence he said "But the placement like it
feels completely all over the palce...". Today the order is title, sentence, Set up my PC, a
developer paragraph, a terminal command, Enter a code, provider cards, Your PCs: setup steps,
status and details mixed. Companion's sketch, input for the orchestrator, who designs it:
- **Connected:** the title with the sentence as its subtitle; one status line, "This PC: <name>,
  connected", with Details; the provider cards with their action (Install, Sign in, Ready); then
  "Add an API key" and "Connect another PC" as small buttons at the end.
- **Not connected yet:** the status line "This PC is not connected", then three numbered steps:
  Download (F47 installer), Open it (it shows a code), Enter a code.
- Setup text appears only when it is needed. Knowing which paired PC is the one the browser runs
  on needs a local check through the connector; with one PC it is that PC.
**Corrected (28 Oct).** I wrote that F47 ruled out anything needing a console. Wrong: F47 says
historians must never have to open one, and the copied command stays as the backup. So the
not-connected state keeps a secondary "Or use a command" with the one pair command, under the three
steps. Only the npm build instructions go, since building from source is not that backup.

## F79 · The profile area: the menu and the page tabs disagree, and memories sit there unexplained

**At stake.** The avatar menu offers "Profile and account", "Personal preferences" and "Connectors".
The profile page's tabs are "Account", "Connectors" and "My memories" (`features/profile/ProfileLayout.tsx`).
Preferences has no tab, and My memories has no menu entry. "My memories" is there because of the
F23 answer (M-1, option A, PM-6): the memories agents keep about you across all projects, with
your policy for them, belong to you rather than to a project. ChatGPT and Claude also keep memory
under the user's settings. Nothing on the page says this.
**Companion's sketch, input for the orchestrator, who designs it:** one list of the person's own pages, with the same names in the
menu and the tabs. Memories stay with the person, under a heading that says what they are.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80)

**Accepted (28 Oct):** "F78 and F79 accepted".

**Corrected (28 Oct): memories.** I told him personal memories are notes agents keep about him
"across all your projects". Wrong: every memory belongs to one project, including personal ones
(`docs/components/memory.md`: "No cross-project scope"). Profile › My memories shows the personal
memories of the chosen project (`features/memories/MyMemoriesPage.tsx:8`). Only the agent memory
policy is kept with the account. Follow-up: F83.

## F80 · UI split brain: pages built one by one instead of from shared parts

**At stake.** Each page lays itself out on its own. There are twelve hand-written page titles
(`<h1>`), each with its own classes (`text-xl font-semibold` or `font-bold`; `mb-3`, `mb-4` or
none), and no shared page frame. Tab-like controls come in at least four kinds: `ui/navigation/PageNav`
(Profile, Administration, Data model), `ui/navigation/Tabs`, `ui/navigation/SegmentedControl` and
the `app-page-switcher` class (`ProcessView.tsx:84`, `AuthPageSwitcher`, `DensityControl`). The
split-brain audit of 27 Oct (SB-01 to SB-19) covered layout and flow duplication, not these visual
parts.
**His direction:** "we need to make sure we not have repeated all over the place components, that
is the split brain problem we REALLY need to work on also in the UI".
**Proposal:** an Opus audit of the live app and the source for every repeated or diverging UI
part (page frame, title, page tabs, cards, status badges, help texts, buttons), each with its one
owner in `frontend/src/ui/`. A consolidation package for the orchestrator follows.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-the-profile-area-and-ui-split-brain-f78-to-f80)

**Audit done (28 Oct).** `.local/ux-review/ui-consistency/report.md` has UI-01 to UI-19, each with
file:line, its one owner in `ui/` and a size.
- Shared parts work where a component and a lint check exist: dialogs, status badges, buttons and
  fields.
- The split brain is where none exists:
  - no page frame (25 pages each pick their width, padding and title; `h1` or `h2`);
  - `app-card` written by hand 97 times;
  - every list row built separately;
  - six "choose one of a few" controls;
  - 22 empty-state texts outside their check;
  - "no project chosen" built 9 times.
- Developer text and raw ids reach historians: "Server explanation", SHACL engine versions, "K-9",
  a local user folder path on Documents, and commit messages as data model version names.
- The composer still shows "Message to: People / Agent", which F70 removed.

Seven taste questions are for the orchestrator to bring to him with proposals in the F84 pass. The
report recommends building the page frame and title first. Forwarded on 28 Oct.

**Page width (28 Oct).** Shown the widths of today (about 670 to 1280 px, centred or left, Data
model full width) and the audit's options a to c, he said "ok we should have some unified way here".
That is his intent: one unified rule, built once in the page frame. He picked no option, so which
rule is the orchestrator's to propose (the audit recommends c).
[His words](sources/johannes-intent-2026-10-27-frontend.md#page-width-f80)
**The orchestrator's choice (28 Oct), following his "unified way": option c.** There is one rule, in
one page frame (`ui/layout/PageFrame`):
- Every page is centred, at one of two widths: reading (3xl) for forms and settings, wide (5xl) for
  lists. Graphs and the Data model use the full width.
- The frame owns padding and spacing, and a check flags any page that sets its own width.
- The header keeps its height when actions such as the version picker come and go.

It is built in the UI consistency package, page frame and title first, after the F84 design pass.
The six other taste questions come to him with that pass's findings.

**His addition (28 Oct): width follows the content.** Pages with more elements may take more width.
Threads, with their different views, need not be narrow. The widths must still be categorized and
organized, not chosen page by page. So the frame's categories come from what a page shows; for
example, a Thread with its views is a wide or full-width category. The orchestrator fits this into
option c.
On the two widths (reading about 770 px, wide about 1020 px) he said "Feels too narrow". So the
orchestrator's widths are to be widened, not only the categories.
**The orchestrator's revised proposal (28 Oct, for his review with the F84 pass).** Width follows
the content, in three categories chosen by what a page shows, never page by page:
- form (settings, profile, account): about 1150 px;
- list (the indexes of projects, sources, Workflows and Threads): about 1280 px;
- workspace (a Thread with its views, the Workflow graph, Documents with the split, the Data model):
  full width.

Running text keeps a comfortable line length inside the frame. It is still one frame and one
check. P-H is in the UI consistency package's scope.
**Accepted (28 Oct, night, to the orchestrator directly).** The width categories are accepted.
- A workspace may add side panels within its width. His example is the review page in the Thread
  view, with a left sidebar of queued items to decide.
- The width scales down as the window shrinks.

On the seven taste questions: the recommendations "sound a bit absolute … it depends". What matters
most to him is unified design elements and the overall aesthetic. For the questionable parts, only
the obvious changes, nothing big. He agrees with most recommendations in principle. So the UI
consistency package builds the shared parts first, and takes a recommendation as the default only
where it is obvious.
[His words](sources/johannes-intent-2026-10-26.md#page-widths-and-the-ui-taste-questions-28-oct-night)
[His words](sources/johannes-intent-2026-10-27-frontend.md#width-follows-the-content-ui-components-sorted-by-meaning-f80)

## F81 · Personal preferences as compact option cards, not radio lists with paragraphs

**At stake (28 Oct, his screenshot).** Only Language and Theme are compact cards. The other
settings are radio lists with one explanation line per option, and a storage note under each group
("Kept in this browser …", "Saved with your account …"). That covers sidebars in split view, tool
calls, how much each graph card shows, which way the graph runs, memories and help in a new tab,
and it takes a full screen of scrolling. F71 (passed on 28 Oct) already asked for "short, easy,
intuitive option cards, like language and theme"; this page doesn't follow it yet.
**His direction:** "design this in the industry standard way to have nice small elements for the
choices that are easy to grasp out of the gate and less sloppy"; information "given from hover over
or some intuitive way"; "some sorting and organizing in the code … organization goes a long way to
make sure we stay functional and modular".
**Companion's sketch, input for the orchestrator, who designs it:**
- Each setting is one small card like Language and Theme: an icon, a short name, and a dropdown or
  segmented control showing the current choice. On/off settings get a switch.
- What each choice means shows on hover and focus, and in the dropdown itself. Where the setting is
  kept (this browser or your account) is a small icon with a tooltip.
- The cards sit in a grid under a few headings.
- In code, each preference is declared once (key, choices, labels, where it is kept) in one list,
  and one option-card component renders them all.
[His words](sources/johannes-intent-2026-10-27-frontend.md#preferences-and-the-account-page-dead-displays-and-too-much-space-f81-f82)

## F82 · The Account page: actions instead of dead displays

**At stake.** Name and Email are plain text. The server has no route to change your name, your
email or your password; there is only the reset by email (`server/src/dmw/api/routes/accounts/`).
"Connections › GitHub: GitHub connection not configured." is a dead end: it means the installation
has no GitHub app set up, and nothing on the page leads anywhere. The page also opens with a
paragraph about connector permissions, which belongs to Connectors. Sign out sits both here and in
the avatar menu. "Email me when someone signs up" is a setting among displays.
**His direction:** "here i would expect actionable items not just dead displays"; "these things are
all on SO MUCH SPACE".
**Companion's sketch, input for the orchestrator, who designs it:**
- Name: edit in place. Email: Change, confirmed through a link to the new address. Password: Change
  password.
- Connections: "Connect GitHub" when the installation offers it; otherwise no row for a user, and for
  an administrator a link to set it up in Administration.
- The connector paragraph moves to Connectors. Sign out only in the avatar menu. The sign-up email
  becomes an option card (F81), for administrators only.
- A compact layout: the label on the left, the value and its action on the right, as in common
  settings pages.
[His words](sources/johannes-intent-2026-10-27-frontend.md#preferences-and-the-account-page-dead-displays-and-too-much-space-f81-f82)

## F83 · Memories as project data, beside skills and tools, and shareable (withdrawn, 28 Oct)

**At stake.** He asks: "we create them with our Threads no? With specific Workflows for them right?
I would have expected them as part of the data for the project i am working on even if they are
personal maybe they probably would live under skills and tools and so on and shoudl be shareable".
**How it is today.**
- Yes, they are made in Threads: "Keep as memory" opens a small Thread, and agents save them in a
  turn. The memory Workflows ship with DMW (F23; "Clean up memories",
  `server/seed/library/items/workflows/clean-up-memories.json`).
- They are project data: each belongs to one project, scope `project` (the project's readers) or
  `personal` (only its owner).
- They are not library items. They live in the Threads module (`dmw.threads.memories`), unversioned,
  and are not on the Workflows page with skills, tools and prompts. A personal memory can't be
  shared, and no memory moves to another project.
- V7 stays: a memory is its own type, not a skill.
**Companion's sketch, input for the orchestrator, who designs it:** memories become a kind in the project's library, beside skills,
tools and prompts:
- versioned and reviewed like them, with PROV linking each one back to its Thread entries;
- personal ones visible only to their owner;
- shared by proposing them to the project, through the usual review;
- reused in other projects through the library's normal pinning and inheritance.

Profile › My memories goes; the person's policy stays an option card (F81). This moves an owner
(module C to the content library), so `docs/components/memory.md` and the module boundary need an
amendment; ownership moves are ADR-level, so Johannes accepts that part.
[His words](sources/johannes-intent-2026-10-27-frontend.md#memories-as-project-data-beside-skills-and-tools-f83)

**Accepted (28 Oct, night, to the orchestrator directly): "Sounds good".** The orchestrator's
version:
- One memory kind in the library.
- Personal memories sit in the owner's private area: quick, private and deletable.
- "Share" proposes a memory to the project as a change set. From then on it is a versioned library
  item, retired, never deleted.

It is built after wave 2, with an ADR and the `memory.md` amendment.

**Withdrawn (28 Oct, night, to the orchestrator directly).** "Ifeel liek sharing memories is jsut
off the table now, just go back to the functionign existing design on them, its been too much,
memories are something for personal work only, i admit i needed to realize this first".
Memories keep their existing design (`docs/components/memory.md`, module C). There is no library
kind, no sharing and no reuse in other projects; nothing in F83 is built. V7 (a memory is its own
type) stays. The F79 note that memories stay with the person, under the profile, holds again.
**The orchestrator's provisional decision (28 Oct, night, reversible).** Project memories (visible to
a project's readers) stay as they exist today. She read "personal work only" as never shared beyond
their project, and no library. He can say in the morning whether project memories should go too.
[His words](sources/johannes-intent-2026-10-26.md#overnight-decisions-and-memories-back-to-their-existing-design-28-oct-night)
[His words](sources/johannes-intent-2026-10-26.md#data-model-page-term-names-r1-m6-4-f83-and-reasonable-28-oct-night)

**Answered (29 Oct, about 03:45, J-01 (a)):** memories are personal only. Project knowledge goes into reviewed
items, skills or artifacts, and existing project memories are offered to their authors. A person manages their own
memories completely, deleting included. "Clean up memories", for administrators, stays only for former members'
memories and bulk clean-up. His words: `sources/johannes-intent-2026-10-26.md:1420` ("5 (J-01, project-wide
memories): Yes a") and `:1437` ("clean up the failed memory implementation … memories are personal and we can ofc still
manage them there"). Recorded in the orchestrator's commits `190c0e37` and `d2cce55e`.

## F84 · Before the next demo: the orchestrator's end-to-end design pass

**His direction (28 Oct).** The F81-style details wait for the next demo. At that demo he wants to
review the Workflows working mode and use the tools himself. He wants to see:
- that annotations work and show in Documents (design pass K-11: annotations are built in Threads
  and not yet shown on Documents);
- that the regest viewer works in DMW's design;
- that competency questions are created along the Workflow;
- that the whole research workflow and data model flow work.

Before he sees it, the orchestrator makes one end-to-end pass over the next demo's design, "like a
mockup pass". The pass checks that everything connects, works and makes sense, and assesses the
design critically against the target workflow. The orchestrator brings the problems to him with
proposals, so they are fixed before his review.
[His words](sources/johannes-intent-2026-10-27-frontend.md#wait-for-the-next-demo-an-end-to-end-design-pass-first-f84)

**Passed on.** Yes, 28 Oct, with F78 to F83 and the principles P-A to P-G.

## F85 · "Set up on this PC" does nothing: a fundamental flaw in the connect design

**His finding (28 Oct).** Clicking **Set up on this PC** on the Claude Code card still doesn't work:
"there is some incomplete like fundamental flaw in the design we have for that".
[His words](sources/johannes-intent-2026-10-27-frontend.md#set-up-on-this-pc-does-nothing-f85)
**What the code does.**
- The button is a link to `dmw-connector://agents`
  (`frontend/src/features/connectors/providers/ProviderCards.tsx:86`,
  `connectorLinks.ts:8`).
- Only the DMW Connector tray app answers that link. It registers the scheme through Tauri's deep
  link (`connector/packaging/tray/src-tauri/tauri.conf.json:26`).
- The code says it plainly: "Without the app installed, the browser does nothing with them."
- The demo's connectors run from the command line, paired by `scripts/demo/pc.mjs`, so no tray app
  is installed and the link goes nowhere.
- The page can't tell whether the app exists. It shows no fallback and no message, and the server
  offers no installer to download ("This server offers no connector download yet").
**The principle it breaks:** P-B, an action that can't work must not look like one. A button must
lead somewhere, or say why it can't.
**Companion's observation, input for the orchestrator:**
- The server already has a live connection to each connector and knows which PCs are online.
- Common apps (Zoom, Slack, Teams) try the app link and, when nothing opens, offer the download
  or another way.
- How DMW should do it is the orchestrator's design.

**Passed on.** Yes, 28 Oct, as an addendum to the F78 to F84 batch.

**The orchestrator's fix, accepted (28 Oct, night).** The server's live connection to the connector
decides what "Set up on this PC" does; without one, the card offers "Get the connector". His
answer: "That is great!"
[His words](sources/johannes-intent-2026-10-26.md#page-widths-and-the-ui-taste-questions-28-oct-night)

## F86 · The new demo's Connectors page: two PCs he doesn't have, and "Ready" for an agent that isn't

**At stake (28 Oct, afternoon, batch 15 demo, his screenshot).** Profile › Connectors as Cora:
- **Your PCs** lists "Laptop" and "Desk PC", both "Windows, x64 · connector 0.1.0 · Online now". He asked
  what they are and why they are there.
- The **Claude Agent** card's badge says "Ready", while its lines say "Laptop: Ready" and "Desk PC:
  Sign-in needed". He read it as "Claude is connected".
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connectors-page-in-the-new-demo-claude-ready-laptop-and-desk-pc-f86)
**What the code and the demo do.**
- Both PCs are the demo's two command-line connectors, running on this one computer. `scripts/demo/pc.mjs:7`
  pairs `pc1` as "Desk PC" and `pc2` as "Laptop" (commit `2010af48`, "not Clickpath pc1/pc2", citing F78).
  Neither is his own PC: the 27 Oct rebuild removed every pairing, his included (`.local/demo/README.md`),
  so the page also offers **Set up my PC**.
- The card's badge is the best state over all PCs: `STATE_ORDER` puts "ready" first
  (`frontend/src/features/connectors/providers/providersOfConnectors.ts:14`). One ready PC makes the whole
  card "Ready".
- The demo README says "Claude Agent is not logged in on the demo PCs; Codex works", yet the Laptop reports
  Claude ready. Which is true was not checked.
- Apart from the names, the page is the one F78 described: the npm paragraph, the terminal command,
  "Claude Agent" rather than the product name, "Set up on this PC" and "The PC's own page" are still there.
**What it shows.**
- F78's fix was read as "rename the test labels". His accepted point was that he doesn't need a PC list:
  one line for this PC, a list only when there really are several. Fake computer names make the demo show
  two computers he doesn't own.
- A summary badge that hides a PC where the agent can't run is P-B again: the page claims more than is true.
- The F78, F79 and F85 fixes that were accepted are not in this build, or not visible here.
**His question, and the answer from the code and the spec (28 Oct, afternoon).** He asked why he has several
PCs at all, since he works at the PC the connector runs on, "Or is that like not the local setting and
instead some persistant account setting or sth? Then sure".
- It is an account setting: the server keeps every PC paired to the account, online or not.
- A Thread runs on a named PC ("Runs on: Desk PC"), and the server routes its "on PC" actions there
  (commit `e1b9a03b`). MVP 3 plans for one person with two PCs on one workspace (`docs/mvp3/scope.md:267`;
  `docs/mvp3/build-plan.md:132`: two connector folders stand for two PCs of the same user).
- The page doesn't know which paired PC the browser is on, so it can't say "This PC".
**What follows for the design (his "Then sure").** The list is legitimate as account data, but the page should
answer his real question first: is the PC I'm at connected, and can its agents run? The other PCs are
secondary, as F78 already asked.

## F87 · No way back from the profile pages

**His finding (28 Oct, afternoon).** "menunavigation feels a bit off": after setting up his PC on
Profile › Connectors he finds no way back to where he was. "a small heroicon with a chevronleft or
righticon or anything would suffice".
[His words](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89)
**What the code does.** `frontend/src/features/profile/` has no back link. The only one is on the
provider sign-in callback page (`profile/connections/ConnectionCallbackPage.tsx:44`), and it leads to the
profile, not back to the work.
**What it shows.** The profile area is a detour from work: one step in, one step back to the page he came
from. With F79 (the profile menu and the page tabs disagree) it is the second navigation finding in the
profile area.
**His intent (28 Oct, afternoon).** "Consistant navigation on that part goes a long way here", in "some
consistant space … on the top left of the page". He asked what leading apps do.
**What the code does.** The profile pages sit inside the app shell (`frontend/src/app/appRoutes.tsx:133-140`),
so the top bar stays. But its sections lead to a section's start, not back to the Thread or document he
left, and no section is marked while he is in the profile.
**Industry practice, as input for the orchestrator, who designs it:**
- **Settings as an ordinary page under the app's bar** (GitHub, GitLab, Vercel): no back control; the bar is
  the way out. That works when the bar takes you back to your place, which DMW's doesn't.
- **Settings as a detour with one fixed exit** (Linear's "Back to app" at the top left of its settings,
  Notion's and Figma's settings dialogs with a close button, Discord's close with Esc): the exit is always in
  the same place, Esc works too, and it returns to exactly where you were.
- **Platform conventions** (Apple's Human Interface Guidelines, Material Design): the back control sits at
  the leading edge, top left, of the page's header.
- **The companion's reading:** the profile area is a detour like Linear's settings. The common pattern is
  one back control at the top left of the page header, in the same place on every page reached as a detour
  (also the review, item and release pages), returning to the exact previous place, with Esc and browser
  back working too. Making it part of the shared page frame (F80) keeps it consistent by construction rather
  than per page.

## F88 · The regest list doesn't show which regests are already annotated or modelled

**His finding (28 Oct, afternoon).** "regestlist lacks information": starting in the drawer, he has "no
way of knowing how i navigate to already annoated / ontologized regests. v1 had this feature but now i
do not find it anymore".
[His words](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89)
**v1, as evidence.**
- The drawer's filter chose the regest type: raw, annotated or ontology, and sorted by id, creation date
  or version (`legacy/dmw/datamodel-workflow/frontend/src/components/Filter.tsx:55-76`).
- The list then showed each regest's annotation and ontology versions, expandable
  (`legacy/dmw/datamodel-workflow/frontend/src/components/drawer/RegestList.tsx:11-50`).
**v2 today.** The Documents sidebar list (`frontend/src/features/sources/sidebar/DocumentList.tsx`,
`SourcesSidebar.tsx`) has no filter, sort or per-document status. The design pass already found that
nothing shows a document's annotations (F84, "Annotations in Documents").
**What it shows.** The work done on a document is invisible from the list, so the list can't guide the
next step. Reuse v1 where it was better (the reuse-v1-frontend rule): the orchestrator decides how the
status is shown, given that in v2 annotations and statements are data with their own owners.
**His direction (28 Oct, afternoon), with F94.**
- **The minimum now:** the Documents page shows what exists on a document the way v1's annotation view
  did: the span view with label bars, edit, add and delete labels
  (`legacy/dmw/datamodel-workflow/frontend/src/components/ner/AnnotationTextEditor.tsx`).
- **Filter by what is attached:** "filtering for which data has which properties attached to it, so we
  can filter for only annotated regestas".
- **Simeon's search already does this** (`HisQu/MongoDBAPI` `feature/regest_search`, 14 to 20 Oct: annotation
  label search, ontology full-text search, "Allow Annotationlabel Search with A/T - Box Search"). Each hit
  shows its most developed form: ontology, else annotated, else raw (`docs/carry-over/v1-branches.md`
  row 4). ADR-0034 took the syntax and engine; the annotation-label filters were left as "consider later,
  once annotation sets exist (Q-43)". Annotation sets exist now.
- **Agnostic, through the DMW process ontology:** "it still needs to be agnostic but we can make that
  generalized agnostic to have that mapped with the DMW internal Ontology, that needs to be able to handle
  this, that is what it is for". The filters name kinds of attached data (annotations, statements,
  terms) as the process ontology defines them, not RG's segment types.
[His words](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i)

## F89 · "The server's answer could not be read" when opening a new or live Thread

**His finding (28 Oct, afternoon, screenshot).** In RG, Threads › Prepare › Start work shows "The
server's answer could not be read. The server answered (HTTP 200), but not in the form this app
expects. The app and the server may be out of step." It happens:
- after **Start a Thread with this document**, then **Open here** (**Open in split view** works);
- on **New Thread** in the Threads view;
- when opening a Thread that is already live.
[His words](sources/johannes-intent-2026-10-27-frontend.md#menu-navigation-the-regest-list-and-could-not-be-read-f87-to-f89)
**Companion's check (28 Oct, about 16:00 Berlin), headless as the fictional Cora, on the same demo**
(worktree `5ee96f25`, clean): all three paths worked. New Thread and Open here showed the Prepare page
with its Workflows. "Render the regests" opened with its entries, and every API call answered 200. Script:
`.local/ux-review/ui-consistency/scripts/why-unreadable.mjs`.
**Not reproduced, so the cause is open.** What differs in his session is unknown: the account, a
browser tab that loaded an older build of the app, or the state at the time (Threads running). The
message itself says app and server "may be out of step", which points to a stale tab.
**What it shows, either way.**
- One unreadable answer blanks the whole page, with no hint which call failed. A historian can't act
  on it, and a report can't name the call.
- The main working path, starting or opening a Thread, has to work in the demo.
**Cause found (28 Oct, afternoon).** A hard reload fixed it, as Cora: "Ctrl shift r worked and with
thecora account". His tab ran an older build of the app against the new server: the demo moved to
`5ee96f25` at 13:17 Berlin and the tab didn't reload.
**What it shows.** The app already suspects the cause ("The app and the server may be out of step"),
yet leaves the fix to the user, who has to know about a hard reload. Web apps commonly compare their
own build with the server's and offer "A new version is available, reload" instead of failing. How DMW
does it is the orchestrator's design. Anyone using DMW across an update meets this, not only the demo.

## F90 · Tabs and docking like VS Code, instead of two panes

**His question (28 Oct, afternoon).** How much work would it be to replace the split view with "a full tab
based internal design where you can jsut drag and drop tabs like in vs code and have multiple open of each
kind at the same time as you wish and combine them in split views of any sort", and is there a component
"easy to integrate and also jump off of again"?
[His words](sources/johannes-intent-2026-10-27-frontend.md#tabs-and-docking-like-vs-code-instead-of-the-split-view-f90)
**What exists (WA-10, accepted 27 Oct, F34).**
- One workspace owner, `frontend/src/shell/workspace/` (about 1,000 lines with tests), places every page.
  Features call only its public module: `open(route, { placement })`, `split.open/close/swap`,
  `usePaneQuery()` (`docs/components/web-app.md:353`).
- Two panes: the main pane is the address, the second is `?split=`, a same-origin frame. The frame exists
  for "one router per page, window-wide keys, overlays" (WA-2).
**The good news:** the seam is in place. A docking layout replaces the owner's inside and widens its API
(`placement: "new tab" | "to the side"`); the 64 routes stay as they are.
**Where the work is (counted at `5ee96f25`):**
- **One router per panel.** 58 files read the address through React Router. Many panels at once mean
  either a frame per panel (it works today, but each frame loads the whole app: memory per tab, against
  `native-low-memory`; not measured) or a router per panel in one page, where window-wide keys (5 files),
  dialogs and draft guards must be scoped to their panel.
- **The address.** A URL can't hold an arbitrary layout. Leading apps save the layout per user and keep
  links pointing to one thing, which opens as a tab.
- **Decisions that change:** WA-10's two panes, F22's L/R section marks, F42's "Open in split view?"
  question, narrow screens, and the top bar's sections becoming "open a tab of this kind".
**Components (from the companion's knowledge as of mid-2026; licences, maintenance and React 19 support to
be verified before choosing):**
- **dockview:** MIT, no dependencies, React bindings. VS Code-style tab groups, drag and drop, splits,
  floating and pop-out groups, and the layout saved and restored as JSON. The closest to his ask.
- **FlexLayout** (`flexlayout-react`): MIT, mature. Tab sets, drag and drop, splits, borders, pop-outs,
  a JSON model.
- **rc-dock** (Apache-2.0) and **Golden Layout 2** (MIT, slower upkeep): the same idea, less React-native.
- **allotment** (VS Code's split view) and **react-mosaic** (tiling) do splits without full tab docking.
**Easy to leave again.** Keep the library behind the workspace owner, as WA-10 already requires, and keep
DMW's own layout model (panels as app routes, in a tree), translated to the library's JSON in one private
adapter. Swapping libraries then means rewriting that adapter only. No feature imports the library.
**Status:** a question with evidence; how and whether to do it is the orchestrator's design, and replacing
WA-10's two panes needs Johannes's go.
**His ask (28 Oct, afternoon):** "the orchestrator should make a promising good design proposal for this".
So the orchestrator brings him a design proposal for tabs and docking; he decides on it.
[His words](sources/johannes-intent-2026-10-27-frontend.md#a-design-proposal-for-tabs-deployable-for-a-live-round-with-historians-f90-f93)

## F91 · The demo runs the light search; the search should carry the filters

**His finding (28 Oct, afternoon).** The Documents search says "Fuzzy words need the full search. This
installation runs the light search, so they don't work here." His words: "That is also bad i woudl expect
the demo to run the full version, and we need to maybe just have the search cover filtering options".
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-demo-runs-the-light-search-search-with-filters-f91)
**What the decisions and the demo say.**
- ADR-0034, accepted 27 Oct: Simeon's MongoDB Search is the default; the light search (SQLite FTS5)
  is only for an explicit `--light` start (D2), and lacks fuzzy words (D3).
- The demo has run the light search since batch 5 (27 Oct): its MongoDB is a standalone `mongod` without
  `mongot` (`.local/demo/ready/dmw.local.toml:23-25`). So the demo shows the reduced mode, against his
  default.
- The message is in `frontend/src/i18n/locales/en/search.json:20`; ADR-0034 D3 asked the UI to say so.
**What it shows.**
- The demo is meant to show DMW as decided. An installation choice made for convenience (no `mongot` in
  the demo stack) changed what he sees without him knowing; P-B again, and a demo that shows less than
  the product.
- "Light search" and "full search" are terms of the installation, not of a historian's work.
- **The search should carry the filters.** With F88 (no way to find annotated or modelled regests): the
  search is the one place to narrow the list, by status (raw, annotated, modelled), type and corpus, as
  v1's drawer filter did and as F38 asked for artifacts (search and filter by type). How is the
  orchestrator's design.

## F92 · The demo's RG holds 361 documents, not the corpus; its version is a raw ID

**His finding (28 Oct, afternoon).** Documents shows "Repertorium Germanicum / Latest version /
01a18288-4765-…@e38c8049… / 361 documents". "Ok only 361 documents?"
[His words](sources/johannes-intent-2026-10-27-frontend.md#only-361-documents-a-full-demo-on-the-server-tomorrow-f92-f93)
**Why.** Batch 15 seeded RG with `just seed-rg`, a sample per volume (`justfile:140-143`; "360 entries" in
`.local/demo/README.md`). The 27 Oct build used `just seed-rg-full`, all 72,070 entries (`justfile:146`).
Nothing on screen says it is a sample.
**What it shows.**
- The demo again shows less than the product without saying so (as F91's light search): P-B.
- "Latest version" followed by a UUID and a commit hash breaks F77 (a version by its release number, or
  its date before it has one, never a technical ID) and F78's "no system labels".

## F93 · A full demo on the server tomorrow: how to set it up

**His question (28 Oct, afternoon).** "if i want to have a full demo tmr that i can put on the server and
deploy how would i set that up?"
[His words](sources/johannes-intent-2026-10-27-frontend.md#only-361-documents-a-full-demo-on-the-server-tomorrow-f92-f93)
**What exists.**
- Q-125 (decided 21 Oct): MVP 3 runs on the hosted server; RG text may be there, with the DHI's permission.
- `docs/distribution.md`: `just package-platform` builds the source package; server and web Dockerfiles
  exist; seeds load separately (`seed-rg-full` for the whole corpus). "Production deployments also need
  authenticated MongoDB, HTTPS, secure cookies, an appropriate public origin and persistent storage"
  (`distribution.md:76`).
- The v1 server transition (datamodel.hisqu.de) runs under its own exception in `v2/AGENTS.md`; whether
  it is done was not checked.
**What is missing for "a full demo on the server" (from the docs; not tried):**
- No server runbook or deploy recipe: the demo scripts build a local stack only.
- The full search (ADR-0034) needs `mongod` as a replica set plus `mongot`, which the demo stack lacks
  (F91); plus ResearchSpace and QLever if releases are shown.
- Historians' PCs need the connector, but the server offers no download (D-03: the updater key, J-1), so a
  hosted demo's agents and tools only run on PCs paired by hand.
**Status:** an operations task for the orchestrator, with his go needed for anything on the server.
Time-critical: he wants it for 29 Oct.
**His direction (28 Oct, afternoon).**
- The orchestrator makes DMW **deployable** on the server; it does **not** deploy.
- People must be able to use that server deployment and **install their own connectors**: "i want to do a
  live round with some historians tmr so it needs to be working".
- He deploys it himself this evening or night to review the working state, then fixes what the real demo
  needs, before the live round at noon on 29 Oct (Berlin). "We can work through it!"
[His words](sources/johannes-intent-2026-10-27-frontend.md#a-design-proposal-for-tabs-deployable-for-a-live-round-with-historians-f90-f93)
**Passed on** with F86 to F92, 28 Oct, afternoon.

## F94 · The regest viewer on the document page: wired as agreed, but not the intended design

**His finding (28 Oct, afternoon, screenshot).** A document's "Added to this document" section shows
"Rendered … · Open its Thread · Render", then a framed page with Essentials / Details / Technical, a
title, "2 source texts · 0 statements", "Jump to: head, Regest 1" and one card per part with "No
statements.". "Is this the way we incorporated the regest viewer from Daniel … made it modular and more
integrated? Seems not really in the intended design?"
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-regest-viewer-on-the-document-page-f94)
**What it is.**
- The framed page is Daniel's viewer, pinned and not copied: RG's tool `render-regests.py` runs
  `HisQu/Ontology-Development` `src/viewer/regest_viewer.py` at `4afd98e0`, checked by SHA-256
  (`server/seed/rg/items/tools/render-regests.py:55-84`), through a DMW subclass for term links
  (`:330`).
- The **Render the regests** Workflow runs it on the person's connector for this document; the stored page
  is shown sandboxed in `PresentationFrame` with DMW's colours mapped in
  (`frontend/src/features/sources/document/presentation/PresentationFrame.tsx`). Documents owns the slot,
  RG owns the viewer (design pass K-07, D-07, H-11).
- The section around it, `AddedToDocumentSection.tsx`, is meant to show annotations first, then
  statements, then the project's page.
**So the wiring follows the agreed contract** (F64, F75, K-07: pinned, on Documents, term links beside).
**Where the result misses his intent:**
- **A page inside a page.** The viewer brings its own title, "Jump to" navigation, level switch and cards
  inside the document page. His words on F35: "The sidebar for navigation", the page "more focused on the
  actual regest" (`sources/johannes-intent-2026-10-27-frontend.md:381`).
- **Seeing needs a run.** A historian presses **Render**, a Thread starts on their PC, and the page shows
  "Rendered …" and "Open its Thread". The machinery is on screen; viewing a regest should just show it.
- **Empty structure.** "0 statements" and "No statements." under every part; F64 sharpened: show what was
  added "when there is something".
- **Two visual languages.** White cards, serif text and a pill switch from the viewer's own CSS, beside
  DMW's components (F80, split brain).
**Status:** for the orchestrator's design. The pin-not-copy integration stays; what the document page shows
and how needs a design that meets F64's "fully in the Documents page".
**Raw IDs at the "Technical" level (28 Oct, afternoon, second screenshot).** Beside the title
"urn:dmw:entry:01a18288-…@9f57cdd0…", beside each part "urn:dmw:segment:…#head". "we don't want all these
random ids and hashes all over the plaster no?" He asked what went wrong.
**What went wrong, from the record:**
1. **The mechanism was chosen without him.** The design pass proposed showing Daniel's own HTML page in a
   frame, with DMW's colours mapped in, and keeping its detail switch as "its one control" (H-11, K-07). It
   judged his words to settle this and withdrew the question (J-3). A foreign page in a frame can't use
   DMW's components, so it can only look like a foreign page in DMW's colours. The other way, DMW showing
   the regest with its own components and using Daniel's viewer for its form and logic, was never put to
   him as an option, though `reuse-components` asks for options before reusing or rebuilding.
2. **DMW itself made the IDs.** RG's tool names each entry and part `urn:dmw:entry:<id>@<commit>` and
   `urn:dmw:segment:…` for the viewer (`server/seed/rg/items/tools/render-regests.py:185`, `:194`),
   and Daniel's "Technical" level prints the names. Nobody checked what that level shows before keeping it.
3. **Every check asked "does it work", none "is it what he meant".** Built and reviewed in one morning
   (`ae053875` 10:36, `138d310d` 10:53, Sol round `dc40ddfb` 11:30): Sol reviews code. The demo build
   screenshot the page (`.local/demo/evidence/batch15/04a-render-on-document.png`, 13:58) and counted it as
   working. No step held the screen against his recorded rules (F77, F78: no technical IDs or system
   labels; every word on screen helps the user).
**Lesson (P-I, proposed): a screen is accepted against his intent, not only against its function.** The
mechanical form: a check in the app's end-to-end run that fails on raw IDs, hashes and URNs in visible
text, with a baseline for the few places that show one on purpose (the ratchet rule). Plus a look at each
new screen against the recorded intent before a demo, by the big-picture audit (Opus agents on the live
app).
**His answers (28 Oct, afternoon).**
- **Labels, not IDs:** "i would like semantic useful information isntead of those arbitrary IDs -> like
  labels etc." Even the detail level shows names a historian reads (labels, the segment's type and
  position), not URNs and commits.
- **The minimum on Documents now** is v1's annotation view (see F88).
- **Reviewers ask the right question:** "we need to up our game and actually let the reviewer ask the
  correct question and question the design as we already stated in the Lords Command Skill/Rule stack i
  would hope? and the skill for that critique". What the stack has: the `frontend-design` skill's "review
  against the brief, build, critique" with screenshots; the rule that every word on screen must help the
  user; the reviewer role's owner, level and duplication check; `doubt-review`. What it lacks: no role is
  required to hold a finished screen against the owner's recorded intent before acceptance. DMW's review
  round is the builder's Sol loop on code. Making that a rule or a reviewer's question is a Lords Command
  change for the orchestrator to propose.
[His words](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i)

## F95 · The modelling Workflow is hard to follow, and its answers aren't on screen

**His finding (28 Oct, afternoon, screenshot of "Modelling mode: annotate and model").** "a bit all over the
palce in my eyes"; he asked nine questions.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-modelling-workflow-step-by-step-f95)
**The Workflow as defined** (`server/seed/library/items/workflows/modelling-mode-annotate-and-model.json`;
step items in `server/seed/library/items/steps/`):
1. **Prepare the entry** (sub-workflow): expand abbreviations.
2. **Annotate the entry** (agent, starts by itself).
3. **Review the annotations** (person, starts by itself): correct, confirm, optional comment.
4. **Find term candidates** (tool).
5. **Match equivalent terms** (sub-workflow: embeddings, vector and lexical ranking, fused).
6. **Select similar examples** (sub-workflow).
7. **Select the ontology slice** (tool): the terms the entry needs, with parents and properties, each with why.
8. **Plan the model change** (agent, only on request: "Waits for Run").
9. **Propose the model change** (agent): a change set of ontology terms, competency questions and one few-shot
   example holding the entry's individuals (the regest's ABox, as Q-80 decided).
10. **Run the checks** (tool, `builtin:run_checks`): SHACL shapes, competency questions, consistency,
    unsatisfiable classes.
11. **Assess the result** (agent, on request).
12. **Talk to the process assistant** (agent, on request): may propose changes to the process.
Then, outside the Workflow: the change set goes to the curators' review, where it is merged.
**His questions, answered from the code and records:**
- **Where CQs are made:** not in this Workflow. It reads the project's CQs tagged model-gap as an input; another
  Workflow drafts them ("create CQs with another workflow", 21 Oct; FR-MODEL-9). Step 9 may add CQs. The design
  pass found no handoff between the two (D-05), no runnable CQ in RG (D-06), and that a CQ without an expected
  answer passes (H-01).
- **Where reasoner, SHACL and CQ checks run:** step 10, on the proposed change set; the agent in step 9 may also
  call `run_checks` itself. The reasoner is `reasonable` (OWL 2 RL).
- **Where the merge happens:** not in the Workflow. The change set waits in the review inbox, and a curator
  accepts and merges it there (ADR-0026; curators do the final inspection and merge, 21 Oct). The screen shows
  neither that end nor the way there.
- **Where people review:** only step 3 is a person's step. The curator's review of the change set is outside.
  Steps 8, 11 and 12 "Wait for Run": agent steps a person starts, which look like waiting on a person.
- **Pointing at something to change it:** step 3's corrections and comment, the chat with the agent (F70), the
  process assistant (step 12) and comments in the review. Nothing on this view lets him point at a step, an input
  or a result and say "change that". Daniel's mark-and-comment (C-B7 D6) is proposed, not built.
- **Telling person, agent and tool steps apart at a glance:** only a text prefix in the same style ("Human step
  definition", "Agent step definition", "Tool step definition"), with "definition" as jargon. No icon, colour or
  shape; F61 decided three step kinds as card kinds in the graph, but this list doesn't show them.
- **Viewing the ontology slice in the Data model:** not possible. The slice passes between steps as text, and no
  web-app code shows it (no match for the slice in `frontend/src`).
- **ABox review in Daniel's design before merging:** designed, not built. `docs/components/abox-view.md` (C-B7,
  proposed 20 Oct) takes Daniel's issue HisQu/datamodel-workflow#115: no Turtle by default, a structured viewer,
  explanations first, mark and comment passages. There is no `frontend/src/features/abox/`. The regest page shows
  only what was **accepted** (`render-regests.py:22`, `:217`), so after the merge, not before.
- **Where a regest is, and how many, on a collection:** "Run on many documents" starts a batch with one child
  Thread per document (`docs/components/workflows.md:554`), with a batch page. This view shows no position, count
  or progress. The batch page was not checked live.
**What it shows.** The Workflow is a pipeline of parts, but the screen lists them all as equals: inputs, sub-
workflows and steps, person and agent, automatic and on request, in one style. The things he asked about (where
people act, where checks run, where it ends in a merge, what the agent works on, how far it got) aren't visible
on it. Principle P-I applies again: the screen answers the user's questions without extra reading.
**His answers (28 Oct, afternoon).**
- **"So is this an optional step?"** Yes. `on_request` steps run only when someone starts them, and Propose
  doesn't need the plan. The spec says such a step has "a dotted card, a dotted edge into it and an
  'Optional, on request' chip, in both views" (`docs/components/workflows.md:873`); this list shows "Waits
  for Run" instead, which reads as blocking.
- **The way to the merge belongs in the Workflow:** "i would expect the workflow to have that still in
  there so i can understand where the output goes! Else the connection is kinda nil. Or even the review
  step being the last one". The curator's review and merge show as the Workflow's last step.
- **Step kinds at a glance: "Then fix that :) add that to the lsit".** Person, agent and tool steps differ
  visibly (F61's three kinds), without reading a prefix; "definition" goes.
- **The ontology slice, browsable in the Data model view:** "reusing the datamodel view but on the small
  data snippet". He wants to understand the snippet and "how it would look like if merged"; "reviewing
  exactly that is kidna the bottleneck and thats what the review view was for"; browse the snippet or the
  full ontology side by side "in the split / Tab view" (F90). And "the ability to view and edit the turtle
  is always there too". v1 had a merge review panel with prompts, explanation, TBox and ABox sections and
  TBox editing (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/OntologyReviewPanel.tsx`),
  and Patrick's `dev` put the ontology viewer next to the per-entity merge decisions (`v1-branches.md` row 1).
  v2 has a Turtle editor in the review (`frontend/src/features/reviews/focus/TurtleEditor.tsx`) and a
  module's Turtle on the Data model (`ontology/browse/ModuleTurtle.tsx`); not checked live.
- **CQs:** "ok" to the answer (a separate Workflow drafts them; D-05, D-06 and H-01 stand).
[His words](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i)

## F96 · Work directly on what the agents made: select it, ask about it, or edit it, then save or discard

**His intent (28 Oct, afternoon).** "the whole idea is, i can like do the edits like i was doing with the v1 on
annotations, and can also select a label, or any artifact produced really, and select that and ask about it,
kinda like i drag a mouse over text in t3 and it adds that context to the chat box to refer to, or i am able
to edit it out right, and those manual edit steps need a deidacted save in the end or discard … like how else do
i get the flexibility to actually work on my Ontology and design".
[His words](sources/johannes-intent-2026-10-27-frontend.md#his-answers-on-f94-and-f95-f88-f94-f95-f96-p-i)
**What he asks for:**
- **Select and ask:** select a label, a span, a term, a statement or any artifact a step produced, and it
  goes into the chat as a reference, as selecting text in T3 adds it to the message.
- **Edit in place:** change it directly, as v1's annotation editor did.
- **One explicit save or discard** for manual edits, so he knows what he keeps.
**What exists:** step 3's corrections and comment, the chat (F70), the review's comments, Daniel's
mark-and-comment designed in C-B7 (D6) but not built. No selection becomes a chat reference today.
**Why it matters:** it is how he works on his ontology and design; without it, every change goes through the
agent or a separate review.

## F97 to F105 · Starting and running the modelling Workflow in a Thread (28 Oct, afternoon)

All his words: [Starting and running the modelling Workflow in a Thread](sources/johannes-intent-2026-10-27-frontend.md#starting-and-running-the-modelling-workflow-in-a-thread-f97-to-f105).

### F97 · The Workflow list: grouped, with favourites, and clear about parts, basis and project

**His finding.** The list is long with generic names, maybe redundant; "there needs to be some better industry
standard way for ordering and organizing this page"; favourites; and clear marks for "workflows that are parts of
other workflows", "DMW base workflows" and those "specific to the Project".
**Evidence.** The DMW library ships 21 Workflows (`server/seed/library/items/workflows/`), RG 2 (`render-the-regests`,
`update-the-source` in `server/seed/rg/items/`). The chooser lists them flat, parts of others included: Prepare the
entry, Select similar examples and Match equivalent terms are steps of Modelling mode. Nothing marks basis or project.
F63 already decided project tooling lives in its project and the DMW basis is inherited.

### F98 · Choosing a Workflow closes the list and moves the focus to its inputs

**His finding.** The chosen Workflow stays highlighted in the open list. "a MUST": the list collapses, and "the focus
then needs to go to the inputs of their workflow".

### F99 · Inputs: not always documents, and asked where the step needs them

**His finding.** "Works on · Add documents" at the top suggests every Workflow works on documents: "thats wrong". The
inputs belong to the step that needs them, "with the input cards where we do the workflow itself".

### F100 · The steps: the current one open, the rest collapsed; run step by step like a notebook

**His finding.** Preparation lists every step with prompt, inputs and wiring, "all fully in your face". He expects:
- the current step, with the others collapsed under it;
- one step at a time, "like in a jupyter notebook";
- a button to run the whole Workflow, and "run the workflow to this step" once all inputs are set, defaults chosen
  and no person's step or input lies before it.
**Evidence.** The runner already has `automatic` and `on_request` starts (`docs/components/workflows.md:270`); "run to
here" would be a new control on that.

### F101 · "The step reads the Thread's subject, but the Thread binds none": Start without a required input

**His finding.** After **Start** the Thread shows "Problem · Not found · The step reads the Thread's subject, but the
Thread binds none." "I don'T udnerstand waht that means".
**What it means.** He started from New Thread with no document. Step 1 (Expand abbreviations) needs the entry it works
on, the Thread's "subject", and there was none. The page let him start anyway, and the message speaks the runner's
terms.
**What it shows.** P-B: Start must not look possible while a required input is missing, or it asks for it (F99). The
message names what to do: "Choose the entry to work on."

### F102 · The entry picker doesn't find what Documents shows: a second, separate search

**His finding.** In step 1, "Add documents" finds nothing, while the Threads list shows 10300058. "is this selection
field by chance not reusing the component … ownership seems to be messed up".
**Evidence.** The Thread's picker is its own field with its own search
(`frontend/src/features/threads/prepare/run/DocumentSetField.tsx`, `searchEntries.ts`: the corpus entry index by key
and title). Its comment says it stays "until the one search (P6, `features/search/`) is there; only `searchEntries`
changes then". The one search exists now (`features/search/corpus/CorpusSearch.tsx`) and Documents uses it with
`OpenDocumentForm`; the picker was never moved over. Three ways to find a document, with different results. His
exact query wasn't reproduced.
**His direction:** "please let the orchestrator know to search for more bad apples with sol subagents to bring to light
and correct t o unify in the code, it seems the software has deteriorated and thigns ahve been dublicated all ofver the
place". A Sol sweep for duplicated components and searches, then one owner each (F80).

### F103 · The Thread as a Workflow instance: which inputs it runs with, including the guideline

**His finding.** No view of "the workflow as a workflow instance that is being done with all the inputs"; he can't see
which annotation guideline was picked, and has no control for it.
**Evidence.** The annotate step takes the item with the role `annotation_guideline` from the project's bindings (its
`guideline` placeholder; RG's `server/seed/rg/items/artifacts/rg-bindings.json`). So the project decides it, not the
Thread, and the Thread never shows the choice. "Workflow: Modelling mode" in the header links to the definition, not
to this run.

### F104 · The same annotations twice; the guideline not visible; and nobody tried the runs

**His findings.**
- "Human step Review the annotations" in the log (#14) and the current step card below show the same annotation
  view: "a page dublication … why?"
- The annotation guideline the annotations follow can't be seen: link it "and reviewable in a splitview of some
  sort", "without fragmanting the Frontend more, and developing more robust UX UI Design patterns".
- "Nobody seems to actually have verified the runs, i asked for t erra to be used for computer use to do exactly those
  tasks, getting instrructions what to try in the app, being critical and find problems with the UI/UX".
**On Terra.** The Lords rule (26 Oct) has Terra only under evaluation, on video reviews compared with Sol; app audits go
to Opus agents. His 28 Oct question "Computer Use stuff with Terra right?" was not yet recorded as a decision. His
words now make it his direction: critical computer-use runs of the app, from instructions, finding UI and UX problems.
Putting Terra in that role is a Lords Command change for the orchestrator to propose. The batch 15 demo's own
click-through was scripted Playwright checking function (`.local/demo/evidence/batch15/s*.js`), not judgement.

### F105 · Rerun a step with feedback, keeping its context

**His question.** How to rerun the annotation step for better annotations, or give the model feedback on his
annotations "and keep the cached context for it". He asked for the companion's take.
**What exists.**
- **Change step › Run again from…** reruns from a chosen step (`frontend/src/i18n/locales/en/threads.json:71-72`).
- The annotate step runs `isolated`: each run starts fresh from the rendered prompt, which batch runs need
  (`docs/components/workflows.md:118`). So a rerun keeps no conversation, and a chat message reaches the Thread's
  agent, not the isolated step.
- The review's comment feeds Plan and Propose, not Annotate (the Workflow's bindings).
**The companion's take, as input for the orchestrator:** keep the annotate step isolated, since that makes it
reproducible and batchable, and give the rerun a note: "Run again with a note" adds his feedback (and his corrected
annotations as the starting point) to the step's input, recorded in the Thread. A rerun with the same prompt prefix
also reuses the provider's prompt cache. A conversational fix-up belongs to a Thread-session step that the Workflow
offers after the review.
**His decision (28 Oct, afternoon): "No".** The companion's take is withdrawn. He wants a general Workflow step,
"talk with agent":
- it attaches to a previous agent step and its review step;
- it feeds back the changes from the manual review and a prompt;
- to the same agent thread, which then produces a new output that updates the reviewed item;
- and it can follow **any** review step.
[His words](sources/johannes-intent-2026-10-27-frontend.md#talk-with-the-agent-after-any-review-step-f105)
**Open for the orchestrator's design:** today the annotate step runs `isolated`, without a session to continue. "The
same agent thread" means that step's agent session is kept, and resumed, for this follow-up. How that fits batch
runs, which rely on isolated steps, is part of the design.

### F106 · An agent step shows no model choice; the ontology-generated input cards don't carry it

**His finding ("very important").** An agent step has no model input. The agent needs a model "chosen from a
dropdown", and users can star models, "similar to" T3 Code. He suspects the cause is deeper: "the input fields cards
generated from the ontology udnerlying it is not working. So either the ontology vocabulary is insufficient, or the
design forthe generator is broken". The orchestrator discusses which, and proposes "a good overall design" for "a
state of the art app".
[His words](sources/johannes-intent-2026-10-27-frontend.md#no-model-input-on-agent-steps-the-ontology-generated-input-cards-f106)
**Evidence.**
- The model is chosen per Thread, not per step: the header's **Change** opens the hosting choice (PC, agent or API
  route, LLM, profile; `frontend/src/features/threads/hosting/HostingChoiceForm.tsx:107-160`). With an agent route
  the LLM defaults to "the agent's default LLM" (`threads.json:734`); his Thread showed "agent codex", no model.
- Steps declare requirements (text, reasoning, tools, at least 128,000 context tokens), not a model; DMW checks the
  Thread's LLM against them (the step items' `requirements`).
- No starring or favourites exist anywhere in the web app.
- V22 decided the process ontology grounds the Thread's input fields (`sh:in` choices, type alternatives, start
  controls). The model isn't among the fields generated for a step, which fits his suspicion: either the vocabulary
  has no term for "the LLM this step runs on", or the generator doesn't show it.
**Status:** for the orchestrator: diagnose vocabulary versus generator, then a design proposal for him.

## F107 to F111 · The deployed demo (29 Oct): the Threads page, New Thread and the Workflow lists

He reviewed datamodel.hisqu.de with the project "DMW" chosen. Collected first ("please collect notes for now, no need to propagate jsut yet"); **passed on 29 Oct, about 04:40
Berlin**, with F112 to F118.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-deployed-demo-29-oct-the-threads-page-new-thread-and-the-workflow-lists-f107-to-f111)
The evidence is from the code at `a27297c8`. The companion did not check which commit the server runs, or his account's
roles there (it never accesses the server).

### F107 · The New Thread button is gone

**His finding.** The New Thread button at the top left, "the main entry point", is missing.
**Evidence.**
- The button is still there (`frontend/src/features/threads/list/ThreadsSidebar.tsx:58-63`). It shows only when the
  chosen project grants `propose_change` (`:42`).
- His screenshot has the project **DMW** chosen. That is the installation's protected core (F62, ADR-0037). There,
  account administrators get only reading (`RELEASE_ONLY_ACTIONS`), and "other people may do nothing there"
  (`server/src/dmw/accounts/domain/permissions.py:214-216`, `:253`). So nobody can start a Thread in DMW, and the button
  disappears without a word.
- The empty state still says "Starten Sie einen aus einem Workflow oder einem Dokument", which isn't possible there.
  In a project where his role may propose changes, such as RG, the button would show. His roles on the server weren't checked.
**Open for him.**
- Should DMW-internal work, such as "Improve this process", run in the core at all? Or in a project that uses the
  DMW basis (F63)?
- Either way, a hidden button with no reason given breaks P-B. The page should say why it can't start a Thread here,
  and where it can.

### F108 · The Threads page is an inbox page beside the sidebar, not T3 Code's sidebar

**His finding.** He doesn't know what "Zuletzt übernommen" means. Why is there an overview page at all, when Thread
organisation and filtering belong in the sidebar? "We had a pretty strict rule to just do what t3 code does in the
absence of better direction for threads."
**Evidence: why it drifted.**
- ADR-0031 D4, accepted 27 Oct: "The Threads list is the inbox. Its 'Waiting for you' group holds the review and
  acceptance steps" (`docs/adr/0031-work-happens-in-threads.md:70`). That text means a group in the list.
- The build (`4f70ea78`, 27 Oct 10:53) did two things. It put that group in the sidebar (`SidebarWaitingForYou`). It
  also kept and grew the page body: CU-10's four review sections (Input, Sent back to me, My open proposals,
  Recently merged), the project's batches, and "What needs you" from 20 Oct (`09e4f945`). See
  `frontend/src/features/threads/list/ThreadsIndexPage.tsx:21-44` and `features/reviews/inbox/InboxView.tsx:15`.
- So "waiting for you" now shows twice, once in the sidebar and once on the page. "Recently merged" doesn't come
  from his intent; it comes from the curation spec's sections.
- His T3 references: "mirror the behaviour of the threads getting sorted and being pinnable in the sidebar like in
  t3 code on the left by category" (`sources/johannes-intent-2026-10-26.md:789`); "we already agreed we take T3 as the
  reference for the behavior" (`johannes-intent-2026-10-27-frontend.md:935`). F44 built the T3 sidebar, but nobody
  questioned the page body against them.
- "Zuletzt übernommen" lists the last ten merged change sets. In DMW those are the seed library loads ("Seed
  library: items", "ADR-0031: edit an item …"). Three of them say "Prüfungen schlagen fehl". Merged seed change sets
  whose checks fail is a defect of its own, for the orchestrator to diagnose.

### F109 · "Shared" is a filter; it could be a sidebar category, like Settled

**His finding.** "Just because a thread was shared to us does not mean we can't do that through showing it in a
category on the left. Just like settled is one."
**Evidence.** The sidebar sorts Threads into sections: pinned, active, working, snoozed and settled
(`threadSections.ts:16-31`). "Alle / Meine / Geteilte" is a separate segmented filter on top; Shared means "hosted
by someone else" (`ThreadsSidebar.tsx:232-241`).

### F110 · "Einen Workflow wählen" leaves the Thread view

**His finding.** The empty state's "Einen Workflow wählen" doesn't keep him in the Threads view to choose a Workflow
for a new Thread. "The main problem is, we are not in the tThreadview anymore."
**Evidence.**
- The button links to the Workflows section (`ThreadsIndexPage.tsx:94`, `appPaths.workflows()`), a link from 20 Oct.
- The sidebar's New Thread instead opens the Thread view in preparation, with the chooser
  (`preparation.prepare({ kind: "run", … })`, `ThreadsSidebar.tsx:59`).
- So the same intent has two entry points that lead to different places.

### F111 · The grouped Workflow list with favourites exists in one of two lists

**His finding.** He can't find the organised Workflow overview, sorted into DMW-supplied, DMW-internal and project
Workflows, with stars or favourites. He hoped it was recorded, and it was: F97. The Workflows sidebar should use the
same organisation, in one design.
**Evidence.**
- F97 was built on 28 Oct (`e5ff5144`, `091e09b8`, `8cc1dd17`), but only in the Thread view's chooser
  (`frontend/src/features/threads/prepare/run/WorkflowChoice.tsx:38-49`, `workflowGroups.ts`). It has favourites,
  project, DMW basis, kinds, and parts folded away.
- The Workflows section's sidebar is a second, flat list (`features/workflows/library/WorkflowsSidebar.tsx`,
  `WorkflowLibrary`). That is the list he reached through F110.
- In DMW he couldn't open the chooser anyway (F107). Whether the server runs a commit with F97 wasn't checked.
- This is P-K again: one component per job. Two Workflow lists, and F97 applied to only one of them.

**The drift, in one line.** Each piece was built against its own item, not against his whole intent:
- D4 "the list is the inbox" became an inbox page;
- F97 went into one of two lists;
- a 20 Oct link was never revisited;
- a permission hid the main entry silently.

No check compared the screens with "do what T3 Code does" (P-I).

## F112 and F113 · The Workflow graph: the legend and editing (29 Oct)

**Passed on 29 Oct, about 04:40 Berlin**, on his word "time to propagate the current findings to the orchetrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-workflow-graph-the-legend-and-editing-f112-f113-29-oct)

### F112 · The expandable legend is useless; the marks were never explained to him

**His finding.**
- "This legend is compeltely useless."
- The strip above it at least has "some icons and names"; the expandable part lacks them.
- The companion never explained the marks to him.

**Evidence.**
- One component draws both (`frontend/src/features/workflows/graph/GraphLegend.tsx:25-56`).
- The strip shows each mark, drawn by the canvas's own parts, with a short name. Its meaning appears only as a hover
  title.
- The expandable "Was jedes Zeichen bedeutet" repeats the names with sentences but without the marks (`:44-54`), so
  the sentences and the marks they describe never appear together.
- The legend leaves out the step-kind icons (person, agent, tool; `StepKindMark.tsx:8-12`), the marks a reader
  meets first.
- F60 asked for a shorter legend, "said once each".

**Companion lesson.** Reviewing the graph (F40, F60, F95), I discussed the legend's wording but never walked him
through the marks themselves. I explained it in the chat on 29 Oct.

### F113 · "Edit Workflow" should open a native graph editor with type-checked connections

**His intent.** Clicking Edit Workflow should let him edit the graph directly:
- add nodes, chosen from the steps;
- connect them with arrows where output and input types match;
- use the DMW vocabulary.

"This should be easily implemented already".

**Evidence.**
- Most of this exists, behind a detour.
  - The editor (authoring-ui.md AU-6, `features/workflows/edit/WorkflowEditor.tsx:59-63`) has a step picker grouped
    by origin, which searches by type and lets you drag steps onto the canvas (`StepPicker.tsx:24-31`).
  - Ports can be drawn into connections (`WorkflowCanvas.tsx:235`, `:270-274`).
  - It has an inspector, and the server checks the draft.
- **Edit Workflow doesn't open it** (`WorkflowActions.tsx:16-17`, `:26`). It opens the edit Thread, which offers the
  agent or the manual way, and the manual way embeds the editor (`EditStepView.tsx:96`). That follows F51 and F36.
- **Connections aren't checked by type while drawing.** The canvas has no connection check (no `isValidConnection`).
  `connect` binds any output to any input (`WorkflowCanvas.tsx:270-274`), and a mismatch shows only afterwards, as
  a problem from the server's check.
- What he saw after clicking wasn't checked: his screenshot shows only the legend, and the demo is offline.

**For the orchestrator, when passed on.**
- Reconcile F51 (Edit opens a Thread) with "native ability".
- Connections that only snap where the types fit, from the vocabulary (V22's grounding).

## F114 and F115 · The deployed server: the profile picture, and RG missing (29 Oct)

**Passed on 29 Oct, about 04:40 Berlin**, on his word "time to propagate the current findings to the orchetrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#administrator-the-profile-picture-and-the-missing-rg-project-f114-f115-29-oct)

### F114 · Setting a profile picture fails on the server, for any picture

**His finding.** Choosing a JPEG gives "Diese Datei ist kein Bild, das Ihr Browser öffnen kann."
**Evidence (the cause, from the code; not reproduced on the server).**
- The crop editor shows the picture through a `blob:` URL (`URL.createObjectURL`,
  `frontend/src/features/profile/avatar/AvatarCropEditor.tsx:129-139`). Any failure to decode shows that message
  (`:44-47`).
- The deployed web server's Content Security Policy allows images only from `'self'` and `data:`, not `blob:`
  (`frontend/nginx.conf:36`). So the browser refuses to load every chosen picture, not only his.
- The dev server (Vite) sends no such policy, which is why local demos worked. A deploy-only defect: the end-to-end
  checks ran against the dev server, not the nginx build.
- The fix belongs in one place: the policy, or the editor reading the file as a `data:` URL. That's the orchestrator's
  call.
- His file wasn't opened (it's personal).

### F115 · The server has only the DMW project; RG was never loaded

**His question.** "i thought i was administrator?" He expected RG to come with the deployment: "Deployed should be
the full version with just the RG project and the DMW project" (`sources/johannes-intent-2026-10-26.md:1406`).
**Evidence.**
- **He is an administrator.**
  - The core project DMW is shown only to administrators (F62).
  - Administrators see every project (`server/src/dmw/accounts/services/projects.py:151-155`).
  - So with only DMW listed, RG doesn't exist on the server.
  - Even administrators may only read the core (F107).
- **Loading a project is a separate step from deploying.** The runbook's D-7 runs `seed-rg-full` from a PC with the
  development checkout, against the server's API, signed in as the administrator (it asks for the password;
  `docs/deploy.md:167-186`). The provenance mapping is then copied to the server and the server restarted. Neither
  happened. The deploy reached D-6 and stopped, or D-7 was left to him without saying so.
- The seeding code hasn't changed since the deploy merge `ef8089f8` (`git diff --stat` over `server/seed`,
  `server/src/dmw/seeding`, `tools/rg`, `justfile`: empty). That assumes the server runs that merge, which the
  companion didn't check.
- **Gap in the deploy's acceptance:** nobody signed in as a user and looked at what the projects page holds (P-I, P-J).
- **His answer (29 Oct).** He had asked for the deployment to come with RG preinstalled. He'll try the connector
  first, then load RG.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct)

### F107 addendum · The DMW core: read-only for now, editable by administrators later

**His direction (29 Oct).** "the very reason we have the DMW editable in the DMW ist that admins can develop it
further along. But ok for now just read only that will shift in the future!"
- This answers F107's open question for now: the core stays read-only.
- Later, administrators develop DMW inside its own project. That shift changes ADR-0037 D5 ("the core is for
  administrators", read-only until releases) and V14, where he alone releases the process ontology.
- Until then, the empty state in the core should say why nothing can be started there (P-B).

## F116 · Edit a Workflow: two buttons, not a choice in a Thread view (29 Oct)

**Passed on 29 Oct, about 04:40 Berlin**, on his word "time to propagate the current findings to the orchetrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#edit-a-workflow-two-buttons-the-dmw-core-rg-preinstalled-f116-29-oct)
**His finding.** Edit on a Workflow opens a Thread tab, "Vorbereiten · An einem Element arbeiten". Its "Wie" offers
"Mit dem Agenten", "Von Hand" and then every Workflow in the library. "This is not a choice for a thread view."
**His design.** Two buttons.
1. **"Bearbeiten …"**
   - It turns the Workflow page itself into the editor.
   - Save sits in that same button's place and saves the Workflow.
   - Whatever represents the edit step is created in the background, for provenance.
2. **"Bearbeiten im Thread"**, or similar wording, consistent with the other buttons that open a Thread.
   - It opens a Thread with the Workflow preselected as the input item.
   - It offers only the steps that take that input, with the input already filled in.
   - The most specific step comes first.

**Evidence.**
- Edit opens the edit Thread (`frontend/src/features/workflows/page/WorkflowActions.tsx:16-17`, `:26`). That follows
  F51 and F36, and ADR-0031 D2: "Edit … opens a Thread of the library Workflow 'Edit an item'. Its first step is a
  person step, and today's form or editor is that step's view."
- **His correction (29 Oct): this doesn't contradict D2.** "its the edit page that basically runs in the thread but
  the thread view is just bascially occupied by that edit page".
  - "Bearbeiten …" still runs the edit step in a Thread, as D2 and F51 say.
  - The Thread view is filled by the edit page: the editor, with Save in the button's place.
  - There is no "Wie" choice first, and no list of Workflows.
  - What went wrong is the preparation form placed in front of it, not the D2 reading.
- **Width (29 Oct).** "thats why i wa against same size for all threads widths, the threads need to stretch widths
  based on elements that are occupying it." This is F80's accepted rule: width follows the content, and workspaces
  such as Threads take the full width. So a Thread filled by the Workflow editor gets the editor's width, not a
  form's.
- The list offers every library Workflow, including ones that take no Workflow as input (Prepare the entry, Draft
  shapes, Select similar examples).
  - ADR-0031 D3 meant "every Workflow whose output is that item kind … matched by ADR-0032's declared inputs and
    outputs".
  - His rule: offer the steps whose input fits the item, the most specific first. That fits ADR-0032 D7 ("one owner
    answers what fits") and ADR-0038's kinds.
- F113 (the native graph editor with type-checked connections) is what "Bearbeiten …" opens.
- **Seen by the companion, not raised by him:**
  - all three tabs in his screenshot are named "Threads";
  - the form has an eyebrow label, "VORBEREITEN", which the no-eyebrow-labels rule forbids.

## F117 · The connector offers to download Claude Code he already has (29 Oct)

**Passed on 29 Oct, about 04:40 Berlin**, on his word "time to propagate the current findings to the orchetrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-connector-offers-to-download-claude-code-he-already-has-f117-29-oct)
**His finding.** Connecting the PC asks "Download Claude Code with the connector?" although Claude Code is installed.
It should detect it and offer to connect with it, not offer a download. "Same for codex ofc".
**Evidence.**
- The design already says so: "Where the person's own install is found, the connector proposes theirs and nothing is
  asked" (`connector/packaging/tray/src-tauri/src/agent_offer.rs:1-5`; `connector/src/agentPrograms/programSetup.ts:64-76`).
  Detection is the cause.
- The connector looks for the command `claude` only on `PATH`, or in `CLAUDE_CODE_EXECUTABLE`
  (`connector/src/agentPrograms/agentPrograms.ts:120-123`; `connector/src/childProcess/commandResolution.ts:39-52`;
  `connector/src/config/agentCatalogue.ts:103-110`).
- On this PC, `claude.exe` sits at `%USERPROFILE%\.local\bin`, the native installer's place. That folder is in
  neither the user's nor the machine's saved `PATH`; only his shell sessions add it. The connector, started outside
  a shell, can't see it.
- Codex sits in `%APPDATA%\npm`, which is on both saved `PATH`s, so the same lookup should find it. If a Codex
  question showed as well, the cause is different and unknown. If he meant it as "the same should apply", Codex
  already behaves that way.
- The likely fix: detection also checks each agent's known install places (Claude Code's native
  `%USERPROFILE%\.local\bin`, npm's global folder, WinGet) and asks the agent for its version before proposing it.
  That's the orchestrator's call.

## F118 · After pairing, the connector doesn't start, and the console backup isn't found (29 Oct)

**Passed on 29 Oct, about 04:40 Berlin**, on his word "time to propagate the current findings to the orchetrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#after-pairing-starten-asks-for-a-console-command-that-isnt-found-f118-29-oct)
**His finding.**
- After "PC connected", the setup's "Starten" step waits for the connector and offers `dmw-connector run`.
- He expected the connector to be running and connected already, with no console.
- The console backup gives "command not found".
- "I wanted an easy time to click once and connect and all to be guided and autodetected with buttons for the
  historians with console etup being a backup. And both don'T seem to work?!"

**Evidence.** Verified on his PC, 29 Oct about 04:40 Berlin, read-only. Configuration values and secrets weren't read;
only the server origins were.
1. **The connector stops at once after pairing.**
   - The pairing finished at 04:30:58 (the log's last event is `paired`).
   - The tray (process since 04:28) then starts `dmw-connector run --tray` without `--server`
     (`connector/packaging/tray/src-tauri/src/connector.rs:99`, `:300-306`).
   - `connector.toml` now lists two servers. One is `http://localhost:5173`, his pairing from the local demo of
     27 Oct. The other is `https://datamodel.hisqu.de`.
   - With two servers, `run` refuses: "Several servers are configured: pass --server <url>."
     (`connector/src/cli/commandContext.ts:55-62`).
   - It fails before it logs, so the log ends at `paired`, and no `dmw-connector` process runs.
   - The tray reports "The connector's settings need a change" (`runCommand.ts:94-105`). The web page only waits.
   - Any historian who pairs a second installation, or keeps a test pairing, hits the same.
2. **The console backup can't work as shown.**
   - The installer puts `dmw-connector.exe` in `%LOCALAPPDATA%\DMW Connector\`, which isn't on `PATH`.
   - So `dmw-connector run` isn't found in any console.
   - Even found, it would stop on the same two-server refusal.
3. **The page shows a console command in the main path.** The installer path is meant to have no console, with the
   command only a backup (F47, P-F). And it doesn't say what went wrong.
4. **`forget` removes the key and the pairing record but not the `[[servers]]` entry**, so it can't clear the
   refusal either (`forgetCommand`).

**His direction (29 Oct): no workarounds.** He refused the companion's workaround for F117 (a PATH entry, or a second
download): "I refuse to do this i will jsut get the thign working so i can verify it, if i circumvent the actual setup
it won'T work for the historians either later because i will forget to check again".
[His words](sources/johannes-intent-2026-10-27-frontend.md#no-workarounds-the-real-setup-has-to-work-f117-f118-29-oct)
- F117 and F118 are fixed in the product: the installer, tray and connector, shipped as a connector release on the
  server.
- He then verifies them through the normal setup, as a historian would. Hand-edits of his `connector.toml` and PATH
  changes are off the table too.
- **Companion lesson.** I offered him workarounds that bypass the path he is testing. Don't: a workaround hides the
  defect from the one check that would find it. Fix the product, then he verifies through the real path.

**Likely owner.** The connector and tray:
- the tray runs the server it just paired, or the connector serves every paired server;
- the installer puts the command on `PATH`;
- the page shows the tray's reason.

The orchestrator decides.

**Updated (Johannes, 26 Nov 13:31; [his words](sources/johannes-intent-2026-10-27-frontend.md)).** Asked whether
rerunning one server's install command should make that server the active one, he answered: "ok we have one dmw
being paired with multiple connectors and one pc with multiple accounts, so yes make that the last one for the pc and
the dmw checking which PC to use prefer the active one that the person is sitting at is what i thought but be
selectable". So the PC's active server is the one it paired with last, or whose install command ran last: the
install script's `pair --if-not-paired` records it also when it keeps the pairing (#233).

## F119 · The Account page: preferences higher, connections condensed at the bottom (29 Oct)

**Passed on 29 Oct**, on his word "yes pass theremaining collections of feedback".
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-account-page-preferences-higher-connections-condensed-at-the-bottom-f119-29-oct)
**His direction.**
- The personal preferences move up, right under the account details.
- "Verbindungen" (connections), which "seems kinda useless", becomes condensed and moves to the bottom of the page.
**Evidence.**
- The page renders the account details, then `ExternalConnections`, then the preferences
  (`frontend/src/features/profile/ProfilePage.tsx:32-39`). So the order he wants is preferences before connections.
- The connections section has an explanation paragraph, a "Was bewirkt eine Verbindung?" link, and a GitHub line
  that only says "nicht eingerichtet" (not set up), with no action. That's against P-B (actions, not dead displays)
  and P-C (status first, explanations on demand); F82 already asked this of the Account page.
- A condensed form would be one line per service, with its status and its one action, such as "Verbinden". That's
  the orchestrator's design.

## F120 · "RG library" on the server: F63 built tonight, not yet deployed (29 Oct)

**Passed on 29 Oct**, with F119's "pass the remaining" and because the morning update reloads RG.
[His words](sources/johannes-intent-2026-10-27-frontend.md#rg-library-on-the-server-f63-isnt-built-f120-29-oct)
**His finding.** The project menu shows "RG library" beside RG and DMW: "obvously its not. there is the RG Library so
this is wrong".
**Evidence.**
- F63 was decided on 28 Oct and passed on the same day. RG's own items move into the RG project, and a library
  project exists only for items several projects share. ADR-0037 D4 was changed accordingly.
- The shared checkout, and with it the server, is still at the pushed `060bfd15`. There the RG seed creates the
  separate project (`server/seed/rg/seed.json:25`), and the load ran from it.
- **Correction (the orchestrator, 29 Oct).** I wrote "F63 isn't built" from that checkout. In fact F63 was built
  tonight: the builder's commit `e3c404cb` (03:14), merged into batch 17 as `5817eccc` (03:29). It is part of the
  06:00 build, whose final gate was running.
- **The gap was timing, not a missing build.** F63 was decided on 28 Oct and built on 29 Oct, after the deploy. The
  orchestrator told him at about 04:50 that the load creates "RG library" and that the morning update's fresh
  database removes it.
- **Status:** built (F63, `e3c404cb`). It goes live with the morning update's fresh RG load, which runs from the
  morning commit, so RG comes back without "RG library".
- **Companion lesson.** Before calling a passed-on decision "not built", check the integration branch, not only the
  shared checkout.

**His direction (29 Oct).** "ok let's wat for the orchestrator to do it right, just remove those two projects there RG
and RG library and i ll wait until the orchestrator has actually set it up properly".
- The companion stopped its RG load at about 04:55 Berlin, by PID, and deleted the one-use credential files.
- The server keeps a partial "RG" and an "RG library" until the orchestrator removes them. The API has no project
  delete route.
- The deploy then sets RG up properly, with F63 built first. Passed on.

**His answer on the fresh database (29 Oct).** "if database including the other projects is fine then we don'T need to
worry that we need to remove the projects. If the database is frsh includign the accoutns being there and the DMW and
RG project then it is fine".
- No separate removal is needed: the morning update's fresh database replaces both projects.
- **His acceptance of it:**
  - the accounts are kept (the ones migrated from v1 included);
  - DMW and a fully loaded RG are there;
  - there is no "RG library".
- Passed on.

**The orchestrator's plan (29 Oct).** At the 06:00 update, the server starts with a fresh database, from the re-gated
commit that carries F63. That removes the partial "RG" and "RG library" without anyone touching the database by hand.
- The deploy builder then sets up his administrator and loads RG itself. His credentials go only through T3's secret
  card.
- D-7 (the provenance mapping) and the accounts follow.
- He only fills in the secret card, at about 05:35.
- To check against his acceptance: the accounts migrated from v1 are back after the reload.

## F121 · Deleting a project: a danger zone for administrators (29 Oct)

**Passed on 29 Oct.**
[His words](sources/johannes-intent-2026-10-27-frontend.md#deleting-a-project-a-danger-zone-for-administrators-f121-29-oct)
**His decision.** Administrators can delete a project:
- the action sits in a danger zone of the project's settings;
- its button is red;
- before deleting, the administrator types the project's name once more.

This is GitHub's pattern for deleting a repository.
**Evidence.**
- There is no way to delete a project today. The project routes remove members and curator assignments only
  (`server/src/dmw/api/routes/accounts/projects.py`), so the partial RG and "RG library" on the server could only go
  through the database (F120).
- Deleting can't be undone, so the orchestrator decides what it removes and how it is recorded:
  - the project's repositories, knowledge data, Threads and memories;
  - whether an archive or backup comes first (F6's checkpoint download);
  - an audit record.

  Under `provisional-builds`, a default that decides who may do it is built provisionally. Here that is "account
  administrators", as he said.
- The DMW core can't be deleted (F62, ADR-0037).

## F122 · "Auf KHALEESI anmelden" opens the PC's own page first: why not sign in directly? (29 Oct)

**Passed on 29 Oct, 09:26 Berlin, as a priority**, on his word "make clear that this should be a priority for what
we need".
[His words](sources/johannes-intent-2026-10-27-frontend.md#pairing-on-khaleesi-with-011-and-the-extra-page-before-signing-in-f122-29-oct)
**His walk (khaleesi, connector 0.1.1).** It worked end to end, "Nice":
1. Install. "DMW Connector öffnen" opens the browser's "open the app?" prompt; allowing it opens the tray's
   "Connect this PC to https://datamodel.hisqu.de?".
2. "Connect" opens the code page with the code filled in; "Kopplung bestätigen" pairs the PC.
3. "Einrichtung fortsetzen" goes to the setup's agents step: Claude Agent and Codex "Anmeldung nötig", OpenCode
   "Nicht installiert".
4. **"Auf KHALEESI anmelden"** opens the connector's own page on the PC (`127.0.0.1`). Its **Anmelden** there opens
   Claude Code's sign-in link.

This also shows the F117 and F118 fixes working in 0.1.1: the connector ran and connected by itself after pairing,
and his own Claude Code and Codex installations are found and marked "in Gebrauch".

**His question.** Why the extra page, and not the sign-in directly?

**What the code does.**
- The button asks the server to have the connector open its own page at the agents section (F85's accepted fix):
  `ProviderCards.tsx:98-111`, `ConnectorHub.open_page` (`server/src/dmw/threads/connector_hub/hub.py:198`).
- The server can ask the connector for only one thing: open the page at a section. There is no command to start
  one agent's sign-in. The sign-in has to run on the PC, because the agent's own login opens there.
- The connector can already start the sign-in itself: the console backup is `agents login <agent>`
  (`ProviderCards.tsx:122`).

**Companion's observations on the PC page, input for the orchestrator:**
- Two lines are English on the German page: "The agent asks for a login." and "OpenCode is not installed on this
  PC. Install it from …".
- Each agent's version and installation path appear twice: in the left column, wrapped mid-path, and in the middle
  column.

Whether the button starts the sign-in directly is the orchestrator's design.

**His wider point.** "it just felt like there is way more clicks necessary than i would expectt for some parts".
From "DMW Connector öffnen" to Claude Code's own login, his walk took seven clicks across five surfaces. Codex then
needs its own two:

| Click | Surface | Why it is there, from the code |
|---|---|---|
| DMW Connector öffnen | web page | hands the server's address to the connector |
| Allow | browser prompt | the browser's own guard for app links |
| Connect | tray dialog | any web page can send the link, so the person confirms the server (`links.rs:2-4`) |
| Kopplung bestätigen | code page | the device-flow approval on the signed-in account; guards against a link someone else sent |
| Einrichtung fortsetzen | code page | leads back into the setup |
| Auf KHALEESI anmelden | setup page | asks the connector to open its page (F85) |
| Anmelden | PC page | starts the agent's sign-in |

Three clicks confirm the same pairing (browser, tray, code page). His reference stays Tailscale, "even simpler than
that" (F47). Which clicks can go is the orchestrator's design.

## F123 · The "Arbeit starten" chooser: decided on 27 and 28 Oct, still not met (29 Oct)

**Passed on 29 Oct, 09:26 Berlin, as a priority**, on his word "make clear that this should be a priority for what
we need".
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-arbeit-starten-chooser-no-real-grouping-inputs-unclear-no-filter-by-document-f123-29-oct)
**His finding.** In the Thread start there is "still no proper grouping and organization for workflows", it is
"unclear what inputs they take", and starting from a document should offer only "those workflows … that are consuming
a document as an input on their first step".

**All three are his earlier decisions, not new ones:**
- **F28 (27 Oct):** starting from a document offers only Workflows whose first step takes a document; a Workflow is
  viable only if its inputs fit the data types at hand; the start is initialised with its context.
- **F97 and F111 (28 and 29 Oct):** "some better industry standard way for ordering and organizing", with favourites
  and marks for parts, basis and project, the same in every Workflow list.
- **F28 again:** each step states its inputs and outputs, what is required and each output's type.

**What the code does** (HEAD `90216fc66`).
- The chooser narrows the list only by `purpose`: Workflows shipped for one job (editing, memories) are hidden;
  every other Workflow is listed whatever the context
  (`frontend/src/features/threads/prepare/run/RunPreparation.tsx:128`).
- Nothing compares a Workflow's first-step inputs with the document started from. A Workflow whose input doesn't
  fit is listed, and only after picking it does Start report the missing input (`startBlockers.ts:30`,
  `missing_context`).
- The list is `WorkflowGroupList` (`WorkflowChoice.tsx:12`): two groups, "Dieses Projekt" and "DMW-Basis", and a star
  on each card. The DMW basis is one long list, from modelling to ontology imports.
- A card shows its name, step count and description. It doesn't show what the Workflow takes.

**Companion's observation.** The Workflow names and descriptions are English on the German page.

**What it shows.** F111's "the built ones match his groups" was read as "two groups exist"; his "proper grouping and
organization" asks for more than that. How to group, and how a card shows its inputs, is the orchestrator's design.

## F124 · Adding a server key: "Routenname" refuses spaces without saying which format (29 Oct)

**Passed on 29 Oct, 09:54 Berlin**, with F125.
**What he hit.** Adding his first Anthropic server key, he typed a route name with spaces. The browser answered only
"Deine Eingabe muss mit dem geforderten Format übereinstimmen." (his screenshot, no words).
**What the code does.** The field is a technical ID labelled as a name: `pattern="[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}"`,
no spaces, with no hint, example or own message (`frontend/src/features/serverKeys/KeyForm.tsx:42-44`).
**The principle it breaks:** P-B, a field must say what it accepts before it refuses. Whether the person names the
route at all, or DMW derives the ID from a free name, is the orchestrator's design.

## F125 · Adding a server key fails: "The server's GTA could not be started." (29 Oct)

**Passed on 29 Oct, 09:54 Berlin, as a priority before the next update**, on his word.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-server-key-fails-gta-could-not-be-started-f124-f125-29-oct)
**What he hit.** On datamodel.hisqu.de, Administration › Serverschlüssel, route `Anthropic-Server`, provider Anthropic,
a key from his Console organization linked to his Max plan's API credits: "Ein Dienst, den DMW braucht, ist gerade
nicht verfügbar … The server's GTA could not be started." Reference `01a186dd-0b47-71f8-9cbe-8ff293b4aa6b`.
"Noch keine Schlüssel": the key was not stored.
**What the code does.**
- The server checks a key through its own GTA before storing it. Starting GTA failed, so it raises
  `dependency_unavailable` with the setting `threads.server_keys.gta_command`
  (`server/src/dmw/threads/server_keys/gta_client.py:229-238`).
- With `gta_command = []`, the server runs GTA through `uv tool run --from` the pinned requirement
  `gta[anthropic,kisski] @ git+ssh://git@github.com/HisQu/GTA.git@8844849e…`
  (`server/src/dmw/kernel/configuration_defaults.toml:500-504`).
- **Companion's hypothesis, not checked** (no access to the server or its logs): the deployed server has no GitHub SSH
  access to the private GTA repository, or no `uv`, so GTA can't be fetched. The deploy needs GTA installed or
  `gta_command` set.
**Also:** the page offered the form, so server keys are on (vault set), but the GTA they need wasn't proven at deploy.

## F126 · At any step of a Thread: switch to another Workflow, fed by the outputs so far (29 Oct)

**Passed on 29 Oct as a priority**, on his word "please make sure thats done send that off".
[His words](sources/johannes-intent-2026-10-27-frontend.md#switching-workflow-at-any-step-with-the-outputs-so-far-as-inputs-f126-29-oct)
**His decision.** "really important":
1. At any step, a person can deviate from the selected Workflow and choose a different one. The artefacts the
   previous steps produced become its inputs.
2. The Thread knows this context and shows it:
   - which Workflows are compatible;
   - which of their inputs are missing;
   - which outputs exist so far.
3. The presentation must be easy to understand and guide the user: "very important to get right".

**How it relates to what is decided and built.**
- F28 decided, for the start, that inputs decide which Workflows are offered. F126 extends that to every step:
  the compatible set is computed from the outputs produced so far, and F123's missing filter is the same gap.
- F99 and W-7 (B): inputs a later step needs are asked at that step. The "missing inputs" here are shown the same way.
- F105: the context goes "to the same agent thread". Switching Workflow keeps the Thread and its history.
- Built today: a fork with **another version of the same** Workflow continues at its first changed step
  (`threads.md` T-10; `server/src/dmw/threads/domain/fork_continuation.py`). Switching to a **different** Workflow,
  with the outputs so far bound to its inputs, isn't built or designed.
- ADR-0032 (typed inputs and outputs) gives the types to match outputs with inputs.

How the switch is recorded (same Thread, or a fork that names its origin) and how the view presents it is the
orchestrator's design, against this intent and P-A to P-K.

## F127 · The server's other accounts aren't members of RG (29 Oct)

**Passed on 29 Oct as a priority for the demo**, on his word "super imporetant for the demo to get right".
[His words](sources/johannes-intent-2026-10-27-frontend.md#other-users-arent-in-rg-add-them-or-a-screen-to-add-them-f127-29-oct)
**His request.** The other accounts on the server are not in the RG project. For now: add all the previous users to
RG, and/or give him the screen to add people to projects and give them permissions.
**What the code has** (HEAD; not checked on the deployed build, which the companion doesn't access).
- The screen exists since 27 Oct (`f74f9e060`): project menu › Einstellungen › "Personen hinzufügen". Type a name to
  find an account or an e-mail address to invite; "Rolle im Projekt"; "Zum Projekt hinzufügen". Roles can also go to
  groups, and curators are set per item kind (`frontend/src/projects/settings/members/`, `ProjectSettingsPage.tsx:49`).
- The routes are there: add a member, member suggestions, change role, remove (`server/src/dmw/api/routes/accounts/projects.py`).
- Whether he found it, or whether it works on the server, is not known: he asked for it as if it were missing.
**For the orchestrator.**
- Verify on the deployed build, as an administrator on RG, that the section shows and adding a member works.
- His "for now" asks to add the previous accounts to RG. The server database is permanent, so that goes through the
  normal path, and the role they get is the project's `newMemberRole` unless he says otherwise.
- If he couldn't find the screen, its place is a finding of its own (F1: settings reached from the project menu).

## F128 · The tabs become the top bar (30 Oct)

**Decided, passed to the orchestrator, 30 Oct.** Replaces F34/F65's centred section group.
**His request, 14:55.** The four categories become choices for opening a new tab, with a small “+” as in a browser;
the tab bar stands out and relates to what its tabs do.
[His words](sources/johannes-intent-2026-10-26.md#L1914-L1918)
**His go, 15:40.** “I take the recommendations on your questions here.”
[His words](sources/johannes-intent-2026-10-26.md#L1924-L1926)
**Accepted shape (SH-1).** A slim title/project row retains the pinned Threads inbox and its badges. Each docking
group has a prominent tab band: kind icons, page titles, and the active tab joined to its content. “+” opens the
new-tab page (New Thread and four section choices); “⌄” opens New Thread, Documents, Workflows, Data model, then
Recently closed. Both open in that group. The controller saves closed routes with the layout. VS Code docking,
per-tab history and the narrow tab switcher stay. Browser-reserved shortcuts are neither bound nor shown.
SH-1a carries this navigation; W-22's status projection supplies SH-1b's state marks and detailed hover cards later.

## F129 to F134 · Decisions of 30 Oct, relayed by the orchestrator

Recorded on the orchestrator's relay of 30 Oct. His words are in `sources/johannes-intent-2026-10-26.md`: the top bar at about 14:55 (`:1914`,
`5445664d5`), "I take the recommendations on your questions here" at about 15:40 (`:1924`, `18fbce800`), and his
item-by-item answers at about 20:20 (`:1932`, `27b6e4047`). Records from before 30 Oct keep "Thread", as ADR-0041
keeps historical records' words; the intent map uses the new names.

### F129 · Naming: a Workflow's run is a "Run", in German a "Durchlauf"

**His decision (30 Oct, 20:20, WD-6).** "Ok but are we sure that people understand a 'Lauf'? But yes let's do that i
believe its correct, i like Durchlauf in german more".
- "Workflow" names the template, in both languages.
- What was called a Thread is a **Run** in English and a **Durchlauf** in German; "New Thread" becomes "New run"
  ("Neuer Durchlauf").
- The code name `thread` stays: routes, types, stored data and IRIs.
- ADR-0041, accepted by him (`.local/product-lead/designs/ADR-0041-run-and-workflow-naming.md`).

### Note: the top bar is F128

**His request (30 Oct, 14:55).** The four categories become something "you can select from for opening a new 'tab'
(maybe with a small + on the bar like in browser)", and the tab bar "a bit more outstanding", related "to what the tab
s doing in its quick overview", industry standard. At 15:40 he took the orchestrator's recommendations (SH-1):
- the tab strip becomes the top bar; "+ ⌄" opens a tab of any kind, plain "+" opens the new-tab page, and the runs
  inbox is a pinned tab;
- each tab shows its kind, its state mark (running, waits for you, failed) and a hover card;
- with split docking groups: a slim row 1 (project menu, runs inbox, help, account), and each group's tab strip as the
  prominent row 2 with its own "+ ⌄".

Mockup `.local/product-lead/designs/SH-1-mockup-2026-10-30.html`. SH-1a is built.
This is the same decision as F128, "The tabs become the top bar", recorded with SH-1a (`4010b984b`); F128 holds it,
and this note only adds the orchestrator's 30 Oct summary of it.

### F130 · Parallel steps as sub-runs, as T3 Code shows subagents

**His decision (30 Oct, 20:20).** "yes ofc, we need to make sure unblocking is easy and the Threadview can represent
those as subthreads/subagents style like in t3 code with the small top path to the thread from project to threadname
to subthreads … check how t3 code does its subagents and we can make it the same way."
- Parallel automatic steps show as sub-runs in the run view, with a path at the top from project to run to sub-run.
- Unblocking is easy.

### F131 · The run graph and the Workflow graph are told apart

**His decision (30 Oct, 20:20, VA-04 and VA-06).** "the run graph and the workflow schema graph need to be distinct in
ways that makes it obvious in which you are". The run graph can show earlier runs (VA-06).

### F132 · Saving memories: one personal setting, and a switch for it

**His decision (30 Oct, 20:20, D-4).** Whether agents may save memories is one personal setting with three values:
"Yes but also a switch in the personal settings ;)".

### F133 · Say what is waiting; permissions that don't block; a better permissions page

**His decision (30 Oct, 20:20, W22-D2).** "We need to communicate clearly what things are waiting for and if project
settings can change the permissions to request in cases people feel blocked for no reason. Especially i would like to
just get people to be able to be curator and such things".
- What a run waits for is said clearly.
- Project permissions decide who may take over a waiting request, so nobody is blocked; becoming curator is easy.
- The permissions page is improved in a loop between an implementer and a Sol UI/UX critic with computer use in a
  sandbox, knowing the overall goal: industry standard, easy to focus and maintain, new users in a default group,
  invitations that carry a preset permission setup, so they "fall in their respective groups" without approval.
- Related: F127 (adding people to RG).
- Changed (1 Nov): permissions revision 3, accepted by Johannes, replaces the page: groups as ordered permission
  sets, invitations from a group with no approval ("so they won't need approval obviously, if they were invited"),
  and asking for access as one mechanism with one switch (accounts.md "Groups as permission sets", GS-7, GS-8).

### F134 · The regest page: reopened as a critique loop

**His decision (30 Oct, 20:20, O-1).** "Is this good? Like industry standard? Try to make it a loop with an actual
critiqical 'ui/UX criticque to get the best design for that page that makes information easy to digest, condense and
nonredundant … one that can be reused also in other areas of the app where similar fucntionalities are needed modular
and functional integrateable".
- O-1's "two blocks linked both ways" stays the starting proposal, not a decision.
- The result is a reusable component for similar views elsewhere.

## F135 to F138 · The Documents sidebar, on the deployed `eddfbcf34` (2 Nov)

**Passed on 2 Nov, about 10:25 Berlin**, on his sign-off "give this feedback to the DMW orchestrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#review-of-the-deployed-eddfbcf34-the-documents-sidebar-f135-to-f138-2-nov)
Code read at HEAD `e3483c899`; the screen is his screenshot of the deployed build.

### F135 · One smart search field instead of two

**His request.** "the two search fields should be one combined smart search field instead".
**What the code does.** The sidebar has two fields: "Dokumentschlüssel oder Verweis" (`OpenDocumentForm`, a key with
`@version` and `#segment`) and "Dokumente durchsuchen" (`CorpusSearch`), both in
`frontend/src/features/sources/sidebar/SourcesSidebar.tsx`. The search already finds a document first when the whole
query is its key, in full or short (`corpus_search.py`, `by_key`; CO-14). So one field can serve both; how it handles a
reference with `@version` or `#segment` is the orchestrator's design.
**Earlier intent.** "One search" (F31, ADR-0034).
**Built provisionally (2 Nov, the package lead's design, awaiting his look).** One field, as GitHub's "Search or
jump to…" and a browser's address bar do it: what names a document goes to it; anything else is searched as text.
- The field reads "Search text or key". A document's key, in full or short, finds that document first (`by_key`, as
  before), among the corpora shown and under the filter.
- Text with `@` or `#` may name an address. The field looks up, in order:
  - the whole text as a key, since a key may hold `#` or `@`;
  - the part before the first `@` or `#` as a key (`3 / 58 #head`);
  - the text as a reference (`ID@version`, `ID#segment`), once that document is read.
  What it finds is the one result, shown by the document's key and the segment it opens at, never by its ID (P-F).
  Text that names no document is searched as text: search syntax uses neither sign.
- Enter takes the first result, also when pressed before the search has answered. The help under the field ("How to
  search") gives both rules.
- `OpenDocumentForm` and its tests went; their cases are now `CorpusSearch`'s. `documentByKey.ts` folded into
  `features/search/corpus/documentAddress.ts`.
- Not taken: opening a bare document ID without `@` or `#`. Every reference the app copies carries its version.

### F136 · Show keys in a corpus's short or long form, with a toggle

**His request.** "the short form and long form toggle for viewing the numbers of any corpus by any different styles
that might be defined at import is missing, we need to retrospectively do that now". For RG, v1 showed "3/134" for
10300134.
**What exists.** Key forms are corpus data: `key_forms` in `dmw-segmentation/1`
(`server/src/dmw/content/domain/document_keys.py`); RG's seed declares `{volume}/{entry}` for `1{volume:2}{entry:5}`
(`server/seed/rg/corpus/segmentation.json`). The search accepts them. Showing them was explicitly not taken over: CO-14
lists "Not taken: showing the short form in place of the key (v1's `useShortRegestIds`)" (`docs/carry-over/carry-over-matrix.md:26`).
**What it asks.** A toggle that shows keys in any form the corpus declares, generic for every corpus (FR-CORPUS-1: no
RG code), and "retrospectively" for corpora already imported, RG included. Where the toggle lives (per view, or a
preference) is the orchestrator's design.
**Built provisionally (2 Nov, the package lead's design, awaiting his look).**
- **The choice.** "Kurzform" ("Short form") in a corpus card's details, under the arrow (F137), offered only by a
  corpus that declares a key form. It is one choice for every corpus, kept in this browser, with full keys at first,
  as v1's "Kurz-ID Format" was.
- **What it changes.** The sidebar's lists and the search's hits show the key in the corpus's first form that writes
  it; a key no form writes stays in full.
- **One owner.** The server writes the short form (`KeyForm.short_of`, `short_key` in `document_keys.py`) when it
  lists or searches, from the corpus version's `key_forms`. The web app never reads the templates. No stored data
  changes.
- **Corpora already imported.** Such a corpus shows the choice as soon as its latest version declares `key_forms`.
  One imported before it declared them gets them through the import's own way to change a segmentation: an import of
  no documents, with the segmentation and its key forms. That makes one new version and leaves the documents
  unchanged (tested). For the live RG: if its latest version lacks `key_forms` (prepared data gained them only at
  `5bb7172f9`, 29 Oct 23:48), that import with `server/seed/rg/corpus/segmentation.json` is the data step; no code
  or migration is needed.

### F137 · The corpus card is too big: metadata folded behind a small arrow

**His request.** The card "takes too much space"; what is irrelevant here goes "collapsed udner a small error [arrow]
right of the name of the corpus".
**What the screen shows.** The card holds the name, "Neueste Version 1.37.0" with a copy button, "72070 Dokumente" and
the order choice, whose label is cut off ("Wie importie…", `sources.json:197` "Wie importiert"). The list's keys and
status chips are also cut off ("101000…", "Annotation, vorgesc…").
**Built provisionally (2 Nov).** The card is the corpus's name and a small arrow right of it (a disclosure button,
folded at first). Behind it: the latest version with its copy button, the number of documents the list keeps, and the
lists' order, now labelled ("Reihenfolge: Wie importiert") on a line of its own. Keys and status chips in the list
are never cut off: a chip that doesn't fit beside its key goes beneath it. The list no longer shows a document's raw
ID on hover (P-F).

### F138 · A resizable sidebar

**His request.** "resize the sidebar horizontally to see more o the description".
**What the code does.** The Documents sidebar has a fixed width; no resize handle was found in the sidebar or the shared
layout parts. One resize mechanism for every sidebar fits P-A (one part per job); the docking layout (ADR-0039) already
resizes its groups.
**Built provisionally (2 Nov).** Every sidebar resizes by its right edge, as an editor's side bar does: drag it, or
focus it and use the arrow keys, Home and End. The edge is unseen until hovered or focused. The width runs from 200 to
640 px, at most half its pane; it starts at UX-3's 240 px and stays as the user left it, one width for every section.
There is one mechanism, `ui/layout/ResizeHandle.tsx` with `useStoredSize.ts`, and `ResizableSplitPane` now uses it too.
The docking layout keeps flexlayout's own splitter between groups.

## F139 to F141 · Search results, opening a hit, and the filter, on `eddfbcf34` (2 Nov)

**Passed on 2 Nov, about 10:25 Berlin**, on his sign-off "give this feedback to the DMW orchestrator".
[His words](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-search-results-opening-a-hit-the-filter-f139-to-f141-2-nov)
His overall verdict: "the search is not up to par with industry standards, and we can do better for user focus".

### F139 · A hit shows the document's full key

**His request.** "The full name of the docuemnt is important we can'T just hide it away." In his screenshot every hit
reads "1..".
**What the code does.** The key shares a row with the corpus name and is cut with `truncate`
(`frontend/src/features/search/corpus/CorpusSearch.tsx:122`). Also F138 (a resizable sidebar) and F136 (the short form).
**Built provisionally (2 Nov).** A hit's key stands whole on a line of its own, wrapping if it must; beneath it are the
document's most developed form, its corpus and the snippet.
**Built provisionally (2 Nov, from a Sol critique of the walk's shots, against his "user focus" and the less-is-more
rule).**
- While the field holds a query, the corpora's cards and lists step aside. Only the results are there to pick, and
  clearing the field brings the lists back as they were.
- A hit names its corpus only while several corpora are searched. Over RG alone, the name repeated on every hit.

### F140 · A hit opens the whole document, in a new tab

**Updated (Johannes, 5 Nov 17:51; [his choice](sources/johannes-intent-2026-10-27-frontend.md)).** Search hits and other content links follow the account's **Content opens: In a new tab / In place of the page** setting, beside Help opens in Personal preferences. Default: a new tab. Explicit Open beside stays beside. Existing accounts read the default without a migration. This supersedes the fixed beside placement described below.

**His request.** Clicking a result opens the whole document, "not … the head only", and "always open in new tab"; the
split icon's behaviour "should be the default".
**What the code does.** In the sidebar a hit links to the document at its best-matching segment:
`appPaths.sourceDocument(hit.document, hit.segmentPath)` (`frontend/src/features/sources/sidebar/SourcesSidebar.tsx:71`).
So document 10407905 opened as "Segment head", with "Ganzes Dokument" to get back.
**Open for the orchestrator's design:** whether the matched segment is still marked or scrolled to inside the whole
document; his words ask only that the whole document opens.
**Built provisionally (2 Nov; the reading confirmed by the orchestrator).** A plain click, and Enter in the field, open
the hit's whole document, at the version found, beside: a new tab in the neighbouring group, which is what the split
icon did. The results stay in view. "Open in new tab" stays beside each hit for a tab in the same group; the split
icon went, since it would repeat the click. Ctrl+click and a middle click still open a new tab (F90 Q2). The matched
segment is not marked inside the whole document: the document page has no address for "whole document at this
segment". Marking the matches in the opened document is noted for later, not built.

### F141 · The filter: as capable as Simeon's, a segment scope, and a label chooser that shows its options

**His request.**
- "the filter thign is pretty narrow"; "Compared to what simeon has in the branch we are far behind."
- An option to search only in a kind of segment, "so if we for example wnat to search in head".
- "why is there another searc bar, inside the filter, what does that mean": labels should be a combined search and
  dropdown that lists its options before anything is typed, so it's clear what it is for.

**What exists.**
- Simeon's branch (PR #177, `docs/carry-over/v1-branches.md:38`): a query syntax (phrases, `AND`/`OR`, fuzzy `~n`),
  paged full text, an expert search by annotation label, a TBox/ABox search, each hit's most developed form. CO-12 took
  the syntax, the attached-data and label filters and the most developed form; "Not taken: summed full-text and label
  scores …, the per-part label lists" (`docs/carry-over/carry-over-matrix.md:24`).
- A segment scope exists in the API but the UI never sets it: `segmentType: null`
  (`frontend/src/features/search/corpus/CorpusSearch.tsx:92`).
- The label field lists suggestions only once something is typed: nothing is shown while `text === ""`
  (`frontend/src/features/search/attached/AttachedFilterControls.tsx:151`).

**What it asks.** A filter at least as capable as Simeon's, with segment scope and a label chooser that shows its
options on focus. Comparing against Simeon's branch item by item is the orchestrator's first step.

**Built provisionally (2 Nov, the package lead's design, awaiting his look).** Item by item against Simeon's expert
search (`legacy/dmw/datamodel-workflow` at `7d072dff`: `frontend/src/components/drawer/ExpertSearch.tsx`,
`src/datamodel_workflow/routes/regests.py`):

| Simeon's branch | DMW v2 now |
|---|---|
| Words, `"phrase"`, `AND`/`OR`, `word~n` | The same (CO-12), explained under the field |
| One field: a regest ID, full or `3/57`, opens it; else full text | One field (F135): a key in full or short, also with `@version` or `#segment`; else text |
| Regest type: all, raw, annotated, ontology | "Data attached": any, nothing attached, or a DMW process ontology kind; and "accepted data only" |
| Header labels and subentry labels, two lists that open on click | "Search in": the whole document or any kind of segment the corpora declare. One chooser for labels and terms lists them on focus and narrows while typing. Within a kind of segment it offers the labels that lie there, with their count there. Every label chosen is required. |
| "Search T-/A-boxes": full text over a regest's ontology | "Search in: Attached statements": the words are matched in what the documents' statements say, offered where any say something. Also a filter by model term: the classes and properties its statements use, or the terms its labels stand for, chosen by name. |
| Sort by ID, creation, version | Order "as imported" or "by key". Versions belong to the corpus in v2, so there is no per-document version order. |
| Short-ID format | F136 |
| More hits by "Load more" | "Show more", 20 at a time |
| Each hit's most developed form | The same (F88) |
| Text and label scores summed | Not taken: filters narrow and the text ranks, as faceted search does (Elasticsearch's filter context, Algolia's facet filters) |

- **The scope** follows "where my words occur" in Google Scholar's advanced search and Zotero's search modes. A
  search limited to a kind of segment matches its words there, and its labels only where they lie: in that segment or
  inside it, read from each annotation's segment path. The sidebar's lists and Random follow the same scope.
  Kinds and terms still count over the whole document.
- **Attached statements** are one more choice of "Search in". The words are matched in the literal texts of the
  proposed and accepted statements whose evidence is on the document (module D gives them through its
  `RecordedResults` port). A phrase must lie in one statement; the words of a query may lie in different statements.
  Each hit shows the statement that matches best. The filters still apply, the labels counted over the whole document.
  Keys are the text search's. **Matched, not indexed:** a project's statements are few and are read with every search
  anyway, for the filters. An index in both engines would need refreshing whenever curators accept or reject a
  statement. Artifact search matches a model version's few items the same way. Built provisionally at the
  orchestrator's word of 2 Nov (option 2).
- **The chooser** follows the select-with-filter pattern (GitHub's label menu, WAI-ARIA's combobox with a list
  popup): a chevron marks it as a dropdown, and the list opens with the focus.
- **Segment types** show as the corpus names them (`head`, `subentry`); the document page already shows them so.
- **No stored data changes.** The places come from the annotations' segment paths when the filters are read.
- **A label's model terms** (D2, built provisionally on 2 Nov, awaiting his look). A label now stands for the terms
  its key stands for in the project's latest version of its label list. This is the version the chooser names terms
  by. Before, a label stood for the terms of the list version its annotation used. So RG's reviewed annotation sets,
  made before the ontology move, offered old-core IRIs the model no longer declares, named by their IRI ends
  ("ActorRole", "CurialUnitOfTransmission"). The move kept label keys "so the reviewed annotation sets stay valid"
  (P3-CS-2 and P3-CS-3, `docs/demo/rg/ontology-move-phase-3.md`).
  - Only the filter, the chooser and the hits' attached summary read the current meaning. An annotation set, a
    recorded result and every export still name the list version they used.
  - A list the project no longer holds keeps the terms of that version.
  - No stored data changes.

## F142 · Every DMW library release leaves another "Pin the DMW library" waiting (2 Nov)

**Passed on 2 Nov, about 10:45 Berlin**, on his word "get it doen".
[His words](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov)
**His finding.** "a lot of Durchläufe at the moment waiting ihre freigabe": his inbox's "Eingabe" group is a column of
"Pin the DMW library", from 11 hours to 3 days old.
**What the code does.** At every server start, a project that pins an older DMW library is offered the latest as a
change set for its curators, "once per version" (ADR-0037 D3; `server/src/dmw/api/dmw_library.py:338-400`, keyed by
the library's commit). Nothing withdraws the older offers, so each release that changed the library adds one more,
and they all wait on him. Only the newest can matter: merging it makes the others pointless.
**The intent it serves.** "nothing writes into a project's namespace without that project's review" (27 Oct, ADR-0037
D2/D3). What breaks is P-I: the inbox should lead the focus, not fill with offers that are already out of date.
**Superseded in part by his answer in F144:** library updates apply with the redeployment, so no offer waits at all.

## F143 · A review opens as a separate page, without its run or its reason (2 Nov)

**Passed on 2 Nov, about 10:45 Berlin**, on his word "get it doen".
[His words](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov)
**His finding.** Opening one: "i have no clue why its there not what went on, it seems like i have no actual thread
overview, what is the thing that we are suppossed to do here on this screen like my focus is scattered".
**What was decided.** ADR-0031 D4 (from his "Reviews sit in threads … I am not sure why they are a separate page"):
the Runs list is the inbox; the review detail renders in the Run's current-step area; "The Reviews page goes.
`/reviews/<change set>` redirects to the owning Thread and step."
**What the build does.** `/reviews/<change set>` still renders the standalone review page as a detour
(`frontend/src/app/appRoutes.tsx:160`, `ReviewPage`), in a "Prüfung" tab with "Zurück". Only the list route
`/reviews` redirects (`:159`). So he lands outside any Run, with no run history, and the page doesn't say:
- why it exists (a new DMW release offers RG its newer DMW basis);
- what changes, in readable terms (the outline says only "RG bindings geändert");
- what he is asked to decide, and what each of the five buttons (Nächste offene, Zurücksenden, Freigeben, Diese
  Version übernehmen, Verwerfen) does to it.

**His verdict (2 Nov, 10:44).** "this was very unclear here, and the page overkill for this step. Review usually needs a
good set up but here it hide the obvious". A review page fits the size of the change: a small change shows the obvious
first (what, why, the one decision), and the full review apparatus only where the change needs it.

**Companion's observations, against IM-RULES:** eyebrow labels ("GESPRÄCH" over "Gespräch"); explanatory sentences in
the checks ("Bestanden heißt nur, dass diese Regeln nichts gefunden haben."); English check results on the German page;
"Um Durchsicht gebeten" wrapping into a three-line label.

## F144 · Tests and checks never touch the production server: enforced (2 Nov)

**Passed on 2 Nov, about 10:45 Berlin**, on his word "get it doen".
[His words](sources/johannes-intent-2026-10-27-frontend.md#review-of-eddfbcf34-the-pin-the-dmw-library-runs-and-their-review-page-f142-f143-2-nov)
**His request.** "the autoamted sandbox tests need to make sure they don't actuallyconnect to the productio ndatabase or
clutter anything. i would like that neforced please". He also asks why he must approve these offers at all, having
started fresh from the RG seed.
**Who made the "Pin the DMW library" items.** The server itself, as the installation ("Vorgeschlagen von DMW"), at each
start after a deploy that changed the DMW library (`server/src/dmw/api/dmw_library.py:338-400`, `OFFER_TITLE` `:55`).
Not a test and not an agent. The fresh RG load of 29 Oct pinned the library of that day; every later release offers the
next. They reach his inbox because he can approve RG's change sets (ADR-0031 D4).
**What protects production today, from the code.**
- Server tests reach MongoDB only through `DMW_TEST_MONGO_URL` and lease their own databases
  (`server/tests/mongo_databases.py`); nothing in the repository addresses datamodel.hisqu.de.
- Nothing refuses a non-disposable target: the lease takes whatever URL it is given and deletes the documents of the
  databases it leases. That is a convention, not an enforcement.
- Deploy acceptance includes "a journey walk on the deployed build" with fictional accounts (IM-DEPLOY, F114), which
  writes to the production database by design.
- Not checked: whether anything else wrote to production. The companion has no access to the server database.
**What it asks.** A mechanical guard, at the strongest level available, that no test, check or agent run can write to
the production server or its database, and that acceptance walks leave no clutter there. How is the orchestrator's
design.
**His answer (2 Nov, about 10:43).** On why the offers wait for him: "OK tht should have been done with the
redeployment automatically". A newer DMW library pin that a deploy ships is applied with the redeployment, without an
approval waiting in anyone's inbox. His clarification (10:44): "updates stay review if the human did them in the app
man that should be obvious": a change a person makes in the app is still reviewed. Only deploy-shipped library updates
skip the review. This narrows ADR-0037 D3 ("Updates stay reviewed") to changes made in the app; the ADR amendment is
the orchestrator's to write and his to accept. Open for the orchestrator: what happens where a project has replaced a library item with its own, and how
the update stays recorded for provenance.

## F145 to F150 · The review page, the modelling Workflow, the run graph and the seed (2 Nov)

**Passed on 2 Nov, at 19:34 Berlin**, on his word "i trust you to deliver", together with the agreed Workflow
redesign. F146, F147, F148 and F150 are part of `docs/workflow-design-proposal.md` section 0 and are built there. F145
and F149 are views. [His words](sources/johannes-intent-2026-10-27-frontend.md), sections of 2 Nov from "an annotation change
set's review page" onward.

### F145 · The review page: content first, one meaning per word, nothing repeated, no empty boxes

**His questions (2 Nov, about 14:20):** "First explain to me how this screen works, where focus is, and how the
information presented helps me in actually doing my job … Where coudl reduce redundancies in the interfacing texts and
propositions".

**What the build does,** on an annotation change set at `/reviews/…`:
- It opens on the "Gespräch" overview (`ReviewWorkspace.tsx:132`), not on the content under review, while the green "Freigeben" invites approval.
- The same fact, that one item still needs his yes, is said six times: the bar's sentence, "1 offene Entscheidung", "1 Einheit als OK markieren", the unit's OK, "Wartet auf Prüfung", and "Noch hat niemand das markiert".
- Words carry several meanings:
  - "Prüfung" is both the review and the checks;
  - "Entscheidung" has three meanings;
  - "Element" and "Einheit" sit side by side;
  - "Gespräch" is no conversation;
  - "OK" and "Freigeben" both read as yes.
- Checks repeat. Konsistenz and Unerfüllbare Klassen appear twice. The rule IDs and the line "Bestanden heißt nur…" repeat on every line. Seven "Nicht geprüft" process questions have nothing to do with annotations.
- Boxes stay on screen when empty: Entscheidungen, Konflikte, Markierungen, Um Durchsicht gebeten.
- English check texts and the English title sit on a German page. Three tabs are all called "Prüfung".

**What it asks:**
- The review opens on what is reviewed.
- Each word has one meaning.
- Each fact is said once.
- Empty sections go.
- Only the checks that bear on the change are shown.

This adds to F143: the review sits in its Run, and its size fits the change. The design is the orchestrator's.

### F146 · Expanded abbreviations serve the embedding only

His words (2 Nov, 18:19): "in the v1 this was only done for the few shot example extraction, never for the actual
annotation". v1's code confirms it (`legacy/deps/Embedding/src/embedding/text_selection.py:10-11`;
`legacy/pipelines/NER/src/ner/scripts/prompt_creation.py:163`). It is built as WI-4.2 in the proposal, section 0.4.

### F147 · Annotation gets few-shot retrieval through the same example sub-Workflow as modelling

His words (2 Nov, 18:38): "The annotation step and the modellingstep were to be setup based on the same underlying
schema". Built as Select similar examples, with 5 annotation examples and 3 modelling examples (proposal 0.4).

### F148 · The filled prompt and its parts are visible and changeable before a step runs

His words (2 Nov, 18:19): "i would expect in the instatiatedgraph to be able to see what things were exactly filledi n
with inputs that i coudl expand, or in th thread view have those also listed and being reviewable. Same as reviwing them
beofre the step goes".
- **Today:** the template shows, with `{guideline}` and `{labels}` still unfilled (`StepRow.tsx:112-131`). The text as sent shows only after the turn (`TurnEntries.tsx:62-80`).
- **What it asks:** every part the prompt fills itself (corpus description, guideline, label list, entries, examples) shown as an expandable input before the step runs and in the run graph, and changeable for this Run.

### F149 · The run graph is found, and named as the Run's

His words (2 Nov, 18:19): "i would like to see the instantiated graph view, where do i find that? … I am not seeing
any button for that anywhere?". The button is a small "Graph" beside the Workflow's name (`WorkflowSteps.tsx:147-150`).
It needs to be findable, and its name needs to say it is this Run's graph, not the Workflow's (F131).

### F150 · The seed holds no old recorded runs

His words (2 Nov, 18:20): "the seed should not have failed old runs in it". He took decision 4A:
- the six recorded runs and the four annotation sets leave the seed;
- a migration removes them from the server, proven on a disposable copy.

Built as proposal section 0.5.

## F151 to F153 · Grilling round on the deploy candidate `4756b4920` (3 Nov)

### F151 · "Stop before agent steps": a Run setting, placed with the Run's settings; it holds for "Run to here"

His words (10:22): "Vor Agentenschritten anhalten, is a setting that i would expect global for the thread not for
individual steps? Maybe there is a valid reason for the toggle to be there though?"
- It is already the Run's setting (`threads/domain/settings.py:174`). It sits in the Workflow header beside "Workflow
  wechseln…" (`WorkflowSteps.tsx:165`), which reads as the Workflow's or a step's. *Proposed (A): move it beside the
  Run's other settings, "Läuft auf" and the LLM choice (`ChooseAgent.tsx`, `RunsWithCard.tsx`).* **Decided (10:58): "yes pass all those on to the orchestrator".**
- **Defect against his O4 answer:** `runner.py:250` skips the stop during "Run to here"
  (`stops = … and not run_to`). With pull execution every dependency runs through "Run to here", so the toggle would
  stop nothing. With it on, an agent dependency stops and shows its filled inputs and prompt; only the agent step he
  picked himself runs at once.

### F152 · The extraction Workflow with Opus 5.5 failed: investigate

His words (10:46): "i tried to run the extration wrofklow with opus 5.5 but got an error, please note that down for
investigation later". No error text was captured. Known at the time: his own connector was not running on
Kraris-GPTler (installed 0.1.2, last seen 2 Nov; only the loops' sandbox connectors ran); the live server is
`0be3ee070`, the library tools of the candidate need connector 0.1.6. The investigation reads the Run's own error
entry first.

### F153 · The Connectors page tells you to start the connector from a tray icon that isn't there

Seen 10:34 on "Diesen PC verbinden": "Starten Sie ihn über das Symbol des DMW Connectors in der Taskleiste" while the
connector is not running, so there is no icon. *Proposed: point to the Start menu entry, or offer the installer when
it isn't installed.* **Decided (10:58): "yes pass all those on to the orchestrator".**

### F154 · Reviewing extracted instance data shows the prompt's plain text, not a review view

His words (10:50): "I am not getting the review visualization of the Tbox and Abox extractionms from the extraction
wrokflow, what went wrong here, why i only get this raw ttl document?"
- The dialog shows the input as an agent reads it (`threads/preparation/rendering.py:260`, "Instance data about
  document … Statement 1 …"), not Turtle and not a review view. The review step confirms instance data "as they are"
  (`HumanStepEntries.tsx:171-172`); it has no view of its own.
- A readable view already exists and is unused here: `InstanceDataOutput.tsx` (readable triples, each quote linked to
  its passage).
- His intended review is not built: WI-9.5, a regest view on the documents page, annotations first, then the fully
  modelled regest, ontology links opening beside it; R13 (proposal 0.8, "after tonight"): raw passages, ABox
  assertions and anchors, the Turtle, ontology terms beside it.
- Extraction is ABox only by design (proposal section 6); the TBox is reviewed in Modelling mode's change review.
- *First proposal (10:50): the readable view now, R13's regest view next.* Superseded by his follow-up.
- **His follow-up (10:52):** "i expected the regest viewer we joinked from daniels core branch here, how is that
  incorporated?" It is incorporated, on the Documents page only: Daniel's layout carried into DMW's own components
  (`frontend/src/features/sources/document/regest/regestParts.ts`, "carried with his permission, RP-1";
  `TextWithStatements.tsx`, `PartStatements.tsx`; O-1, 31 Oct; live since `0be3ee070`). Each part of the text with
  its statements beside it; pointing at one highlights its words; terms open at their model version. It draws only
  **accepted** statements (`TextWithStatements.tsx:15`), so it appears after acceptance, never in the review.
- *Proposed: the instance-data review step shows the proposed statements in that same component (one view, before
  and after acceptance), with the Turtle one click away; no second viewer. That is R13's ABox part.*
- **Decided (10:54): "yes i agree now here".** The next frontend package.

### F155 · The result page: raw IDs under "Herkunft", and "von Sie"

Seen 10:54 on a result's page: "Herkunft" lists the Run entry (`01a1a0cb-…#70`), the step's key `review_extraction`,
the step version (`01a15e6f-…@ad4b1e6c…`) and the reviewed result (`…#66`) as raw IDs, against F77/F78 and F94's
"semantic useful information isntead of those arbitrary IDs". "Arbeitsstand von Sie" and "von Sie, vor 3 Min." are
wrong German ("von Ihnen", or the name). *Proposed: names and links in place of IDs (the Run's title and entry, the
step's name and version label, "Ihre Prüfung"), raw IDs under "Technische Details" only; fix the pronoun.* **Decided (10:58): "yes pass all those on to the orchestrator".**

### F156 · One overview of a project's accepted knowledge data

His question (10:58): "Yes sure, but how to 1. find them 2. know in which ontology module they get merged". Today
accepted data is found by regest (Documents), by term (Data model, `TermDataUses.tsx`) or in the release dialog; the
Instances list went (H-21) and nothing replaced it. Instance data never goes into an ontology module: each accepted
result is its own graph, written against an exact model version; a release bundles results into a dataset version.
*Proposed (A): one view of the project's knowledge data beside the releases, filterable by regest, term and release.*
**Withdrawn (11:17)** on his words "I am a bit concerned we are parallelly creating the same functionality multiple
times. We have the document viewer for the self-contained corpus extractions and i would expect each of those also to
be used for theAbox view already". No new view: the document viewer (Daniel's layout) is the ABox view, also in
reviews (F154); the Data model's "in the data" lens per term stays. His "bekannte individuum" in the Data model view is
"Benannte Individuen": the model's own fixed individuals, not extracted data.

### F157 · An accepted regest repeats its whole text under every structural part

His words (11:08): "seems liek the regest viewer isn'T used and the results are stupid, what happened here?"
(document 10301482 after accepting: "Kopf der Petentenvita", "Regest", "Regest", "Petentenvita · hat Regest", each
followed by the entry's whole text). The DMW regest view (Daniel's layout, O-1) is the one shown. Two causes:
- **The data:** the extraction wrote the entry's skeleton (vita, head, two regests, `hasVitaHead`, `hasRegesta`) as
  one statement whose evidence is the whole entry (head, subentry 1 and subentry 2), and gave the four individuals no
  label. That skeleton follows from the document's own segments; an LLM writing it adds nothing and anchors it badly.
- **The view:** an individual without a label is named by all evidence quotes of the first statement that types it,
  joined with " … " (`frontend/src/features/knowledgeData/abox/aboxViewModel.ts:69`). So each of the four shows the
  whole entry, and "hat Regest" lists it twice more.
- *Proposed: (1) the skeleton is written by a tool from the document's segments, each individual anchored to its own
  segment, before the agent extracts, which then only adds what the text states; (2) the view names an unlabelled
  individual by its own anchor ("Kopf", "Regest 1"), never by a whole statement's quotes. Open: his word.*

### F158 · Few-shot examples can't be added from a file

His words (11:10): "if i wanted to use few shot examples and have an extraction workflow that just does the ABox
extraction, how can i add the few shot exampels from my disk, on my PC?"
- A few-shot example is a project item, `dmw-few-shot-example/1`: the input text, the output Turtle, notes and tags
  (`server/src/dmw/content/project/few_shot_example_files.py`). Extraction (neu) ranks the accepted ones with an ABox
  (pool `abox`, `select-eligible-examples.mjs`).
- Today only Modelling mode's proposal and the seed make them; the web app has no form for one, and no Workflow
  imports them from a file.
- The pattern exists: "Update the corpus from document records" (choose a file in the connector's workspace, a tool
  reads it, a change set goes to review).
- *Proposed: a library Workflow "Import few-shot examples" on that pattern: choose a file in the connector's
  workspace → a tool reads it into `dmw-few-shot-example/1` items → checks (each output against the shapes) → review
  → merge; then they are eligible at once.*
- **His answer (11:17-11:18):** not an import Workflow now. For the workshop demo, the RG seed gains the four Turtle
  files of `HisQu/Ontology-Development` `src/ontology/mockup` (branch `core`) as few-shot examples: `rgi_RG_III_01482.ttl`,
  `rgi_RG_VI_02029.ttl`, `rgi_RG_IX_00185.ttl`, `rgi_instances.ttl`. The ABox-only extraction with few-shot examples
  replaces the current extraction Workflow. The failed extraction of RG 3/1482 is removed, the Run included. Handled
  by an Opus package the companion guides, landing through the orchestrator.
- **Repin decided (11:22):** "Ok then please makesure we udpate to the newest version as well!" RG's ontology moves
  from Daniel's commit of 14 Oct (`d084bad`, FCO 0.7.0, RGO 0.5.0) to the newest `core`, through the existing repin
  path ("Import pinned ontology modules"); this changes CO-7's pin, on his word.
  - *Corrected (11:23, the coder):* RG was already repinned to `core@946e76d4` on 27 Oct (`63467667f`); CO-7's text was
    stale. The remaining step to `c73ab706` changes definition texts only (175 terms before and after). Done in
    `28f03c3a4`; examples in `de341eb6e` (3/1482, 6/2029, IX 00109 and IV 06680 from `rgi_instances.ttl`).
    `rgi_RG_IX_00185.ttl` uses its own provisional `rgx:` vocabulary: left out (his answer 12:32, "whats the point", read as A).
- **Removal of 3/1482 decided (11:44, in the orchestrator's thread, `517bb92a5`):** "Yes go ahead on removing the
  3/1482 run". Removal, not withdrawal; it is new deletion code, proven on a disposable copy. The exact list goes to him
  once as a scope check before the live run; anything another Run or person built on is kept and named.

### F159 · The connector can't update itself: no release was ever signed with the updater key

His words (12:39): "ok how to udpate i checked for updates no can you do it once and make sure future connectors
actually have that feature". The tray said "This build has no update key, so it doesn't look for updates."
- The updater is built (`connector/packaging/tray/src-tauri/src/updates.rs`, since 27 Oct), but every release so far
  was built without HisQu's updater key (`docs/connector-release.md` RE-6, `build-unsigned-release.mjs`). Such a tray
  never checks, and the server has no `latest.json` to offer.
- The fix is RE-1, once: an updater key pair, the private key and its password as secrets of the GitHub environment
  `connector-release`, the public key as its variable, an offline backup. Key custody is his (credentials, an
  outward action). Then the next release goes through the signed `connector-release` job; each PC installs that one
  by hand once, and updates work from then on.
- Now: 0.1.6 is installed by hand from the server's download (unsigned, so Windows warns).
- *Proposed: he does RE-1 (about 10 minutes, steps in the doc); the orchestrator then makes the next connector release
  a signed one and checks a real tray updates from it.*
- **Decided (12:42):** "just make sure the update works seemless from within the app, thats the point i dont care if
  its signed". So:
  - The goal is a seamless update from within the app: the connector finds the server's newer release, and it
    installs with one action from the tray or from the web app's Connectors page, which today has no update control.
  - Windows code signing is not required (he accepts the warning).
  - The updater's own signature key is a technical need of the tray's updater, not his concern. The orchestrator sets
    it up itself under rule.credentials-never-in-logs: generated, stored as the GitHub environment's secrets, never
    printed, with a backup whose location it tells him.
  - Proven by a real tray going from one release to the next without a manual install, after one last manual install.
  - **Added (12:43):** "if a signing process is necessary make one up ourselves we certainly can do that for the
    proper way". The updater key is exactly that: DMW's own key pair, no outside authority. Windows code signing stays
    the university certificate before real users (memory `connector-code-signing`); a self-made code-signing
    certificate would only silence the warning on PCs that are told to trust it.

### F160 · Neither the tray nor the web app says which version runs

His words (12:48): "how to know which version is deployed/running?" (screenshot of the tray menu).
- The tray menu names no version of its own (`tray.rs` shows only agent versions and a "go back to version" offer).
  The connector's version is only on "Diesen PC verbinden" → Details → "Connector-Version"
  (`ConnectorDeviceDetails.tsx:36`).
- The web app shows no version of the deployed server anywhere.
- Checked at 12:48 on Kraris-GPTler: his tray runs 0.1.6 since 12:47.
- *Proposed: the tray's first menu line names its version ("DMW Connector 0.1.6 · Connected to …"); the web app shows
  the server's version and deploy date in one quiet place (the help or profile menu), and the Connectors page flags a
  connector older than the server offers, with the update action of F159.* **Decided (12:52): "yes".**

### F162 · "Run to here" on "Embed the corpus": "Der Server antwortet nicht", and nothing runs

His words (12:57): "Is it running?" (Run "Korpus einbetten", started 12:55 on Kraris-GPTler, connector 0.1.6
connected; "Läuft bis 3. Die Korpusvektoren veröffentlichen"; step 1 still offers "Ausführen"; notice "Der Server
antwortet nicht").
- Not running: his connector logged no tool request after 12:49 (`connector.jsonl`, event names only).
- The server answered in 0.1 s at 12:58, so the click's request timed out or hung on the server, while the Run already
  shows the run-to target. Live is `73c110e82`. A known thread-action hang (E2's deadlock fix) may be the cause.
- The step would fail next anyway: the embedding model download (11 GB) exceeds the connector's 8 GB cap until batch
  73's fetch fix (`b04019f2`).
- *For the orchestrator: find why the run-to request didn't answer and whether the Run is stuck; after batch 73 he
  reruns the embedding.*

### F161 · After an agent's sign-in, the Connectors page doesn't update

His words (12:49): "I did the claude connection and clicked through to authorize and it showed close page but my DMW
page didnt udpate after recieving the signal, can we fix that too?"
- The connector did its part: its log shows `agent_sign_in_started` 12:48:52 and `agent_sign_in_ended`, outcome
  `finished`, 12:49:10 (Berlin), after which it re-checks the agent and reports
  (`connector/src/runtime/runtimeAgentControl.ts:195-212`).
- The page never asks again: `ConnectorsPage.tsx:32` refreshes only while no PC has reported
  (`reportedPcsOf(...).length === 0`), and the sign-in button (`pcPage/OpenOnPc.tsx`) starts the sign-in and then
  shows its text without waiting for the result.
- **Decided (12:49): "can we fix that too?"** The page follows an open sign-in by itself and shows the agent's new
  state ("Bereit", or why not) as soon as the connector reports it, with no reload, through the existing refresh
  (the 3-second waiting poll while a sign-in is open) or a live push, whichever owner fits.

### F163 · Daniel's demo feedback on the full Run page (4 Nov)

Daniel Motz's notes, relayed by Johannes at 11:44 with "dANIELS FEEDBACK FOR THE FULL RUN PAGE THAT WE GET LOOKS WEIRD"
(verbatim in the sources file, "Daniel's feedback on the full Run page"). "Nur für Demo": for the workshop demo.
1. **"Review öffnen" out for now.** The link on a step's output that opens a change set's separate review page
   (`threads/entries/TurnEntries.tsx:201`, `ToolTurnEntries.tsx:294`, `HumanStepEntries.tsx:161`). The review is a
   step of its Run (ADR-0031 D4, F143), so the Run's own review step is the way in.
2. **Show the modelled triples.** The Run shows that a change set was proposed, not what it models. Show the proposed
   triples in the Run, readable (labels, not IRIs), the ABox in the regest view (F154) and the TBox as term cards.
3. **No IDs after "belegt in".** The term-alignment panel prints each trigger's attestations as raw segment addresses
   (`reviews/alignment/TermAlignmentsPanel.tsx:79`, `reviews.attestedIn`): "bac. in decr.@la belegt in
   01a18638-…@0de5a51a…#head, …". Show the document's name and the part ("RG 3/1482, Kopf"), linked; the address only
   in technical details (F77, F78, F94).
*Decided by Johannes's relay; passed on 4 Nov for the demo.*

### F164 · Links in the Run log move the reader without saying where; focus and movement were never tested

His words (13:02): "when i click im aktuellen Shritt anzeigen or Review öffnen, where do these links lead because
sometimes i jst gebt back to the same page, and its confusing, how was the Users focus and movement through the page
tested".
- "Im aktuellen Schritt gezeigt" (`threads/entries/TurnEntries.tsx:183`) scrolls the same page to the current step
  (`currentStepElement.ts`, smooth scroll), without moving focus or marking the target. When the current step is
  already near, nothing visibly happens.
- "Review öffnen" opened the change set's separate review page; F163 removed it in `1eb6bc023` (12:35). His screenshot
  still shows it: his tab ran the app from before the deploy.
- **Not tested:** no check walks a person's path through the Run page (where focus lands, where a link leads, how to
  get back). The reviews were code reviews and quick computer-use runs (P-I, F94's lesson).
- *Proposed:* a link says where it leads ("Zum aktuellen Schritt ↓"); jumping moves keyboard focus to the target and
  marks it briefly; links to another page say so; the Run page tells an open tab that a newer version is deployed
  and offers to reload; and a journey check (Terra, a fictional account) walks the demo Run from start to merge and
  reports where the reader lost their place.* **Decided (14:30): "Pass on for the 21:00".**

### F165 · A register form that matches a taxonomy concept means reuse, in the new structure

His words (15:54): "I would have expected that grabt but the modelling to be reflective of the new structure so the
term stays as expected but the modelling is updated compared to the reference". **Decided (15:57):** "Yes i take that
recommendation and get it in the 21:00 version".
- **The case:** in the RG III 57 Run, the modelling agent proposed `rgx:PlenaryRemissionMatterEvent` with
  `skos:relatedMatch` to the taxonomy's "Plenarablass". AL-3 (`library/items/shapes/dmw-term-alignment-shapes.ttl`)
  refused it: a new term whose register form equals a reference concept's needs `exactMatch`, `closeMatch`,
  `broadMatch` or `narrowMatch`. `rgo:IndulgenceEvent` ("Ablassgewährung") already covers plenary indulgences; its own
  usage example is a Plenarablass.
- **For future Runs:** RG's modelling conventions (`seed/rg/items/artifacts/modelling-conventions.md`, "New terms")
  gain one rule, through review by RG's curators: a register form that matches a taxonomy concept means reuse. Find
  the RGO term whose definition covers it and model the concept in FCO/RGO's structure; map with exact, close, broad
  or narrow match (never `relatedMatch`); state `dmwt:parentDifference` where the parents differ; no extra classes to
  express doubt (the factoid's candidate status carries it). This also closes the gap between the conventions'
  "a SKOS mapping … or noReferenceMatch" and AL-3.
- **The current Run:** he tells the agent at the review (Talk or chat): drop the new class; model "rem. plen." as a
  factoid asserting `rgo:IndulgenceEvent` with participations; if annotators need the form, one
  `rgx:PlenaryIndulgenceEvent ⊑ rgo:IndulgenceEvent` with `skos:altLabel "rem. plen."` (attested), `skos:exactMatch`
  Plenarablass and `dmwt:parentDifference`; check again.
- **Examples:** Daniel's RG IX 00109 example models a Plenarablass as `rgo:IndulgenceEvent`; modelling Runs see it
  once "Korpus einbetten" has run.
- **Also:** `rgx:`'s namespace `https://w3id.org/hisqu/rg-extension#` has no registered w3id redirect, so agents' answers
  show it as a dead link. Either register the redirect (an outward action, his) or don't render non-resolving IRIs as
  links. **Decided (15:59 and 16:00, in the orchestrator's thread, `52bd0e292`, `57cf58372`):** "Stop showing we can
  register later, we should not assume things that aren't there yet"; "So just the recommendation that grilling gave
  me". A term IRI links to DMW's own term card when DMW knows the term and is plain text otherwise; the w3id redirect
  is registered later, once the namespace is settled. Built for the 21:00 batch by the F163 coder.

### F166 · Tool time limits stop silent tools, not slow ones

His words (15:55): "What is  the 30s zeitlimit, is it enforced … i would expect no such enforced limit … i would have
thought its implemented as in t3 code or other mcp implementations that are flexible and waiting for longer tools".
**Decided (15:57): "And yes on the tool recommendation"** (A).
- Today each library tool declares `timeout_seconds` in its header (60 s to 4 h); without one, the server default is
  300 s for tools (`kernel/configuration_defaults.toml:451`) and 1800 s for agent turns. The connector stops the
  process at the limit (`connector/src/tools/toolRunner.ts:136`), and the step ends "timed out".
- **Wanted:** keep a limit as a guard against hung processes, but stop a tool only when it has been silent (no
  progress) for a while, as CI's "no output timeout" does; a tool that reports progress runs on; a person can extend
  the limit from the step. The detail view keeps "Zeitlimit …".

## Process feedback: building against the whole intent, not the ticket (29 Oct)

**His request.** "a big yikes then the orchestrator is not doing a good job". Give it feedback so this doesn't happen,
and "the subagetns all have the ability to check against the overall intent and make good decisions on their own to
the entirety of the plattform".
[His words](sources/johannes-intent-2026-10-27-frontend.md#feedback-to-the-orchestrator-on-the-drift-29-oct)

**The cause.**
- `template.dmw-brief` (Lords) gives a brief one Contract: a single accepted decision. Builders and Sol reviewers
  check the diff against it.
- No brief or review names the screen's whole intent: the standing references (T3 Code for Threads), the F-items that
  govern the screen, and P-A to P-K.
- The intent is hard to find. The source files run past 1,500 lines and this file past 3,000. There is no index by
  screen, so a helper building ADR-0031 D4 had no short place to find "Threads behave as in T3 Code".
- **The cases (F107 to F115):**
  - D4 became an inbox page;
  - F97 went into one of two lists;
  - an old link was never revisited;
  - a permission hid the main entry silently;
  - checks ran on the dev server, not the deployed build (F114);
  - the deploy stopped before D-7 (F115).

**Input given to the orchestrator** (its design; these are proposals, mechanical first):
1. **An intent map by screen.** Each surface (Threads sidebar, Thread view and start, Workflow lists, Workflow graph
   and editor, Documents, Data model, Account, Projects) gets one short section, with stable IDs. It lists:
   - the standing reference;
   - the governing F-items and ADRs;
   - the principles that apply.

   The companion can keep it as an index in this file.
2. **Briefs carry the surface.** `template.dmw-brief` gets a "Surface intent: <map section>" line beside the Contract.
3. **Reports and reviews give a surface verdict.** Does the whole screen still meet every item in its map section?
   Which other components do the same job (two lists, two searches)? Is anything left pointing at a replaced entry?
4. **A journey walk before each demo or deploy.** An Opus audit, on the deployed build as fictional users, walks the
   journeys against the map:
   - start a Thread from every entry point;
   - choose a Workflow;
   - edit a Workflow;
   - set a picture;
   - open each project.

   Deploy acceptance includes D-7.
5. **Mechanical checks, as ratchets:**
   - one gated-action component that says why an action is unavailable, and a lint against a bare
     `permitted ? <Button/> : null`;
   - end-to-end checks against the nginx build, with its CSP;
   - one entry function per user intent, such as starting a Thread.
6. **Reading an accepted ADR into a screen.** The builder quotes the sentence and the map section. Where they can be
   read two ways (list or page), the builder asks before building.

**Passed on.** 29 Oct, on his word. F107 to F118 followed at about 04:40 Berlin, on his word.
**Adopted by the orchestrator (29 Oct).**
- `template.dmw-brief` has a "Surface intent" line, and the role duties ask for a surface verdict.
- A journey walk on the deployed build runs before every demo and deploy.
- The ratchet checks follow after the morning update.
- The map is [intent-map.md](intent-map.md) (`0764fed4`). The companion keeps it: every new F-item goes into its
  section there as it is recorded.

**His direction (29 Oct): loose guidance, and intents without conflicts.** "is that overkill? I wuld just like loose
guidance tso the agents can find the relvant information for this, and we should make sure the itnents are
non-conflicting".
[His words](sources/johannes-intent-2026-10-27-frontend.md#loose-guidance-not-overkill-intents-without-conflicts-29-oct)
- **The map stays,** as the place agents find the relevant intent. It isn't a checklist.
- **The process additions stay light.** A pointer in the brief is enough, not mandatory verdict fields or extra
  review rounds.
- **The open points get resolved,** so that no two intents contradict each other. The map lists 24 of them under
  "Open" (29 Oct).
  - Where his recorded words or the field's practice settle one, the orchestrator settles it.
  - Only what is truly his comes to him, batched, with a recommendation each.
  - Each answer is recorded, and the losing item is marked superseded, so the map holds one intent per point.

**His answers on five open points (29 Oct, about 04:50;** verbatim at `sources/johannes-intent-2026-10-26.md:1526-1534`,
the orchestrator's commit `346126d7`**).** The map is updated.
- **ADR-0031 D4 / F108:** "The sidebar IS the Inbox". There is no separate inbox page.
- **F106:** the LLM is chosen per Thread and carries through the agent steps, with the context handed on in the same
  Thread. Only where that isn't possible is it chosen per step. Steps and reviews hit the cache.
- **F95 against ADR-0026:** review steps are steps of the Workflow, by agent or by hand, saved after each and looping
  until complete. The merge into the data model is the modelling Workflow's final step. "you can check how v1 did it, i
  thought we already guilt that why need to ask?"
- **F94:** "WE DISCUSSED THIS ALREADY". Daniel's page is the inspiration for DMW's own regest view, never a page in a
  frame. Annotations show just like in v1, directly on the Documents page, from what the data model links to the
  document.
- **Tabs (ADR-0039):** F22's L/R marks and F42's split question are settled: "Yes done!"
- **Companion lesson.** I listed F94 and F95 as open although his recorded words already answered them ("his answers
  on F94 and F95", 28 Oct). From now on, I check his words and v1 before listing a point as open; the map's "How to
  use it" says so.

**Conflict pre-sort (29 Oct, the orchestrator's request).** Of the map's 18 remaining open points, nine are answered
by his recorded words. They are settled in the map, and the losing reading is superseded:
1. **"Zuletzt übernommen" (F108)** goes with the overview page: "I am not sure why there even is any such overview
   page … at all", and "The sidebar IS the Inbox". *Superseded:* CU-10's "recently merged" section on /threads.
2. **The DMW core's Threads area (F107 addendum)** says why nothing starts there and where it can: his "for now just
   read only", and P-B.
3. **F101 against F99 and W-7.** Inputs a later step needs are asked at that step: W-7 option B, which he accepted on
   27 Oct, and F99's "asked where the step needs them". Only an input the first step needs blocks Start, with a
   message saying what to do. *Superseded:* the companion's reading of F101 as "block Start while any required input
   is missing".
4. **F105, "the same agent thread"** is his intent, restated in the LLM answer: "context handoff for the same thread"
   (`sources/johannes-intent-2026-10-26.md:1528`). *Superseded:* the annotate step's isolation, where a talk step
   follows it.
5. **F111's groups.** His two groups (DMW's own, and the project's) match the built grouping. Favourites and parts
   come from F97. No conflict.
6. **F95's "definition"** goes from the cards ("Then fix that :)"). V4's "step definition" stays the class's label
   wherever terms are shown. No conflict.
7. **V16 against V14.** V14's later answer, R1 (b) of 28 Oct night, settles releasing: later, a release Workflow.
   *Superseded:* V16's "the release run in a Thread" for now. V16's checks still run as a Thread.
8. **F1.** Settings were reached from the project menu "as proposed", so the proposal's menu layout is accepted.
9. **F6.** J-02 (a), 29 Oct (`sources/johannes-intent-2026-10-26.md:1421`): the checkpoint download and the backup to
   the owner's account are in the MVP, and write-back comes after it. *Superseded:* F6's "out of scope for now".

Eight went to the orchestrator for it to settle by v1 or practice, or to bring to him:
- the tab titles;
- F103's guideline control;
- the artifact search's home (F38);
- F59's graph direction;
- one owner of the ABox;
- the Data model page's questions;
- where F72's OWL 2 profile is set;
- F18's group ownership.

M-6 isn't a conflict: it waits for Daniel's answer.

**The eight, settled by the orchestrator (practice), 29 Oct.** It decided under his delegation ("please decide these
things for me for now unless they are very unclear", the orchestrator's commit `c786fe8a`); all of them are
reversible. They're in the map:
1. **Tab titles.** A tab is titled by what it shows. Three "Threads" tabs is a defect, handled with F116.
2. **F103's guideline** is one of the Thread's inputs, prefilled from the project's binding with that source named
   (ADR-0032 D4), and changeable per Thread. *Superseded:* the guideline as a project binding only, hidden from the
   Thread.
3. **The artifact search,** corrected by the orchestrator, 29 Oct (there is no sidebar artifact list): the existing
   "Find an artifact" in the Workflow view's context panel gets the type filter, so there is one artifact search.
   *Superseded:* F38's "Library › Artifacts", and the first settlement's "sidebar's Artifacts list".
4. **F59's direction** follows F76's rule: the view owns it, and the default is in the preferences. *Superseded:* the
   direction as a preference only.
5. **One owner of instance data** (module D), with two lenses that don't repeat each other:
   - Documents, per document (his F94 answer);
   - the Data model page, as the overview (classes, checks, instance counts linking to their documents).
6. **His questions on the Data model page** (checks, Instances, the overlap) are answered by the orchestrator
   directly, with point 5.
7. **F72's OWL 2 profile** is a project setting, because it's a property of the ontology. The reasoner stays swappable
   (V17). *Superseded:* the profile as a personal preference.
8. **F18's groups** are installation-level groups given access to particular projects, like GitHub's organisation
   teams. *Superseded:* groups owned by a project.

Only M-6 stays open, waiting for Daniel.

## Principles and lessons from the 28 Oct review (F78 to F83), for the orchestrator

His role split, restated on 28 Oct: "the deciding decisions are made by the orchestrator, you are
just reviewing with me and noting down my intent … make sure that lessons learned and principles
derived overall also go in". The F78 to F83 sketches are the companion's, not decisions. The
orchestrator designs from his intent and these principles.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-companions-role-intent-not-design)

- **P-A, no split brain in the UI either.** One shared part per job (page frame, title, page tabs,
  cards, badges, option cards, rows with actions), each declared once and reused. Pages built one
  by one are the UI form of the duplication he asked to remove in the backend. (F80; the Opus audit
  `.local/ux-review/ui-consistency/report.md` lists the instances.)
- **P-B, actions, not dead displays.** Whatever the user sees about their own things should offer
  what they can do with it, or not be shown. (F82, F78's PC list, the GitHub "not configured".)
- **P-C, show only what's needed now, details on demand.** Status first, then actions. Setup text
  only while it is needed, and explanations on hover or focus rather than paragraphs. Technical
  metadata goes behind Details. (F78, F81, F49.)
- **P-D, compact and organized, in the UI and in the code.** Small option cards like Language and
  Theme. Settings declared in one place in code, so they can be found and stay modular. (F81, F71.)
- **P-E, one name for one thing everywhere.** The avatar menu and the page tabs use the same entries
  and names. (F79; the same lesson as "model" in V4.)
- **P-F, write for historians, keep the backup for experts.** The main path needs no console. The
  copied command stays as the backup; build-from-source instructions are not a user path. Internal
  names such as test labels never reach the screen. (F78, F47.)
- **P-H, organized UI code, less of it.** All UI components are categorized and sorted by meaning
  (semantics), files stay short, and repeated parts are unified into consolidated components, so
  there is less code and styling gets easier. This is the code-organisation rule of AGENTS.md
  (files under about 500 lines, subfolders by concern), applied to `frontend/src/ui/`.
  (F80, his addition of 28 Oct.)
- **P-G, data lives with its owner.** Each kind of data has one owner, and is versioned, reviewed and
  shared the way that owner does it. **The memory part is withdrawn** (28 Oct, night, with F83):
  "memories are something for personal work only". Memories stay personal and project data in
  module C, outside the library, never shared beyond their project. (F23, V7.)

**Companion lessons (mine):**
- I misstated his words twice: F47's "no console" applies to historians, with the command as the
  backup; and memories have no cross-project scope.
- I offered mockups and design proposals he hadn't asked for.
- The fix: quote his decision before restating it, and check the spec before explaining how
  something works.

**Added from the batch 15 review (28 Oct, afternoon, F86 to F105):**
- **P-I, a screen is accepted against his intent, not only against its function.** Every check on the
  regest page asked "does it work"; none asked "is it what he meant" (F94). Mechanical forms: an
  end-to-end check that fails on raw IDs, hashes and URNs in visible text, with a ratchet baseline; a
  critical run through the app from instructions before each demo (F104, his Terra direction); reviewers
  question the design. The screen leads the user's focus and answers their questions without extra
  reading (F95, F98, F100).
- **P-J, the demo shows DMW as decided, or says where it doesn't.** Test-made PCs (F86), the light search
  (F91) and a 361-entry sample (F92) each showed less than the product without a word.
- **P-K, one component per job, used everywhere.** The Thread's entry picker kept its own search after the
  shared one arrived (F102); the regest page brought a second visual language (F94). P-A, again, now in
  the code: a sweep for duplicates before more is built.
- **Companion lesson:** I checked claims against the code before answering (F89's skew, F102's picker,
  F105's isolated step), which kept the answers exact; the reproduction of F89 also showed that a stale tab
  can look like a server fault.

**His close of the review (28 Oct, afternoon):** "ok i think this is enough to work through for now for the
orchestrator and work with me to get the actual demo stable and useable for the workflows to be used by actual
historians under some guideance by me, especailly makint sure the connector works :)". Passed on.
**All of F86 to F106 and P-I to P-K passed on** (28 Oct, afternoon, on his word "please pass your findings all to
the orchestrator"), in batches and then as one index message.
[His words](sources/johannes-intent-2026-10-27-frontend.md#the-review-closes-a-stable-demo-for-historians-with-a-working-connector)

## Defects found while testing (27 Oct), passed on 27 Oct, night

- **Import, a project without content:** in RG_test, `GET /projects/{p}/content/workflows`
  answers 404 "The project has no content yet; it starts with the first change set". The
  import dialog shows that error only inside the collapsed **Advanced**
  (`features/sources/import/UpdateWorkflowField.tsx:12`), so **Connect and import** is grey
  with no visible reason (`CloudImportForm.tsx:98`). The same gate blocks Local for text
  documents (`LocalImportForm.tsx:38`). A new project also has no update Workflow such as
  "Ingest text documents", so it can't import text documents at all.
- **Cloud, a private repository:** the mirror reads only public `https://` addresses
  (`sources.import.cloud.remoteHint`). `HisQu/RG_data` is not readable anonymously, so its
  first fetch would fail.
- **Last project administrator:** the role dropdown and **Remove** look usable; the refusal
  only comes from the server (`server/src/dmw/accounts/services/members.py:129-140`). Decided as F12.

## Interpretations given to the orchestrator overnight (27 Oct), for his morning review

He handed over for the night with: ask the companion if something is unclear, "verbatim to come
back to my initial wording and handling interpretations"
([his words](sources/johannes-intent-2026-10-27-frontend.md#hand-over-for-the-night-f11-to-f40)).
The orchestrator's plan is `.local/wt/f19-plan/docs/plans/frontend-f19-f40.md` (I-1 to I-10).

- **I-4, the import at the morning demo.**
  - **Answered:** the Thread-view version (the lean F16 form in the Thread view's preparation,
    with "Run Workflow"), because his last word (F34) is "nothing starts in a modal … the modal is
    gone" and he wanted "the things being done so far" done.
  - **Interpretation:** "continue on the Import Documents form" means the form itself, not the
    batch-4 dialog.
  - **Interpretation:** fall back to the batch-4 dialog only if the move isn't working by morning.
- **I-5, the split question.**
  - **From his words:** with the split closed, ask "Open in split view?" with Yes and × (F31);
    with it open, replace the pane beside the document (F26, F22).
  - **Interpretation:** F34's "simple modal in case split view replacements are in order" is read
    as that same question when the split is closed, not as a question before every replacement.
  - **Our addition, not his:** ask before replacing a pane that holds an unsaved draft.
- **I-7, versions.**
  - **Corrected:** the project content gets its own version from 1.0.0 too ("initial version on
    first project start at 1.0.0 for all things"), alongside items, corpora and Workflows.
  - **Interpretation:** a prompt change is proposed as minor, with a hint at merge to choose major
    if it changes what the step does. It is never a patch, since ADR-0028's editorial kind covers
    only names, descriptions, labels and comments.
- **F13, "Report a problem…" (asked by the P1 builder).**
  - **Answered:** (b), not a modal. It becomes a route the workspace opens beside the current
    page (`/report-a-problem?reference=<id>`), from the "?" menu and from an error's reference
    link, so the error stays visible while you describe it.
  - **From his words:** the entry point in the "?" menu and from the error box (F13), and "We can
    get rid of as many popups as possible that block the usage of the rest of the app" (F34).
  - **Interpretation:** a title-and-description form is not one of the short decisions he keeps
    as modals. Because of "I would like not more pages", it appears in no section bar or
    navigation list; it is only opened from "?" and from the reference.
- **F23, how a kept memory reaches its review step (asked by P3, ADR-0031 D5).**
  - **Answered:** `memory` becomes one data kind in ADR-0032 D1's closed set, a reference to
    one memory; storage stays in `dmw.threads.memories`. P4, which owns ADR-0032, takes the
    amendment.
  - **From his words:** inputs and outputs with data types in DMW's vocabulary (F28), "adding
    that vocabulary for those inherently needed processes" (F23), and "anything with the same
    input and output type would be then selectable" (F37).
  - **Interpretation:** each memory proposal gets a small "Keep a memory" Thread, keyed by the
    memory, whose review step waits, linked both ways with the Thread and step it came from.
    Open for the morning: whether the keep part should instead run inside the originating Thread
    ("attached to any step, any thread anywhere").
- **F11, where Daniel's regest viewer runs (asked by the release-workflow helper).**
  - **Answered:** option A. A library Workflow, "Render the regests", has one tool step on the
    host's connector. It checks the pinned `HisQu/Ontology-Development` script (commit and
    SHA-256) and renders the model version's ontology and the accepted instance data into an HTML
    page. The Regests (prototype) tab on the Data model page shows the newest render in a
    sandboxed iframe, with term links back to the page. "Render…" opens the Thread view. The
    script is pinned, not copied, and upstream stays unchanged (`Viewer.term_link` subclassed).
  - **From his words:** "we can pin", "lives with the ontology view and output view panels", "for
    the ABox review part" (`sources/johannes-intent-2026-10-26.md:547-555`); "The regest tab may
    use daniels script however we like" (`:596`); a prototype under the Data model page (F11); work
    runs as a Workflow in a Thread (F16, F34).
  - **Not chosen:** the server running the script (breaks ADR-0015's rule that item tools run on
    connectors), or a page only per release (no live view during ABox review).
  - **Interpretation:** a sparse page is acceptable for the prototype while RG's results use K-9's
    local-entity form, provided the tab says so plainly. The K-9 to FCO factoid adapter is the next
    step. He may ask Daniel to collaborate on the integration.
- **F23, memory permissions and views (asked by the memories-threads builder, M-1 to M-5).**
  - **Corrected (M-1):** "we can give permissions for it in user settings"
    (`sources/johannes-intent-2026-10-26.md:647`) means the person's settings under Profile, as in
    F34 ("a config for the user themselves under profile, where we have user settings"). The
    builder had read it as the project settings page only.
  - **From his words:** a person's own memory settings, at least the policy for their agents'
    personal memories, live in Profile › user settings.
  - **Interpretation:** the roles that may keep, edit and approve project memories, and the
    project-memory policy, live on the project settings page, following F10's split. Defaults stay
    MEM-2. Built provisionally.
  - **Fit, no change (M-2 to M-5):** a change set without a Thread keeps a standalone review view
    with no navigation entry, as a transition until ensured review Threads cover every source.
    "Waiting for you" holds review rows and Threads with a person step waiting. "Keep as memory"
    opens the preparation beside the origin Thread, then its own small Thread. Memories are reached
    from the Thread and Workflow views, and "My memories" stays in the profile (option A, PM-6).
- **F28 and point 8, required inputs a person gives (asked by the defaults-wiring helper).**
  - **The conflict:** W-7 invariant 4 ("every required slot is bound",
    `content/process/workflow_rules.py:149`) and the tool-step check
    (`tool_step_checks.py:170`) refuse any Workflow with a required input that nothing fills, so the
    recursive asking he asked for (point 8) would almost never show.
  - **From his words:** keeping the invariant (A) contradicts F33 ("unless there are by design
    required inputs that need to be selected by the user … more and more inputs becoming fixed
    defaults") and point 8 ("proxy that recursively").
  - **Interpretation:** option B, relaxed with a guard: a required input may stay unwired if it is
    declared as one a person gives, so validation still finds no undeclared holes (F28 "clarified,
    what is required"). The question is asked where it's needed, at the step or recursively at the
    waiting step, not necessarily at the start of the run.
  - **Needs his acceptance:** it amends W-7 invariant 4. Asked in the thread on 27 Oct; built
    provisionally until then.
- **W-7 invariant 4, required inputs a person gives: accepted (27 Oct, after lunch).** Option B: a
  required input may stay unwired if the Workflow declares it as given by a person; validation
  still refuses undeclared holes; DMW asks for it where it's needed, at the step or recursively at
  the waiting step. [His words](sources/johannes-intent-2026-10-27-frontend.md#after-lunch-going-live-the-step-view-input-cards-person-given-inputs-f55-f56-f61-w-7)
  Passed on to the orchestrator and the defaults-wiring helper, 27 Oct, after lunch.
- **F55, "Take over" without an offer (asked by the threads-workflows-ux builder).**
  - **The gap:** T-9 lets only the host offer the host role; a reader cannot take a Thread over
    unless offered.
  - **Answered for now:** build Take over as T-9's accept of an offer, with the confirmation and
    going live on the last-used or only ready connector. Without an offer, the line reads "Runs on
    ‹host›'s PC" and Fork stays available.
  - **Open, asked in the thread:** whether Take over without an offer asks the host (new server
    action and notification) or forks and runs the copy on your PC (his Q-19 rule: "pick-up from
    the server copy is a fork").
  - **Decided (27 Oct, afternoon):** both. If the host is online, "Take over" asks them, and they
    approve with one click (new server action, "request the host role", and a notification; on
    approval T-9's hand-off runs, with the taker's confirmation). If the host doesn't answer, or
    the Thread is saved and the host offline, DMW offers "Fork and run it yourself" (his Q-19 rule).
    [His words](sources/johannes-intent-2026-10-27-frontend.md#take-over-without-an-offer-f55)
    Passed on to the threads-workflows-ux builder and the orchestrator, 27 Oct, afternoon.
- **F61, which ontology type an artifact's input card shows (asked by the step-and-cards builder,
  Q-SC1).**
  - **Today:** `dmw-process@2` has classes per item kind (`dmwp:Artifact`, `dmwp:LabelList` …),
    none for "Corpus description" or "Guideline"; P-18 lets only Workflows and steps declare
    project subclasses.
  - **Answered:** option A as an interim for this package. Input cards show the item's class
    ("Label list", "Artifact" …) with the artifact's name as title; "Item" and "Type not declared"
    disappear.
  - **From his words:** the target is B, the type from DMW's ontology such as "Corpus description"
    (F61), and "anything that can be an input can be a type … encoded in the DMWs own ontology …
    We need to be consequent on that" (`sources/johannes-intent-2026-10-26.md:623-627`). B belongs in
    ADR-0032's revision, not a separate optional package.
  - **Interpretation:** "consequent" means any item kind that can be an input may carry a project
    subclass, not only artifacts, as P-18 allows for Workflows and steps.

## Vocabulary rework, `dmw-process` (V1 to V6), 27 and 28 Oct

His words: [sources/johannes-intent-2026-10-27-frontend.md](sources/johannes-intent-2026-10-27-frontend.md), sections "The vocabulary rework: review the whole file against the
standards" to "Fix the Port in the vocabulary". Research: `docs/research/literature/dmw-process-vocabulary-mapping-2026-10-27.md`
and the R7/R8/R9 syntheses beside it.

- **V1 · Port becomes Parameter (decided, 28 Oct).** Every input and output definition of a step or
  Workflow is a formal parameter: rename `dmwp:Port` to `dmwp:Parameter`, label "input or output",
  under `p-plan:Variable` and `bioschemas:FormalParameter` (the term resolved through the pinned
  RO-Crate 1.3 context, replacing the non-existent `schema:FormalParameter`). How a parameter is
  filled (a `Binding`, or a link from an earlier step's output) stays separate and is not a
  parameter. The companion's first recommendation (only declared Workflow inputs) was wrong: a step's
  `{guideline}` slot is an input definition whatever fills it.
- **V2 · Data, types and values (agreed, 27 Oct).** Keep apart: what kind of thing (an entity class,
  open and ontology-defined per ADR-0032's revision); how a value is written (plain text, numbers and
  yes/no as XML Schema datatypes, not own classes); one or several (on the parameter); running once
  per value (the run's business). The duplicate short-name field (`valueKind`) goes.
- **V3 · Role (agreed, 28 Oct).** Keep `dmwp:Role` under `prov:Role`, label "project data role":
  the role in which a step execution uses a project item, recorded as a PROV qualified usage. Not a
  permission such as curator; no link to DUL's Role.
- **V4 · Labels (agreed, 28 Oct).** `Step` "step definition", `StepUse` "workflow step" (decided
  27 Oct, IRI kept), `runs` "uses step definition", `ModelRoute` "model execution route". Open: also
  renaming `runs` to `usesStep` (recommended; asked on 28 Oct).
- **V5 · Sources of truth referenced, not hardcoded (decided, 28 Oct).** The vocabulary file is the
  single source; code refers to it instead of repeating it. Found: the server loads the file once
  and checks every term name (`DMWP.term`, `content/process/graph/vocabulary.py`), but the graph
  writer repeats the external superclasses beside the local class
  (`item_triples.py:226`, `:283`, `item_classes.py:62`, `declaration_triples.py:102`), so the
  alignment lives in the file and in Python; the web app keeps its own copy of the namespace
  (`frontend/src/api/content/workflowsApi.ts:144`).
- **V6 · Runs are exported with standards (explained, 28 Oct; his confirmation of the picture
  pending).** A Thread is one overall activity following a plan (`prov:hadPlan`), made of many
  activities: step executions (`p-plan:correspondsToStep`), attempts, agent turns, tool calls,
  answers, each part of the Thread (wfprov or ProvONE). Status in an export: schema.org action status.
- **V4, names: reopened for an expert review (28 Oct).** He asks for better names than `StepUse`
  and `runs`/`usesStep`, and says "model" in `ModelRoute` is ambiguous; all names reviewed against
  the industry-standard ontologies, reuse first, from an ontology-engineering expert's view, and
  the vocabulary extended to cover everything in DMW that needs it, memories included. An Opus
  helper writes the proposal (`.local/vocab-review/proposal.md`). [His words](sources/johannes-intent-2026-10-27-frontend.md#names-reasoning-first-memories-the-dmw-basis-chat-with-the-agent-only-v4-to-v8-f63-to-f72)
- **V7, memories (28 Oct).** Asked what the vocabulary does with memories: today only a reserved
  `Memory` class; the review proposes their terms (F23: memory as a data kind).
- **V8, complete coverage (28 Oct).** "Can we fix and extend the vocabulary now to be compelte for
  all thigns we have in the DMW that need it?" Part of the review.
- **V4 addition (28 Oct).** Every term gets a short description. "LLM route" replaces "model execution
  route" for `ModelRoute` (his "Yes thats better"). He wants to check the vocabulary against the
  conventions of Daniel's FCO and FCX. Measured: of 94 declared terms, 27 carry `rdfs:label` and 53
  `rdfs:comment`, none a formal definition; the ontology header has no title, licence, publisher or
  preferred prefix, and the version is "dmw-process@2", where FCX 0.3.0 carries bilingual titles,
  CC BY 4.0, publisher, `vann` prefix, `owl:imports`, a semver `owl:versionIRI`, and definitions and
  examples as `obo:IAO_0000115`/`IAO_0000112` in en and de. Passed to the review as a requirement.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories-and-people-in-threads-v4-v7-f70)
- **"Model" disambiguated (28 Oct).** He asked for a check of other ambiguous uses of "model" and a
  note in DMW's Lords Command setup that "model" always says LLM, data model or the other kind.
  Passed to the orchestrator, 28 Oct (not an F-item). [His words](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories-and-people-in-threads-v4-v7-f70)
- **F62 to F72 wait** until the vocabulary review is finished ("When we finished with the vocabulary
  review"). [His words](sources/johannes-intent-2026-10-27-frontend.md#viewing-the-vocabulary-llm-route-memories-and-people-in-threads-v4-v7-f70)
- **V6, runs exported with standards: decided (28 Oct).** He found the picture sensible and asked
  for the decision: what a Thread did is recorded with PROV-O (the Thread as one activity following
  its Workflow via `prov:hadPlan`; each step execution, attempt, agent turn, tool call and person's
  answer as an activity of its own, with what it used and generated and who did it), P-Plan
  (`p-plan:correspondsToStep` from an execution to its workflow step) and wfprov (part of the
  Thread); status as schema.org action status. Shared as a Workflow Run RO-Crate. No local run
  classes. [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)
- **V7, memories: decided (28 Oct).** A memory is not a skill. The vocabulary gets a small `Memory`
  class of its own, its origin recorded in PROV (derived from the Thread entries). [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)
- **V11, modularity (open, 28 Oct).** He asks how ontology modules with several files and namespaces
  are implemented and thought through, instead of one monolith, and whether Patrick's last v1 dev
  branch, his own branch commits and v1's solutions were looked at. An Opus helper reviews them and
  the v2 design (`.local/vocab-review/modularity.md`). [His words](sources/johannes-intent-2026-10-27-frontend.md#memories-the-run-export--the-vocabularys-home-modules-the-regest-viewer-the-ownership-findings-v6-v7-f70-f73-to-f76)
- **V12, the vocabulary checked like a project, and fixed thoroughly (decided, 28 Oct).** Reasoning,
  SHACL and competency questions run on the vocabulary itself, exemplarily, and the expert fixes it
  thoroughly so it is sound and ready to publish. [His words](sources/johannes-intent-2026-10-27-frontend.md#reasoning-shacl-and-cqs-on-the-vocabulary-itself-fix-it-thoroughly-v12)
  **Interpretation:** "fix the thigns thoroughly" accepts the review's recommendations VR-1 to VR-7,
  VR-9 and VR-10. VR-8 stays open on the creator and whether Daniel is a contributor. An Opus
  helper builds `dmw-process` 3.0.0 as a draft outside the repository (`.local/vocab-review/v3/`),
  with its own reasoning (OWL 2 RL), SHACL, CQs, a fictional instance graph, HTML docs and a
  migration list; the orchestrator integrates it and makes the checks a permanent gate.
- **VR-8, release metadata (28 Oct).** Accepted: release 3.0.0, CC BY 4.0, publisher hisqu.de, FCO's
  style, generated HTML. Creator and contributors: he expected earlier agreements. Checked: none are
  recorded. The prepared publication (PR HisQu/hisqu.github.io#23, head
  `Krarilotus/hisqu.github.io:dmw-vocabularies`, `public/dmw/README.md`) serves releases under
  `https://www.hisqu.de/dmw/process/<n>` behind w3id and cites "DMW process vocabulary, release 1
  (`dmw-process@1`). HisQu project, 2026", naming no person; no licence is stated there. Open: the
  creator and whether Daniel is a contributor. [His words](sources/johannes-intent-2026-10-27-frontend.md#release-metadata-and-the-upgrade-now-and-in-full-vr-8-v13)
- **V13, the upgrade now and in full (decided, 28 Oct).** Because a project on an older basis would
  see an older vocabulary than the server writes, the move to 3.0.0 happens now and completely: every
  existing project and the DMW core move in the same change; no period with mixed versions. The
  deprecation links stay only so that history pinned to the old names still resolves.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#release-metadata-and-the-upgrade-now-and-in-full-vr-8-v13)
  **Precedent found (28 Oct, by the orchestrator):** v1's HisQu ontologies,
  `legacy/deps/Ontology-Development-coreApplied/src/ontology/fco.ttl` (lines 57-64) and
  `legacy/deps/Ontology-Development/src/ontology/rgo_core.ttl` (lines 60-69), carry CC BY 4.0,
  publisher `https://hisqu.de`, one `dcterms:creator` given as an ORCID IRI (the same in both), and no
  contributors; `fco_extraction.ttl` has licence and publisher but no creator. Asked: whether the
  same pattern, and which creator and contributors, apply to `dmw-process`.
- **VR-8, creator decided (28 Oct).** Johannes alone is the creator of `dmw-process`. No contributors
  for now; Daniel may be added later, without asking him now. FCO and RGO are Daniel's, published by
  him, so their creator line is not copied. His ORCID IRI is asked for in the thread; until then the
  draft keeps a marked placeholder. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-vocabularys-creator-vr-8)
  **ORCID (28 Oct).** At his request a Sol helper looked up his ORCID iD in the public registry:
  `https://orcid.org/0009-0004-3579-1399` (Johannes Mitschunas; affiliation matches his HisQu
  profile). Passed to the 3.0.0 draft as `dcterms:creator`; his confirmation asked.
- **M-1 to M-5, modules and namespaces (decided, 28 Oct; report `.local/vocab-review/modularity.md`).**
  [His words](sources/johannes-intent-2026-10-27-frontend.md#the-m-points-decided-m-1-to-m-5)
  - **M-1:** a project setting for its term namespace, proposed when the project is created and
    fixed at its first release, enforced by a check; for RG, `rgx:` is registered or moved under
    `…/hisqu/rg/`.
  - **M-2:** one namespace per owner and release unit; a project's modules (one file per module)
    share it, as RGO's four files do. He adds: projects will build their own data models with
    several namespaces and files, so the setting is a list (a default for new terms, more where a
    project releases several ontologies separately), each module declaring one of them.
  - **M-3:** a project's replacement of the DMW vocabulary may change labels, definitions and
    axioms, may not drop a term the software writes nor add `dmwp:` terms. Added by him: it must stay
    consistent under reasoning, pass the process shapes, and carry verifiable competency questions.
  - **M-4:** process checks read the project's pinned vocabulary, with a check that it declares every
    term the running software writes ("update your DMW basis").
  - **M-5:** PROV-O and P-Plan pinned as modules in the DMW project, Web Annotation and HiCO in RG.
    He asks whether v1's web import hooks do this. Found: v1 imported ontologies as uploaded files
    and GitHub tags (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/OntologyImportDialog.tsx`
    on `dev`), and never resolved `owl:imports` (modularity report §2.3). **Proposal (not yet
    accepted):** a web variant of v2's pin, which today pins Git repositories by commit and SHA-256:
    fetch a standard once from its official IRI, store it as a module item with the source IRI,
    version IRI and SHA-256, and update it by a reviewed bump with the same update button.
- **M-6, developing a shared ontology with DMW (open, 28 Oct).** He asks how Daniel would develop
  FCO, FCX and RGO further with DMW, since they are the basis for data modelling. [His words](sources/johannes-intent-2026-10-27-frontend.md#developing-daniels-ontologies-further-with-dmw-m-6)
  **Proposal (not yet accepted):** an ontology has one home, as OBO practice has it. When Daniel
  develops with DMW, his ontologies get a DMW library project of their own (F63: shared by several
  projects), owned by him, with `fco:`, `fcx:` and `rgo:` in its namespace list (M-1); he models,
  reviews and releases there through Threads and Workflows, and the project publishes each release
  to his GitHub repository. RG and later HisQu projects pin that project's releases instead of his
  repository, and propose changes to it as change requests. Until he moves, his repository stays the
  home and RG sends him suggestions.
- **M-5 web pin decided; ORCID confirmed (28 Oct).** Standards such as PROV-O, P-Plan, Web Annotation
  and HiCO are fetched once from their official IRI and stored as module items with source IRI,
  version IRI and SHA-256, updated by a reviewed bump with the update button. His ORCID iD
  `https://orcid.org/0009-0004-3579-1399` is confirmed as `dcterms:creator`. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-web-pin-and-his-orcid-confirmed-m-5-vr-8)
- **Passed on (28 Oct).** The 3.0.0 draft (`.local/vocab-review/v3/`, `run-checks.py` exit 0: 33 passes,
  0 failures, 5 warnings inherited from PROV-O and the datatype map), V1 to V13, VR-1 to VR-10, M-1 to
  M-5, F72 and F73 went to the orchestrator in one brief with F62 to F77. M-6 stays open.
- **V14, publishing the vocabulary is DMW's own process (decided, 28 Oct).** The published vocabulary
  (Turtle, HTML documentation, the release under w3id) is the output of DMW's process, not a page an
  agent made by hand. [His words](sources/johannes-intent-2026-10-27-frontend.md#the-published-vocabulary-is-the-output-of-dmws-own-process-v14)
  **Proposal for how:** the DMW project's release is a Workflow, as releases are (his decision of 27 Oct
  morning): it takes the project's vocabulary module at a version, runs the gate (reasoning,
  consistency, SHACL, CQs), generates the HTML with pyLODE in a tool step, and publishes the release
  files to `HisQu/hisqu.github.io` (today's PR #23 layout) through the GitHub connection; the run is
  recorded like every run (V6). The expert's `docs/index.html` is only a preview.
  **Open:** who may start that release run in the read-only DMW project (ADR-0037 D5 allows only the
  installation to write it).
- **V15, deprecated terms questioned; Astra critique (28 Oct).** He asks why the draft keeps 23
  deprecated terms with "(deprecated)"/"(veraltet)" in their labels, whether they can go entirely, and
  for an Astra reviewer to critique the draft in the context of the actual software. Running:
  `.local/vocab-review/astra-critique.md`. The orchestrator's integration of 3.0.0 should wait for its
  verdict on the deprecated terms. [His words](sources/johannes-intent-2026-10-27-frontend.md#veraltet-in-the-labels-an-astra-critique-v15)
- **V16, the vocabulary's checks run through DMW itself (decided, 28 Oct).** He expected to see the
  Workflow in DMW that checked the vocabulary. The 3.0.0 checks ran as an agent's script
  (`.local/vocab-review/v3/run-checks.py`) outside DMW, because the DMW project has no vocabulary
  module yet (F73) and process checks don't reason first yet (F72). The script is a stand-in: once
  F73, F72 and V14 are built, the vocabulary's 19 shapes and 14 competency questions become shapes
  and question items of the DMW project, and the checks and the release run in a Thread there,
  recorded like every run. [His words](sources/johannes-intent-2026-10-27-frontend.md#konclude-dmws-reasoner-and-checks-run-through-dmw-itself-v16-v17)
- **V17, Konclude (open, 28 Oct).** DMW's reasoner today is `reasonable` (Rust, OWL 2 RL) plus the
  OWL 2 RL false-head rules as SPARQL and unsatisfiable-class patterns (`docs/components/checks.md`,
  steps 2, 5, 6); full DL is to come from NRESE (OWL-RS) behind the same contract, Konclude named only
  as an alternative (Q-4). The expert used Konclude because the companion's brief asked for a native
  OWL 2 DL check without Java if feasible, not for speed. OWL-RS measured on 3 Oct that Konclude
  answers 30 W3C DL tests wrongly and leaves 100 unsupported (`OWL-RS/docs/design/owl2-dl-performance.md`,
  table row 5); NRESE's DL engine (ADR-0009 of OWL-RS, accepted 2 Oct) is meant to replace it.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#konclude-dmws-reasoner-and-checks-run-through-dmw-itself-v16-v17)
  **Proposal (not yet accepted):** Konclude is no part of DMW: no dependency, and its pass on the draft
  counts only as an informal second opinion. DMW's reasoning stays `reasonable` (RL) now and NRESE for
  DL when it's ready.
- **V15 decided (28 Oct): no deprecated terms.** Nothing is published, so 3.0.0 keeps no old names: the
  23 deprecated terms and their "(deprecated)/(veraltet)" labels go, and VR-9 is withdrawn for this
  release. Everything in DMW is replaced now and refers to the new terms: code, shapes, seeds, and
  stored content, Threads, provenance and released data are migrated in the same change, so no alias
  or split-brain remains. The companion's reading of "fix it thoroughly" as accepting VR-9 was wrong.
  Deprecation applies only from the first published release on. [His words](sources/johannes-intent-2026-10-27-frontend.md#no-deprecated-terms-replace-everything-in-dmw-now-v15)
- **V18, "vocabulary" or "ontology" (open, 28 Oct).** `dmw-process` is an OWL ontology (`a owl:Ontology`,
  imports, classes, properties, axioms); "vocabulary" was the research's word for a lightweight one.
  "Module" means DMW's item kind for one ontology file stored in a project. It exists as a file in the
  server's code, not as a module in the DMW project. [His words](sources/johannes-intent-2026-10-27-frontend.md#is-this-not-an-ontology-v18)
  **Proposal (not yet accepted):** call it the "DMW process ontology" everywhere (label en "DMW process
  ontology", de "DMW-Prozessontologie"; docs, UI, the publication), keeping the IRI `…/dmw/process`.
- **V18 accepted (28 Oct).** "DMW process ontology" (de "DMW-Prozessontologie") everywhere; IRI kept.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#verification-tooling-is-fundamental-v18-v19)
- **V19, verification tooling for every ontology, DMW's own included (decided, 28 Oct).** DMW must have
  the verification steps (reasoning, consistency, SHACL, competency questions) and the paths to
  generate and validate competency questions, as fundamental tooling of an ontology development
  tool; ask the orchestrator to build out what is missing. [His words](sources/johannes-intent-2026-10-27-frontend.md#verification-tooling-is-fundamental-v18-v19)
  **What exists** (`docs/components/checks.md`): the check run with `reasonable` (OWL 2 RL), the eight
  RL contradiction rules as SPARQL, unsatisfiable-class patterns, SHACL and competency questions with
  expected results; the library Workflows "Draft competency questions" and "Draft shapes"; term
  alignment checks. **Gaps found:** process checks don't reason first (F72); DMW's own ontologies are
  not modules of the DMW project and are never checked as ontologies there (F73), and there are two:
  the process ontology and the DMW terms vocabulary `server/src/dmw/kernel/dmw-terms.ttl` (`dmwt:`,
  alignment and provenance terms, loaded into every model request), also only in code; full DL waits
  for NRESE.
- **V20, competency questions and ontology generation, end to end for the demo (decided, 28 Oct).** His
  memory is right: the requirements name it. UC-2 (bottom-up in a Thread: proposed model changes,
  annotations or competency questions), UC-3 (intent captured as competency questions, checked as
  SPARQL), FR-MODEL-3 and -4 (CQs as versioned items, checked per model version) and FR-MODEL-9 (the
  build-out Workflow models selected entries; CQs come from a separate Workflow) (`docs/requirements.md`
  lines 113-148). Built: the library Workflow "Draft competency questions" (describe, draft, decide,
  check) and "Modelling mode: annotate and model". He wants the whole path built out for the demo:
  the expert's intent and the data worked on in Threads generate competency questions; they drive the
  generation or extension of the ontology; reasoning, SHACL and the CQs verify it (V19).
  [His words](sources/johannes-intent-2026-10-27-frontend.md#ontology-generation-from-competency-questions-for-the-demo-v20)
- **Astra critique of the 3.0.0 draft (28 Oct, `.local/vocab-review/astra-critique.md`, AR-01 to AR-09).**
  Verdict: a useful repair, not ready to integrate as is. Following from his decisions, passed to the
  orchestrator on 28 Oct: AR-02 (two exporter shapes reject supported behaviour: multi-item
  selectors and pins to older versions, shown by counterexamples), AR-03 (20 deprecated terms, not
  23; remove them, keep the old-to-new map as migration input only; keep the lifecycle state
  `dmwp:Deprecated`), AR-04 (process checks, type resolution and the Data model page must read one
  pinned model closure), AR-05 (several renames change value handling: class extensions of `Text`,
  JSON defaults, the memory value, UI controls per type), AR-08 (drop the prose-prefix gate and
  duplicate checks; no blanket lint on standard terms), AR-09 (three definitions overstate: content
  version, annotation set, tool step definition). Needs his decision: AR-01 (how changed immutable
  history and releases get new identities), AR-06 (graph coverage of start policy, choices and type
  alternatives; dropping the reserved Cookbook, usesCookbook, mentionsIri), AR-07 (plain public
  labels, served from the data model rather than i18n copies), Konclude (V17).
- **V21 (AR-01), the upgrade goes through the versioning system; the first release is 1.0.0.**
  Decided, 28 Oct. No separate migration machinery: each affected item gets a new version through
  DMW's versioning system. It computes the fingerprint itself, the old version stays as history,
  and the change note says why. The process ontology's first release is **1.0.0**, not 3.0.0. After
  that, changes come in small semver steps: patch for fixes, minor for additions, major only for a
  real breaking change. Open for the orchestrator: finished Threads have no next version. Confirm
  whether any installation holds Thread history that is not rebuilt from the fictional seeds. If
  none does, reseed; if some does, bring a proposal.
  [His words](sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6)
- **V22 (AR-06), the ontology grounds everything DMW does.** Decided, 28 Oct. The process ontology
  covers how the system works: the data types, step kinds, tools, Workflows and controls. The
  built-in Workflows, steps and tools are described in it, and the Thread's generated input fields
  rest on it. That includes the parameters' labels, bounds, patterns and choice lists (`sh:in`), each
  type alternative with its own multiplicity, and the start controls (automatic or on request; main
  or input). One owner: the runtime declarations stay the source, and the graph is their complete,
  lossless projection. Type resolution reads the ontology (AR-04). Interpretation, mine: Cookbook is
  the designed but unbuilt skill bundle (`docs/components/skills.md` SK-2: a versioned list of skill
  versions that a Workflow or Thread pins). Cookbook, usesCookbook and mentionsIri (the PS-4 check)
  enter the ontology when they are built, so the ontology never describes something that doesn't
  work.
- **V23 (AR-07), labels: standard terms first, plain DMW words only where no standard exists.**
  Decided, 28 Oct. Each term is aligned to the standard that covers it, and its label uses that
  standard's own term where one exists. Only where none exists does it get a plain label naming what
  it is in DMW. The definitions stay plain. Labels and definitions are served from the data model, not
  from i18n copies. Research was taken into account
  (`docs/research/literature/dmw-process-vocabulary-mapping-2026-10-27.md`, the expert review
  VR-1 to VR-10). The builder produces a table of term, standard source (with link) and label, in en
  and de, and a Sol lookup checks it. Against Astra's list, for example: ShapesGraph keeps "shapes
  graph", which is SHACL's own term, instead of "validation rules". Binding becomes "input source",
  after CWL's `source` on a step input.
- **V17 decided: `reasonable` now, NRESE later, swappable.** 28 Oct. `reasonable` (OWL 2 RL, Rust)
  stays DMW's reasoner. The backbone moves to NRESE (OWL-RS's Rust OWL 2 DL reasoner) when it is
  ready. Konclude is not used. The reasoner sits behind one seam, so that a swap is configuration,
  not a rewrite. The same goes for other modules where a standard or new tool may replace them.
- **V14 decided: no release from the app for now.** 28 Oct. Only Johannes releases the process
  ontology. A proper release path comes later; the orchestrator brings him recommendations.
- **M-6 decided: ontology modules that change together live in one project.** 28 Oct. No separate
  projects for FCO and RGO. A run often changes several modules at once, and splitting them across
  projects would stop one change set from adjusting each at its own owner level. They stay separate
  module files and namespaces (M-2) in one project, with each module's creator credited (Daniel for
  FCO and RGO). Interpretation, mine: that project is the RG project. The DMW process ontology stays
  in the DMW project (F73). The orchestrator proposes how inheritance and dependencies stay clear
  inside DMW, with the industry practice for ontology families.
- **V21 check (orchestrator, 28 Oct).** No v2 installation is in production. The only live v2
  instance is the demo on this PC, rebuilt from the seeds. The archived snapshots hold old test
  Threads, which F43 wanted gone. The v1 server and his `%APPDATA%\DMW` (connector settings only)
  are not affected. So the answer is to reseed with 1.0.0. Asked him on 28 Oct whether to keep any
  Threads from his review. The V14 and M-6 proposals are being drafted
  (`.local/ux-review/ontology-release-and-families/proposal.md`).
- **M-6 waits for Daniel (28 Oct).** He will ask Daniel about FCO and RGO on 29 Oct. Until then,
  the one-project assumption (RG) stays provisional.
- **Answers given to the orchestrator directly (28 Oct, night).** [His words](sources/johannes-intent-2026-10-26.md#data-model-page-term-names-r1-m6-4-f83-and-reasonable-28-oct-night)
  - **V23, term-kind labels.**
    - A label from a standard vocabulary uses the standard's label. DMW's own labels fit what people
      expect; writing for historians doesn't mean they can't follow the basics.
    - Hints are subtle, on hover or focus, and behave the same throughout the app: "IT could almost
      follow its own datamodel".
    - ui-shell's "Attributes" and "Individuals" go back to OWL's labels, with hover hints.
  - **V14, R1 decided (b).** Later, a release Workflow in DMW. He alone releases the process ontology.
    Project ontologies need an explicit release permission.
  - **M-6, M6-4 decided (b).** A cycle or a version conflict found while reading ontologies is a bug,
    raised the industry-standard way, as W3C advises. "Nearest pin wins" no longer decides for
    ontologies; how the library looks up items is a separate question.
  - **V17, the `reasonable` pull request: dropped.** `reasonable` is an intermediate OWL 2 RL
    solution until NRESE takes over, with OWL 2 DL later.
  - **Data model page (open, with the F84 pass).** He asked what a check is, whether Instances is the
    ABox, and how this avoids overlapping with the regest viewer on Documents. The regest viewer is
    "fully incorporated from Daniel, the newest version there", for annotations first and then for
    fully ABoxed regests. The orchestrator proposes one ABox owner with two lenses.
- **Overnight delegation (28 Oct, night).** He let the orchestrator take reversible decisions
  overnight where her recommendation is clear: "take decisions where you think you got a good
  recommendation overnight, if they can still be 'reversed'". The design pass's open questions,
  the Data model page ones included, may be decided by her provisionally, and he reviews them in the
  morning. Her record holds what she decided.
  [His words](sources/johannes-intent-2026-10-26.md#overnight-decisions-and-memories-back-to-their-existing-design-28-oct-night)

