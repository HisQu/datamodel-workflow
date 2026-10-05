import { useRef, useState } from "react";
import { ApiError } from "../api/client";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import { useBranchRegistration, useProjectBranchPermissions, useProjectBranches, type ProjectBranch } from "./useProjectBranches";

type Mode = "create" | "import";

export default function ProjectBranchPicker({ projectId, accountId, selectedBranch, onSelect }: {
  projectId: string; accountId: string; selectedBranch: string | null;
  onSelect: (branchId: string) => void;
}) {
  const query = useProjectBranches(projectId, accountId);
  const permissions = useProjectBranchPermissions(projectId, accountId);
  const canRegister = permissions.data?.granted_permissions?.includes("ontology.publish") ?? false;
  const branches = query.data?.pages.flat() ?? [];
  const selected = branches.find(branch => branch.branch_id === selectedBranch);
  return <section aria-label="Project branches">
    <label className={FORM_LABEL_CLASS}>Publication branch
      <select className={FORM_SELECT_CLASS} value={selectedBranch ?? ""} onChange={event => { if (event.target.value) onSelect(event.target.value); }} disabled={query.isPending || !!query.error}>
        <option value="">Select a registered branch</option>
        {selectedBranch && !selected && <option value={selectedBranch}>{selectedBranch} (not in loaded catalogue)</option>}
        {branches.map(branch => <option key={branch.branch_id} value={branch.branch_id}>{branch.name} · {branch.branch_id}</option>)}
      </select>
    </label>
    {query.isPending && <p>Loading project branches…</p>}
    {query.error && <p role="alert">{query.error.message}</p>}
    {permissions.error && <p role="alert">{permissions.error.message}</p>}
    <details><summary>Manage branches</summary>
      <p>Selecting a publication destination keeps existing source and result references unchanged.</p>
      {selected && <BranchDetails branch={selected} />}
      <AppButton onClick={() => void query.refetch()} disabled={query.isFetching}>Refresh branches</AppButton>
      {query.hasNextPage && <AppButton onClick={() => void query.fetchNextPage()} disabled={query.isFetching}>Load more branches</AppButton>}
      {canRegister && <BranchRegistrationForm key={`${accountId}:${projectId}`} projectId={projectId} accountId={accountId} branches={branches} onSelect={onSelect} />}
    </details>
  </section>;
}

function BranchDetails({ branch }: { branch: ProjectBranch }) {
  return <dl>
    <dt>Status</dt><dd>{branch.status}</dd>
    <dt>Current Git head</dt><dd><code>{branch.head_sha ?? "Git branch is unavailable"}</code></dd>
    <dt>Registered head</dt><dd><code>{branch.registered_head_sha}</code></dd>
    {branch.latest_release && <><dt>Latest publication</dt><dd>{branch.latest_release.version} · {branch.latest_release.tag} · <code>{branch.latest_release.commit_sha}</code></dd></>}
  </dl>;
}

function BranchRegistrationForm({ projectId, accountId, branches, onSelect }: {
  projectId: string; accountId: string; branches: ProjectBranch[]; onSelect: (branchId: string) => void;
}) {
  const [mode, setMode] = useState<Mode | null>(null);
  return <>
    {!mode && <><AppButton onClick={() => setMode("create")}>Create branch</AppButton>
      <AppButton onClick={() => setMode("import")}>Register existing Git branch</AppButton></>}
    {mode && <RegistrationFields key={mode} projectId={projectId} accountId={accountId} branches={branches} mode={mode} onSelect={onSelect} onClose={() => setMode(null)} />}
  </>;
}

function RegistrationFields({ projectId, accountId, branches, mode, onSelect, onClose }: {
  projectId: string; accountId: string; branches: ProjectBranch[]; mode: Mode;
  onSelect: (branchId: string) => void; onClose: () => void;
}) {
  const [branchId, setBranchId] = useState("");
  const [name, setName] = useState("");
  const [baseBranch, setBaseBranch] = useState("");
  const [expectedHead, setExpectedHead] = useState("");
  const operation = useRef<{ identity: string; id: string } | null>(null);
  const { create, register } = useBranchRegistration(projectId, accountId);
  const mutation = mode === "create" ? create : register;
  const receipt = mutation.data;
  const ready = !!branchId.trim() && !!name.trim() && /^[0-9a-f]{40}$/.test(expectedHead)
    && (mode === "import" || (!!baseBranch && baseBranch !== branchId.trim()));
  function captureBase(value: string) {
    setBaseBranch(value);
    setExpectedHead(branches.find(branch => branch.branch_id === value)?.head_sha ?? "");
  }
  function submit() {
    const details = { branch_id: branchId.trim(), name: name.trim() };
    const identity = JSON.stringify({ mode, ...details, baseBranch, expectedHead });
    if (operation.current?.identity !== identity) operation.current = { identity, id: `branch_${crypto.randomUUID().replace(/-/g, "")}` };
    const operation_id = operation.current.id;
    if (mode === "create") create.mutate({ ...details, base_branch: baseBranch, expected_base_head_sha: expectedHead, operation_id });
    else register.mutate({ ...details, expected_head_sha: expectedHead, operation_id });
  }
  return <form aria-label={mode === "create" ? "Create project branch" : "Register existing branch"} onSubmit={event => { event.preventDefault(); if (ready && !mutation.isPending) submit(); }}>
    <h3>{mode === "create" ? "Create a new Git branch" : "Register an existing Git branch"}</h3>
    <p>{mode === "create" ? "Create a branch at the exact selected base head and register it for this project." : "Register a branch that already exists in the configured publication repository. Enter its exact current Git head."}</p>
    <fieldset disabled={mutation.isPending || !!mutation.data}>
      <label className={FORM_LABEL_CLASS}>Branch ID<input className={FORM_CONTROL_CLASS} value={branchId} maxLength={200} required onChange={event => setBranchId(event.target.value)} /></label>
      <label className={FORM_LABEL_CLASS}>Display name<input className={FORM_CONTROL_CLASS} value={name} maxLength={200} required onChange={event => setName(event.target.value)} /></label>
      {mode === "create" && <label className={FORM_LABEL_CLASS}>Base branch<select className={FORM_SELECT_CLASS} value={baseBranch} required onChange={event => captureBase(event.target.value)}>
        <option value="">Choose a base branch</option>
        {branches.map(branch => <option key={branch.branch_id} value={branch.branch_id} disabled={!branch.head_sha || branch.branch_id === branchId.trim()}>{branch.name} · {branch.branch_id}</option>)}
      </select></label>}
      <label className={FORM_LABEL_CLASS}>{mode === "create" ? "Expected base head" : "Expected Git head"}<input className={FORM_CONTROL_CLASS} value={expectedHead} readOnly={mode === "create"} required pattern="[0-9a-f]{40}" maxLength={40} onChange={event => setExpectedHead(event.target.value.trim())} /></label>
      {mode === "create" && <AppButton disabled={!baseBranch} onClick={() => captureBase(baseBranch)}>Use refreshed base head</AppButton>}
      <AppButton type="submit" variant="primary" disabled={!ready}>{mutation.isPending ? "Registering…" : mode === "create" ? "Create and register" : "Register branch"}</AppButton>
    </fieldset>
    {mutation.error && <p role="alert">{mutation.error instanceof ApiError && mutation.error.status === 409 ? "Branch registration conflict: " : ""}{mutation.error.message}{mutation.error instanceof ApiError && mutation.error.code ? ` (${mutation.error.code})` : ""}</p>}
    {mutation.error instanceof ApiError && mutation.error.status === 409 && <p>Refresh the branch catalogue and verify the expected Git head before submitting again.</p>}
    {receipt && <><p>Registered {receipt.name} ({receipt.branch_id}) at <code>{receipt.registered_head_sha}</code>.</p><AppButton onClick={() => onSelect(receipt.branch_id)}>Select registered branch</AppButton></>}
    <AppButton onClick={onClose} disabled={mutation.isPending}>Close</AppButton>
  </form>;
}
