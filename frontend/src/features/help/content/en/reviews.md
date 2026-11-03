# Reviews

Nothing an agent or a colleague does changes the project directly. Changes are collected in
a **change set**, and a review step in a Run decides on it. Only a merge makes it a new
version.

## Why everything is a proposal {#proposals}

Change sets come from Runs: the agent's annotations, a new label, a change to the data
model, a new process schema. Editing an item yourself opens a small Run too, whose last step
is the review. Things that belong together, such as a new class and the label that points to
it, are merged together or not at all.

## Where reviews wait {#inbox}

Reviews live in Runs. In **Runs**, the group **Waiting for you** holds the review
steps you can answer. A Run shows its own waiting reviews at the top. An older link to a
review opens its Run at the review step.

## Read a review {#read}

At the top, a summary says what needs attention. Below are three columns:

- **The outline** lists the sections to review: the review overview, then each changed item
  or term. Filter it by **Needs me**, **Open** or **Possible duplicates**.
- **The middle** shows the selected section: what changes, field by field, before and after.
- **The context** says who decides and holds the discussion.

To see the source beside the review, open it as a [second page](/help/projects#split-view).

## Checks and conflicts {#checks}

DMW checks every change set at once: whether the data fits the shapes, whether each
competency question still gets the answers it expects, whether the data model contradicts
itself, and whether a class can have no members.

**Conflicts** lists what other items rely on that this change touches: *conflict* (it relies
on something that is gone or now contradicts it), *needs inspection* (something it relies on
changed its meaning) or *info* (no action).

What a finding means for the merge:

- **Blocks the merge:** a data model that contradicts itself, a shapes violation this change
  brings in (one the version before it did not have), and test data that held before and fails
  now. No acknowledgement merges these: send the change back so it is revised.
- **Needs an acknowledgement:** other failing checks (such as violations that were there
  before), checks that could not run or have not run yet, a conflict check that has not run,
  open conflicts, a changed competency question that no check tests, and open possible
  duplicates. Whoever merges ticks that they have seen them and says why merging is right;
  DMW records it.
- **Info:** nothing to do.

## Possible duplicates {#duplicates}

When a change set adds a term that looks like an existing one, DMW marks it as a possible
duplicate, compares the two field by field and suggests a choice:

1. **Keep new:** they are different things.
2. **Merge into** the existing term: the change set uses it everywhere instead. For each
   field where they differ, choose **Add**, **Replace** or **Skip**.
3. **Drop new:** the new term is not needed.

**Apply** makes the change as a new version of the change set, so the original proposal
stays readable. **Not a duplicate…** records that the match was wrong.

## Decide {#decide}

Mark each section **Reviewed** or **Needs change**, or comment. **Next unresolved** jumps to
the next open section. Then:

- **Approve**, then **Merge this version**. Every changed item needs the approval of one of
  its curators. If findings still need an acknowledgement, say why you merge anyway. You can
  add a release note and a version label. The merged change set becomes a fixed version.
- **Send back**, with a note: the proposer can resubmit.
- **Scrap**, if it is not needed.

Each decision records who decided, when and why.

## Who may merge {#who}

**Curators** approve and merge change sets of the kinds they curate. The project's rules say
whether someone may merge their own change; see [project settings](/help/project-settings#rules).
