# Johannes's intent, 27 Oct 2026: frontend (verbatim)

His words from the frontend companion thread, unedited. The decisions drawn from them are in
[decisions-frontend.md](../decisions-frontend.md) as `F1`, `F2` …. The earlier ones are in
[johannes-intent-2026-10-26-frontend.md](johannes-intent-2026-10-26-frontend.md).

## Back on the updated demo

> ok we are back, so guide me
>
> Is it ok for me to work through the guide at first? What should i know for when i use the app now

## The last project administrator

With a screenshot of RG_test's settings, Members and roles:

> would i be able to revoke admin permissions and therfore remove the last admin here?

## Adding members, publishing, importing RG, and the Data tab (F11)

With a screenshot of "Add someone who has an account":

> this would seem like i need to have a list of people i can choose from tha already have an account or a search at least? Or is that off for privacy reasons, i would udnerstand that.

With a screenshot of the Rules section, "Publish releases to ResearchSpace" ticked and the
reason "i am the main admin i need to be able to publish lol":

> is this an edit that should be done? Or is that amissing deafult for an admin?=
>
> (the research space tickbox ticked)

With a screenshot of Import documents, Local:

> can i connect the RG data through a workflow process step actually of an inbuild workflow? If i am unsure about what excactly to paste here?

> Also one of my decisions seems to not have worked. We still have a 'Data' tab on the top, when i already stated that it is not something i would expect. The Data we create is something that lives in the ontology right? So the ontology view would in my eyes need to contain the sub menu options or sub screens basically intuitive Design, industry standard way of incorporating Daniels Regest viewer. We can make a prototype version of that, but we shouldn't have another data screen, and certainly the export button would also live under the ontology, and also under the project settings

With a screenshot of Import documents, Cloud, `https://github.com/hisqu/rg_data`, corpus "RG",
"Connect and import" greyed out:

> Now when i do that add in, how would it have permissions to pull from github, how is the background set up, should i hit connect and import? And why is it greyed out, for me there is too much technical stuff visible here that migth be useful if i am technically good at that but i migth need just a thread to import and do it with an agent as an alternative if its so complicated, else maybe a Help center article should be in the index of help opages on how to import a corpus.
>
> Also what is the field Corpus New corpus ... for. i don'T havea choice there, for now it seems pointless

## Greying out the last administrator's controls (F12)

On "should the settings page do the same? For the last project administrator, **Remove** and
the other roles would be greyed out, with the hint "Make someone else project administrator
first"":

> Yes i d expect taht

## Help menu, avatars, adding members, publishing, tools, segmentation (F13 to F16)

He repeated his answer to F12:

> Yes i d expect that

With a screenshot of the Cloud import's Advanced section showing the error box "Not found …
If you report this, quote the reference 01a17aab-…":

> Also there is no link, and i am confused about this badge at the bottom, i would have hoped that we can maybe move the write issue link directly under the question mark submenu on the top right, and move the questionmark submenu left of Profile. Have the Profile be an Icon with your avatar that gets random generated upon account creation, and you can change the avatar by uploading a picture up to 2 MB and choosing (like on other apps) the part of the picture to display for the avatar.
> -> the random generated avatar (something with curvy shapes that are a little bit like patterns for github but more with wave functions, similar to what zebratlas has but the resulting patterns a bit more viriaty, can get a bit more fun with it) s based on the seed of your username+id so it becomes unique and is a fallback while the image isn't loaded. And we can use that avatar in threads for showing what messages were made by the user on the right, kinda like other chat services do
> -> it makes especially sense for shared threads.
> -> see that this is not too much of a heavy implementation just some touch ups

On "The usual design (GitHub, GitLab, Linear, Notion) is **one field** … I recommend merging
the two cards into that one field":

> ok then keep it, thats fine! i agree

On "That's an edit you're meant to make, not a missing default. Publishing is off for every
project until a project administrator switches it on":

> Ok but isn't that a setting per user? Maybe i am missing something

On "RG_test has no content yet … RG_test has no import Workflow such as "Ingest text
documents", so it couldn't import anyway":

> Ok so we need to build that first? Or can we have access to the default tool library the DMW offers, i would have hoped there being a default tool the DMW offers with it being delivered out of the box, what is the way to do this. Like i would expect a small tool library out of the box and a shop to get tools from that people can publish tools to. Not sure how we release it properly... What is industry lstandard and would be easy and properly implementation on that?

On "So don't press it. You don't need it for RG … Use RG to explore and texts to try
importing":

> Ok i will try that!

On "The "Corpus: New corpus…" field. You're right, it's pointless while the project has no
corpus":

> Ok but where would i select the workflow step, like how is this menu here connected to choosing the workflow step for importing? I see these 3 schema buttons and a schema window, is that owned here, or part of the import script? It seems ab it confusing to me

On "One question: should the import dialog work like this?":

> did my intent i described above answer those questions or are any open? after next discussion and you notign down my findigns and intent, i ll move to the RG project and try out more to find more stuff in the frontend to get corrected with the next batch taht we ll send

## Import as a Workflow run, a release permission, no Library page, groups (F14 to F18)

> i would actually like to continue on the Import Documents form next time we try this demo in the morning after all stuff is done, so i would like the things being done so far that i can actually do that next time ;) (and give another feedback round if the design is still not up to standards)

On "F14, avatars. Profile becomes your avatar icon":

> Yes and the profiles menu can be opened and closed by clicking on it, check what's industry standard here with a sol subagent and maybe give some inspiration for that for the profile menu over all, it could use a touch up
>
> (i ll review it next time)

On "Who may make a release is per person. Anyone allowed to propose changes may, so
contributors and administrators":

> Would be good to have an extra permission gate for the release gate

On "for text documents and Cloud, drop the box and show "Split by: Segmentation rules
(change)", linking to the item the Workflow reads. Keep the box only for `.jsonl`":

> I would rather have the concrete workflow script displayed, like the tool name displayed and that being linked to the tool on another button so you can inspect how it works, or create a new version with a prepared type of process step for creating tools in the DMW, that would make it feel way more in line of how the DMW is supposed to work
> -> it makes also this submenu overall much leaner and you can just choose the import tool and the connect and import would be a run workflow button starting a thread and just already teaching you that this is a workflow instance getting run and you can review it afterwards. It makes it so much more consistant

On "Open: whether the agent-led import comes now or later, and point 1, which depends on
your question about tools":

> Hope thats cleared up now :)
> Else ask and elaborate pending questions once more

On "A Library page lists this installation's library projects and their releases. Anyone can
pin one, and a team publishes by making its project a library":

> I would like not more pages, we have so many pages. The Documents page needs to have some sort of way to distinguish between libraries.

> Are we clear here so i can move tothe RG project to test further, are my decisiosn recorded and intent also kept verbatim where it needs to be clear?

With a screenshot of RG's Members and roles (Cora, project administrator, every kind of item;
Hanna, contributor, Skill and Tool):

> Fodun one more thing, it would be nice to have groups: Like permission groups users can fall into that can be set up so you don'T have to individually assign perms for everysingle user

## Four pages, several corpora, tools in chats and prompts, memories (F19 to F21)

With a screenshot of the Memories page:

> I like that there is a memories section, but i don'T think it fits the pages, like it does not belong to the pages. Same for Reviews. Reviews sit in threads, and they are build in with their view right? I am not sure why they are a separate page. We only really have the Documents, Threads, Workflows and Ontology view where Ontolgoy could just be Datamodel page that makes it more of a fitting name for other projects maybe
>
> The other sub pages all fall udner specific fucntionalities that need to be built into the other pages as well

On "what did you mean by "the Documents page needs some way to distinguish between
libraries"? I see two readings":

> I thought libraries were corpora, i ment distinguishing between multiple corpora loaded if thats a feature, so that in asearch you can search in the context of a specific one for example or have some corpora deselected for the sidebar for preview and fetching
>
> libraries as in tool libraries are thigns that i would attribute with workflows and threads, so in threads and prompts we need to be able to isnert them via some sort of `@Toolname` comment, and have then a preview with selectable tools based on the letters we already have written down, jsut liek other tools do it, industry standard (or we can write it out with like {{Toolname:propertya:propertyb:propertyc}} or somethign liek that, so for tool calls you might have to then add parameters like a function call right, so the properties give you that possibility, and i mean i am no expert here, but it shoudl just use exactly what is used to pass those to the parser that sits behind the prompt. Can you explain how that system works at the moment, i would assume we used some sort of industry standard system for tool calls and skill invokes in chats. For me these are kinda one and the same thing, where skills are just a special case of one type of tool: A macro for inserting markdown text with some parameters
>
> In the end we are not ourselves the model provider so there must be  system in palce that works with the existing models and a proper MCP server i suppsoe. Maybe explai nthat next. Becaue it might give us some better direction how to remove the useless Memory page and have a proper etup for things, because memories are also just skills really of a certain kind if i am not misaken?

## Profile menu A, the split view, reviews and memories as Workflows, search, tool parameters (F14, F19 to F23)

On option A for the profile menu:

> Yes i agree with A

With a screenshot of the split view, where the right pane has a second section bar:

> I think the design for the two page view is inconsistent, i would like the threadbar to just stay on top, then though transform to two highlighted ones, its obvious which one is on which side, and the arrows button still works here to switch them, so that should be fine. Clicking on the threads bar then switches out the one where you were last active in, so that needs to be kinda a state i guess. If that's not intuitive maybe it could instead be you click a new thread and then it highlights the active ones blue and you click the one to replace that makes it also clear that you can do that without knowing another state of where you were active last.
> -> decide on one design that you think makes more sense here

On "Reviews today: it's more than the review inside a Thread … That's why it got its own
page, like GitHub's "Pull requests" tab":

> Yes threads are the inbox of what's waiting for you, and they get a 'sub inbox' of reviews that are needed for this review step. The step lives in the workflow anyways and is in the thread, so we can migrate that whole review preview to the thread. After all, a thread is a continuation of collapsible subpages of workflow steps right?

On "Memories today: these are notes and exact Thread passages that people and agents kept":

> Yes that makes sense, however i think we decided on this prior to Lords command which has shown us for the actual workflow its better to have a constant design. I would treat this as one type of process workflow that adds a memory, and can be attached to any step, any thread anywhere and be triggered by a memories skill, which both should be presupplied with the DMW. Then memories can be reviewed in a memory edit process where you have a thread and a process step for that. I think adding that vocabulary for those inherently needed processes in the DMW and making that part of the skills that come with the DMW uses the DMW methodology at its core and makes it more consistent with the design. Is it clear how i mean it? Else ask me again for details

On "F20, several corpora: … You want to search within one corpus, and to switch corpora off":

> I would rather have the ability to search through all corpora at once, or a selection of these, so this must live in the search tool, which i know was designed after the awesome committed search tool from the DMW branch that simeon seidel is doing (thout on github i think)
> -> and that search tool also has the vector search addition right? I ll check on it soon, but ye we have so many things discussed i couldn't move further in the UI yet.

On "None of them asks you to type parameters; the model fills them in. A tool that should run
with fixed inputs and no model in between is what a Workflow's tool step is for":

> Well but we might have thread steps that are simply only tool calls right, like fixed by the user symbolically full control, there we need the ability to have parametrization, those are not what the MCP server has but actual scrips and tools we created directly. And we can also pass tools to the agent. So we need to make a differentiation between a prompt and a tool, and if the tool call we pass to an agent has fixed params by the user or is defined by the agent how to use

On "Reviews become an inbox icon in the top bar … Each review then opens where its change
came from":

> I am unsure, if tthat conflicts with them being part of a workflow, so being living in a thread

On "Memories become a tab in the Threads sidebar … In the chat box, `@` would then suggest
memories, skills, tools and documents alongside people":

> How owuld that look like and does that conflict with the intent i just stated above?

## The active pane stands out (F22)

On "F22, split view. I decided on the pane you last used … The pane you're working in gets a
clear outline, and its section is fully highlighted in the bar":

> Ok maybe it would be nice if the actie pane then is also highlighted like a bit more than the other one there so its clear which one is the active one

He clarified:

> nono i mean the tab bar, not sure if outline is enough
