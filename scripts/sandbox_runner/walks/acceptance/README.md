# The MVP's three acceptance runs (Q-141)

Johannes decided on 1 Nov (Q-141, "yes we already agreed on 3") that three end-to-end runs prove
the MVP, one for each acceptance criterion he set on 20 Oct. UC-1 to UC-10 run beside them as a
non-blocking regression list. Each run has two halves:

- **The WP8b test**, `server/tests/e2e/test_acceptance_script.py`. It runs the build plan's
  acceptance script (`docs/components/processes-build-plan.md#acceptance-script`) over the API,
  with the fake connector standing in for the PC and the LLM. Every merge gate runs it in the
  server suite's rest shard. A builder's gate runs it when `server/seed/processes/` changes.
- **A walk.** The walk does the people's part in the browser, on the staged world
  `tests.e2e.acceptance_world`. That world holds what the fake connector did through the
  script's own steps.

| Run | Criterion | Walk | What a person does in it |
|---|---|---|---|
| A | The whole v1 development workflow is modelled as processes | `run-a-v1-workflow.json` | Sees the Workflows and the modelling Workflow's steps, tool and skill. Merges the guideline the tool proposed. Starts a Run. Hands Konrad the host role, which asks him to pair his PC, and a fork, which he takes. |
| B | The SHACL and consistency layers work | `run-b-checks.json` | Sees the first model change blocked by its consistency and shapes checks, with its triple diff. Merges the corrected one. Sees the new class in the data model. |
| C | You can talk with the LLM about the processes, and the processes are data that can be changed | `run-c-change-process.json` | Sees the request, the agent's answer and its process change. Merges it. Sees the annotate step's new prompt. Forks the Run onto the new version, whose plan reruns annotate. Saves the Run as a Workflow. |

No connector runs during a walk, so a fork's turn never runs there; a fork's next step waits
for its host (T-10). Taking over the host role runs the Run's agent on the new host's PC, so
in a walk it stops at "pair your PC"; the real-agent Run A pairs Konrad's PC too and completes
it. That the rerun annotate turn uses the new prompt version is shown by the WP8b test (Run C)
and, in the browser, only by the real-agent variant.

## Run them

All three walks share one seed, so they run as one fleet job, in this order:

```sh
just sandbox walk scripts/sandbox_runner/walks/acceptance/run-a-v1-workflow.json scripts/sandbox_runner/walks/acceptance/run-b-checks.json scripts/sandbox_runner/walks/acceptance/run-c-change-process.json
just gate --tests tests/e2e/test_acceptance_script.py   # the WP8b test alone
```

The same seed also holds an extraction Run waiting for its review (spec row E2).
`../seeded-extraction.json` confirms its statements and accepts them into the knowledge data;
add it to the same command.

A walk that stops at an action is a finding. Never mark the action `optional` to get past it.

## The real-agent variants

`real-agent-run-a.json` and `real-agent-run-c.json` are Runs A and C with a real agent: Codex
on the LLM it offers as its default, on the fleet account's own sign-in, through DMW's connector on Ada's PC, and in
Run A on Konrad's too, who takes over the host role. They run as one fleet job pinned to the host
where that sign-in lives (`connectors` in the walk, `--on`; scripts/sandbox_runner/README.md, "A
walk with a real agent"), Run A first, since Run C goes on in the Run that Run A started:

```sh
just sandbox walk scripts/sandbox_runner/walks/acceptance/real-agent-run-a.json scripts/sandbox_runner/walks/acceptance/real-agent-run-c.json --on <host>
```

The agent's turns are waited for with `until`, which approves each tool version on Ada's PC as
its approval shows. In Run C the Run's agent answers the request with memory tools only; the
process change comes from the Workflow's on-request step "Talk to the process assistant", run
from its row, as in the WP8b test. The guideline Run's end ("Workflow completed.") and the tool
approval were seen in a real run (dmw-sandbox-real-agent-run-a-and-1-de8b5f65-58a9); the start
form's entry search, the other texts `until` waits for, the assistant step's row, the link to the
agent's change set (its title should name offices) and Konrad's take-over were not yet.
