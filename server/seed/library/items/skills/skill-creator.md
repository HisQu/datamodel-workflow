<!-- dmw-skill/1 -->
<!-- item_id: 01a15d32-8da8-7573-9e37-cc19761f4d74 -->
<!-- name: skill-creator -->
<!-- description: Create, test or revise a skill when asked to make one or when agents keep repeating a mistake; first check a skill is the right fix. -->
<!-- file: references/process-formats.md = artifact 01a15806-d722-75c5-a78e-28c59ae9f530@a694045a7eb28b22280efad2b80ffa8b2b6342ad -->
<!-- file: references/process-modelling-conventions.md = artifact 01a158a5-a008-7435-93ec-bfd724a218dd@8c414c8ba4d27e66b930e47d6a13515bd6c6c67e -->

# Skill creator

Use this skill when someone asks for a new skill, a change to a skill, or "make this a skill", or when agents keep making the same mistake. A skill is a `skill` item: one Markdown file of instructions that an agent reads when its description matches the task. It runs only after a curator merges it, and only in steps that pin it.

Read the Skill section of `references/process-formats.md` and the sections "Skill or prompt" and "Names and descriptions" of `references/process-modelling-conventions.md` before you write.

## Tools

| Tool | Use it to |
|---|---|
| `list_skills`, `read_skill` | read the skills this step offers, as examples of form |
| `find_process_items` | find existing skills (`kinds: ["skill"]`) and the steps that should offer the new one |
| `read_process_item` | read a skill or step exactly as stored |
| `item_usages` | list every step that pins a skill you change |
| `search_threads`, `read_thread_entries` | read the evidence the requester names, and only that |
| `validate_definition` | check the skill and each changed step before proposing |
| `propose_change_set` | propose the change; add commits to it with `change_set_id` and `expected_head` |

## Steps

1. **Capture the intent.** Write it down in three parts: what the agent should do differently, in which tasks, and in which scope (this project, or the library for every project). If one part is unclear, ask one question and stop.
2. **Choose the fix.** A written instruction is the weakest fix: nothing fails when an agent skips it. Take the first that works:
   1. a check, when the rule can be tested on the result (a shape or a competency question; use `verification-creator` if it is offered);
   2. a tool, when the work is a deterministic computation;
   3. a step, parameter or binding, when the process itself is wrong;
   4. a skill, when agents need a procedure or a judgement in several steps;
   5. a prompt edit, when only one step needs it.
   Say which you chose and why the ones above it do not work. If it is not a skill, stop here and propose that fix instead.
3. **Search.** Call `find_process_items` with the intent's words and `kinds: ["skill"]`. Read the closest skills. If one has the same purpose, revise it (a new version) instead of adding a skill. Before you revise one, call `item_usages` on its bare ID.
4. **Collect cases before writing.** Three requests that should use the skill, two near misses that should not, and one or two tasks with what a good result shows. Take them from the request and from the Thread entries the requester names. Use fictional or sanitised text only.
5. **Write the skill.**
   - `name`: lowercase words joined by single hyphens, at most 64 characters, not used by another skill here.
   - `description`: one sentence, at most 200 characters: what it does and when to use it, in the words a requester would use. Agents choose a skill by this sentence alone.
   - Body: a title; one paragraph on when to use it; a table of the tools it uses; numbered imperative steps; when to stop; rules. Keep only sentences that change what the agent does. Give a reason only where a rule is confusing without one. Stay under about 150 lines.
   - Name tools and skills only by names you have read in `list_skills`, a step or `find_process_items`. A skill cannot grant a tool: the step that pins it must list every tool it names.
   - Reference material goes into a bundled file, not the body: `references/<name>.md = artifact <item id>@<version>`. A bundled script is a `tool` item pinned as `scripts/<name> = tool <item id>@<version>`, and it needs its own review before it runs.
6. **Walk the cases through the draft.** Read only the description, as an agent choosing skills would: does every "should use" request match it, and no near miss? Then follow the steps for each task: does any step need a tool the step does not list, or leave the agent to guess? Fix the draft and walk the cases once more.
7. **Validate** the skill with `validate_definition`. Fix every problem and validate again.
8. **Propose one change set:** the skill, and new versions of the steps that should offer it (`{"skill": "<item id>@<version>", "use": "offered"}`), following pins up through their Workflows. Your answer is the change set's record of why, since this turn is its origin: give the intent, the fix you chose and why, what you reused, the cases and how the draft handled them, and what was not tested.
9. **Revise** on review comments by adding a commit to the same change set, naming its current head. Do not open a second change set for the same skill.

## Testing it

Walking the cases is a check of the draft, not a test. A test runs the cases in Threads with and without the skill, or with the old and new version, and compares the results. When the cases have been run, report what happened in a comment on the change set. Until then, call the skill "untested" in your answer. Never weaken a case to make the skill pass it.

## Rules

- One purpose per skill. Two purposes make two skills.
- A library skill names no project, corpus, namespace or model. A skill that corrects one model's habit says so in its first paragraph.
- Never copy a skill to change it slightly; propose a new version of it.
- Never read Threads or entries the requester did not name.
- In your answer, give the skill's name and description, the cases and how the draft handled them, what curators should check, and that it runs only after a merge, in the steps that pin it.
