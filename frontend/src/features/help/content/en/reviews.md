# Reviews

Changes to the corpora, to process schemas or to data models that come out of a step in a
Run are not applied to the project directly; they are collected in the Run.
At the end of a Run that wants to change the project, a review takes place, which then
approves or rejects the changes.
The review appears like any other step in the **Runs** menu.

Changes that are carried out create a new version of the corpora or of the data models,
instead of overwriting the old version.

## Read a review {#read}

The **Summary** holds the most important details.

- **The outline** lists the review's sections: the review overview, then each changed item
  or term. Filter it by **Needs me**, **Open**, **Uncertain** or **Possible duplicates**.
  **Uncertain** lists the changes that are not marked as reviewed together with others: each is marked on its own.
- **The middle** shows the selected section: what changes, field by field, before and
  after.
- **The context** says who decides and holds the discussion.

## Checks and conflicts {#checks}

DMW checks every change that comes up within a Run at once. If a step's result leads to
obvious conflicts, you hear about it right away.

**Conflicts** lists what other items rely on and what this change touches: *Conflict* (it
relies on something that is gone or now contradicts it), *Needs inspection* (something it
relies on changed its meaning) or *Info* (nothing to do).

What a finding means for merging:

- **Blocks the merge:** a data model that contradicts itself, a shapes violation this change
  brings in (one the version before it did not have), and test data that held before and fails
  now. No acknowledgement merges these: send the change back so it is revised.
- **Needs an acknowledgement:** other failed checks (such as violations that were there
  before), checks that could not run or have not run yet, a conflict check that has not run
  yet, open conflicts, a changed competency question that no check tests, and open possible
  duplicates. Whoever merges confirms having seen them and gives a reason why merging is
  right; DMW records it.
- **Info:** nothing to do.

## Possible duplicates {#duplicates}

When a change set adds a term that resembles an existing one, DMW marks it as a possible
duplicate, compares the two field by field and suggests a choice:

1. **Keep new:** they are different things.
2. **Merge into** the existing term: the change set uses that one everywhere. For each field
   where they differ, choose **Add**, **Replace** or **Skip**.
3. **Drop new:** the new term is not needed.
4. **Not a duplicate…** records that the match was wrong.

**Apply** makes the change as a new version of the change set; the original proposal stays
readable.

## Decide {#decide}

Mark each section **Reviewed** or **Needs change**, or comment. **Next unresolved** jumps to
the next open section. Then:

- **Approve**, then **Merge this version**. Every changed item needs the approval of one of
  its curators. If findings still need an acknowledgement, say why you merge anyway. You can
  add a change note and a version label. The merged change set becomes a fixed version.
- **Send back**, with a note: whoever proposed it can resubmit.
- **Scrap**, if it is not needed.

DMW records for every change who merged it, when and why.

## Who may merge {#who}

**Curators** approve changes of the kinds they curate and merge them. The project's rules say
whether someone may merge their own change; see [Project settings](/help/project-settings#rules).
