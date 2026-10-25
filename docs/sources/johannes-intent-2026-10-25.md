# Johannes's statement on 2026-10-25: organise on the shared backbone

**Source ID:** SRC-JOHANNES-2026-10-25. **Date:** 2026-10-25.
**Context:** first message in the repository chat after the PC restart. It refers to that day's work in the
OWL-RS orchestrator's thread: Lords Command, the architecture manifest, the bench catalogue and fleet. DMW's answer
is [requirements-agent-backbone.md](../requirements-agent-backbone.md).
**Status:** Johannes's own words, recorded verbatim. Not edited, not interpreted.

## Verbatim

> hello back ;)
>
> You can check the recent (todays) messages in the OWL-RS Opus Thread, i think we should also organize the
> codebase, make sure we also build on the backbone of what the team there builds for the agent orchestration and
> process layers. That will help them make the correct splits for ownership, if you state youre requirmenets
> clearly, and it will help us goign forward and delivering maintainable future scalable code

## Later the same morning (answers to the structure report's owner questions 2 and 6)

> > **`content/__init__.py`, one public module with 906 lines and 406 names.** I recommend a few named public
> > sub-modules, such as `dmw.content.corpus` and `dmw.content.process`, with the boundary contract changed to
> > match. It would go through an open question first.
>
> Yes makes sense!
>
> > **The batch plan's fingerprint.** It uses DMW's own ad-hoc JSON form, and the fingerprints are stored. I
> > recommend switching to the standard canonical JSON form (RFC 8785) with a plan format version. That would
> > happen after the batch MVP rows are signed off, since stored fingerprints would change.
>
> I would like to standardize my json form where we have internal last layer brackets not split over 3 lines, its
> much easier to read. We want jsons that are readable. maybe we can make that even better overall. Cna you check
> whats in palce and report back to me what the best way for this to accomplish that goal is?

## Answer to Q-133 and the brief for the organisation phase

> yes go ahead on that, make sure its enforced project wide, and you can also continue on the actual app once the
> other thigns are set up and the codebase is taken care of. I want to be able to use the codebase myself, and have
> it organized in a way that i am confident i can present it to my collegues and work with them further on it, for
> that semantics play a big role for human readability of the code, thigns being actually named properly
>
> Just overall give me a report before continuing nad then continue when you find the status has been reached tht i
> am satisfied to the standards you readfrom the OWL-RS chat previously

## Answers to the intermediate update (afternoon)

> we should work towards also pushing the changes where applicable, making sure no coatuhorship claims by AI and
> proerly checked git ignores for thigns that aren't supposed to be pushed and getting the project over the line,
> please continue!
>
> For the points you raised for my input:
> > **Item-file migration to the readable layout:** do it now, while v2 has only seed and test data. It changes every
> > item's version once.
>
> Yes i agree
>
> > **A glossary pass with me, about 30 minutes:** after that, P3's contract renames (error codes, wire field names,
> > RG words in generic schemas) can be decided in one go.
>
> sounds good
>
> > **The checkout for multi-agent phases:** allow one worktree per active package, deleted when it merges. That's
> > not OWL-RS's 174, and `just check-local` would flag any left over. The alternative is keeping one checkout plus
> > the shared commit tool.
>
> you are ofc allowed to do project adjsutments for the DMW where it fits to the internal setup of rules and raise
> problems with the setup that come up here that overgeneralized issues on the OWL-RS side with its orchestrator
>
> > **The new AGENTS.md diff from P5** (+86/−47): a quick look before I commit it. It's in
> > `.local/relay2/p5/AGENTS-2026-10-25.diff`.
>
> Explain to me the implications, and differences before i approve it please, so elaborate
>
> > One-time approvals
>
> yes please all approved! not sure what emedding-eval is, is that the embedding models, i haven't seen the outcome
> of that, pelase elaborate
> > confirm that `safe-commit.sh` merges into Harness's commit tool.
>
> also this elaborate what that means and its implications, where its coming from, why is that a question
>
> > let the server run reviewed source converters (ADR-0015 amendment): I recommend yes;
>
> what does that mean, we should have our own reviewed source covnertes but sure we can also run reviewed ones, that
> is the whole point of the tool stuff. And for the server we only allow people we trust to actually build the
> accoutn there and have tooling there, so make sure security is still guarded
>
> > Q-131, the per-app pseudonym: I recommend accepting it.
>
> I need some elaboration on this
>
> > **The Claude login on this PC has expired.** Live Claude checks can't run until you log in again under DMW's
> > dedicated profile. That's step 6 in `docs/demo/2026-10-21/khaleesi-setup.md`, `claude auth login` with
> > `CLAUDE_CONFIG_DIR` set. You can do that when you're back at this PC; nothing else blocks.
>
> What can i do here from khaleesi?

## Answers to the explanations (late afternoon)

> > **One change I'd make on top, under your permission:** "One checkout" becomes "one checkout by default; in
> > multi-agent phases, one worktree per active package under `.local/wt/<package>`, with an owner file, removed when
> > merged". If you're fine with that, I commit the diff with this change.
>
> Soudns good let's do it!
>
> > and containers run with `--rm`, a label and limits.
>
> This however sounds dangerous is it specific enough to not accidentally kill things that we still need, so maybe
> we should tie it to scopes? And to elevate decisions if unsure? And nothing sounds too absolute, like i would
> expect results, documentation, reuseable scripts, if we need them and it is foreseeable to keep some of that stuff,
> but nothing thats temporary behind ofc
>
> > embedding-eval (6.6 GB)
>
> But did they not compare on full corpus search for semantics based on the thigns we had in the embedding repo
> prior, wasn'T that the point? If no resutls are there then its useless i thought there might be something. Can you
> review what came out of that and clarify where we stand on that, whats the status, what ewere my decisions, what
> might have slipped through the cracks (might be good to check up on old chat histroy too)
>
> > ## safe-commit.sh and Harness's commit tool
>
> Yes merge make sure to merge the way the merge works is lead by the OWL-RS team who put a lot of thought into it,
> and you just state the requirements and adapt their solution
>
> > Today, tools only run on a person's PC through their connector. [...] It's written up as `ADR-0015` Amendment 1,
> > accepted in principle, with six guards built provisionally: [...]
>
> Ok yses approved includign the pseudonym, get creative with it if you like
>
> > ## The Claude login, from Khaleesi [...]
>
> I don'T understand why we are not logged in, i thought i connected there with two accounts already, maybe i am
> missing something.
> I will do it later remind me at 20:00 if nits a blocker still

## Evening: rehearsal, open questions Q-136 to Q-139, videos

> do the rehearsal please
> -> also clean up old data stuff that looks ugly here, that was for test purposes, we should see that purely test
> purposes data that was for your tests, not for my tests for the demo, can be reviewed and if unecessary deleted
> actually, maybe make sure othave like a separate instance for that too so that it does not screw the live dat later

> > **Q-136: long actions on a full corpus update (impact report, merge, carry-forward).** [...]
>
> Can you explain what you mean by merges take long? We had some asynchronous processing with progress bars, which
> was kinda mockup style in the old DMW v1 so to speak, do you mean something like that? A git merge taking long
> would be not new but merges are maybe a few minutes. Important is that states of workflows across the whole
> pipeline can be stored, in progress for for example a human wanting to pick up a thread. While a thread is active,
> like an action is performed, input stays tale unless it can be interrupted, so it kinda just waits its turn, right?
> What is to be decided here, what is new.
>
> > Q-137: corrected values on ResearchSpace pages. This one is visible in the demo.
>
> i believe (a) is the best solution, however it depends on the datamodel right? What is the implications here
> -> so provenance data needs to be possible to access but shouldn't be completely hidden, but i don'T think
> research space is the right platform, w should be able to show that in our own DMW and that is fine, the
> provenance data of the newest fact might be showable anyways in ResearchSpace right?
>
> > Q-138: who reviewed the tools that come with a seed?
>
> Can you explain what you meen by seed, like random seed? [...]
>
> > Q-139: a source connection created after seeding says "imported none".
>
> [...] i think (3) is highly recommended if we want to be honest, we need to know where thigns are comign from, but
> i am not sure if commit recordance is the right term, how does this work?
>
> Also when we are all done up can you maybe create Videos for all the MVPs MVP1 to MVP 3 using the best subagents
> that you can master for it, like adding subtitles, and showing the workflow in action, show it with real
> connectors and actual questions that people could answer, go through all the steps, and settings explainign each
> one. [...] As the demo is probably tmr afternoon i ll have enough time to review the videos, try all myself and be
> ready for show time ;)

> Review the videos also against my intent and make sure they are done right, else correct where necessary! or
> watch the agents as they are doign the recordign so you can give directions if they need to redo a take or two

> Can you explain what actual diffs where there that it had that many items changed and merged, i don't think we
> are doing changes on 72k documents all the time no? Which exact production user story step was that
>
> If the review is not part of a thread or workflow, that sounds like a big yikes to me. Review is simply a process
> step in my eyes we need to treat any actions that interact with the datamodel as process steps no? How would you
> handle this or how is it done now?
>
> Is that hard to do, how much does it change?
>
> Merge runs on the server but is a depending item of the process step so i assume the thread still gets updates on
> that as it sounds like one type of skill enacted tool call type of deal, so on that lense there should be a good
> solution. So we can probably engineer that properly
>
> For q137 i give the go ahead, build it tonight (a) :)
>
> Thanks for the clarification on seed, so it could also be the geschäftsbericht cataloge and some fibo domain
> ontology backbone
> + Some basic tooling
>
> Why are reviewers names missing, i would guess there is a leak/incompletion in the surrounding metadata and
> datamodel, i think that needs a fix :)
>
> As far as i am concerned a seed is a snapshot like a savepoint from a current state in the DMW so the data is owned
> by the one who pressed save and therfore if it is loaded again it also is loaded by that owner and the state is
> preserved, does that make sense? I don't see how the personal data crossing instances is an issue here as the
> personal instances are managed by this admin who pressed save so its fine to have the personal data be saved and
> loaded too and user accounts be restored etc. So is that an issue, whats missing on that front?
>
> And on the old test data i just had a hunch that maybe the seeds wouldn't be clean which now i realoze you musg
> have created spotless

> I consent to all the tool creations during rehearsal and video creation :)
> Make sure to clean up that data thats created during the video or do it on another instance that was what i ment
> earlier to keep the seed data clean

## Night: savepoints and seeds (ADR-0027), process steps (ADR-0026)

> > Password hashes and sign-in secrets. [...] Where a savepoint loads. [...]
>
> Yes both trivialy yes:
> 1. Encryption would be a given true, the DMW would need like authentificated by email user to be able to
> deencrypt it again
> 2. That also solves the matching
>
> I am unsure if there is any obstacles with this :/
>
> Can we try before the actual video recording to get these all done up?

> > **Where the key lives.** [...]
>
> i choose the passphrase for savepoints, that gets kinda like a bundled key with a keychain
> -> not sure if there is any way to send that to the e-mail without sending it as clear text, somethign the DMW
> itself can decrypt any time but not be useful otherwise?
>
> > **One consistent moment.** [...]
>
> Ye that soudns harder, what would be the right approach here?
>
> > **Connectors.** [...] **Instance secrets** [...] **A newer DMW version** [...] **Deletion requests.** [...]
>
> You got me, it sounds hard, we should just do the 'simpler version' for the seeds for now, but make sure that they
> are already built towards the savepoint format and we answer the hard questions after tmr demo. For now we only
> use the software internally so it should be safe to make the seeding robust that way to use those mechnaisms where
> applicable, and maybe if you come up with good industry standard solutions that aren't hard to implement, feel
> free to already go ahead.
>
> And good call on starting the process steps work, you can also review if we missed anything else that might not
> have been built in the intent of how the overall tool and workflow design is supposed to work, and how the DMW
> itself is ment to be used, consistantly, elevate those findigns if you find any other alarming obstacles we migth
> better get done b4 the demo ;)
