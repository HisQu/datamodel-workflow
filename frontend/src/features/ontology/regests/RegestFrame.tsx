import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { htmlPageUrl, type HtmlPage } from "../../../api/threads/htmlPagesApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { termOfMessage } from "./termMessages";

/**
 * A rendered regest page, framed sandboxed: it may run its own scripts but gets a unique
 * origin (no `allow-same-origin`), so it reaches neither the app nor the API; the server's
 * content policy for the page says the same. A term link in it posts the term's IRI; only a
 * message from this frame's window is read, and it opens the term on the Model tab at the
 * page's model version.
 */
export default function RegestFrame({ page, commit }: { page: HtmlPage; commit: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const frame = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (frame.current === null || event.source !== frame.current.contentWindow) return;
      const termIri = termOfMessage(event.data);
      if (termIri !== null) void navigate(appPaths.ontology({ version: commit, termIri }));
    };
    window.addEventListener("message", onMessage);
    return () => { window.removeEventListener("message", onMessage); };
  }, [commit, navigate]);
  return (
    <iframe
      ref={frame}
      src={htmlPageUrl(page)}
      sandbox="allow-scripts"
      referrerPolicy="no-referrer"
      title={t("ontologyViewer.regests.frameTitle", { title: page.title })}
      className="h-[75vh] w-full rounded border border-[var(--app-border)] bg-white"
    />
  );
}
