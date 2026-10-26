import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ToolCallPayload } from "../../../api/threads/liveMessages";
import { readableJsonText } from "../../../shared/formatting/readableJson";
import CopyReference from "../../../ui/content/CopyReference";
import { toolCallProblemDetail } from "./toolCallLines";
import { toolCallLinks } from "./toolCallLinks";
import Chip from "../../../ui/feedback/Chip";
import { chipClassName } from "../../../ui/styles/chipStyles";
import { classNames } from "../../../ui/styles/classNames";

/** Exact recorded input and output, shared by both call views (web-app.md WA-4). */
export default function ToolCallDetails({ payload, threadId }: { payload: ToolCallPayload; threadId?: string }) {
  const { t } = useTranslation();
  const detail = toolCallProblemDetail(payload);
  return (
    <div className="mt-2 space-y-2">
      {payload.outcome === "ok" || detail === null ? null : <p role="alert" className="app-status-text-error text-xs">{detail}</p>}
      <p className="app-text-muted text-xs">{t("threads.toolCall.input")}</p>
      <pre className="app-code-panel max-h-64 overflow-auto whitespace-pre-wrap p-2 text-[11px]">{readableJsonText(payload.arguments, { sortKeys: false })}</pre>
      <p className="app-text-muted text-xs">{t("threads.toolCall.output")}</p>
      <pre className="app-code-panel max-h-64 overflow-auto whitespace-pre-wrap p-2 text-[11px]">{readableJsonText(payload.result_summary, { sortKeys: false })}</pre>
      <div className="flex flex-wrap gap-1">
        {payload.references_read.map((reference) => (
          <Chip key={reference} className="break-all">{reference}<CopyReference value={reference} /></Chip>
        ))}
        {toolCallLinks(payload, threadId).map((link) => <Link key={link.href + link.label} to={link.href} className={classNames(chipClassName(), "app-link")}>{link.label}</Link>)}
      </div>
    </div>
  );
}
