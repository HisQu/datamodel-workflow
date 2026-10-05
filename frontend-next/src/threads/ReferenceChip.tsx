import type { InternalLinkEvent } from "../ui/internalLink";
import type { Reference } from "./threadTypes";
import AppButton from "../ui/AppButton";
import { internalLinkProps } from "../ui/internalLink";

export default function ReferenceChip({ reference, onOpen }: {
  reference: Reference; onOpen: (reference: Reference, event?: InternalLinkEvent) => void;
}) {
  const document = "document_id" in reference;
  const label = document
    ? `${reference.document_id} · ${reference.revision}`
    : `${reference.kind} · ${reference.origin?.stage_id ?? reference.producer_id} · ${reference.sha256.slice(0, 10)}`;
  return <details className="thread-reference">
    <summary>{label}</summary>
    <dl>
      {document ? <><dt>Source revision</dt><dd>{reference.revision}</dd><dt>Text hash</dt><dd>{reference.text_sha256}</dd></>
        : <><dt>Result hash</dt><dd>{reference.sha256}</dd>{reference.origin && <><dt>Producing thread</dt><dd>{reference.origin.thread_id}</dd><dt>Run</dt><dd>{reference.origin.attempt_id}</dd><dt>Checkpoint</dt><dd>{reference.origin.item_id}</dd></>}</>}
    </dl>
    <AppButton size="xs" {...internalLinkProps(onOpen, reference)}>Open exact version</AppButton>
  </details>;
}
