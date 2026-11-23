import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { AcceptedResult } from "../../api/knowledgeData/lensDecoders";
import { htmlPageUrl, type HtmlPage } from "../../api/threads/htmlPagesApi";
import { parseCollectionVersionRef } from "../../shared/references/contentReferences";
import { appPaths } from "../../shared/routing/appPaths";
import { useWorkspace } from "../../shell/workspace";
import { useTheme } from "../../theme/themeContext";
import { proposalPath } from "../knowledgeData";
import { heightOfMessage, resultOfStatement, statementOfMessage, termOfMessage } from "./frameMessages";

/** DMW's theme, as the presented page's own colour variables read it (F84 H-11). */
const PAGE_COLOURS: Readonly<Record<string, string>> = {
  "--ink": "--app-text",
  "--soft": "--app-text-muted",
  "--line": "--app-border",
  "--bg": "--app-bg",
  "--accent": "--app-accent",
  "--paper": "--app-surface",
};

/**
 * A project's presentation of a document (F84 K-07): its rendered page, framed sandboxed.
 * It may run its own scripts but gets a unique origin (no `allow-same-origin`), so it
 * reaches neither the app nor the API; the server's content policy for the page says the
 * same. When it loads, it is told DMW's language and colours, and nothing else. A term link
 * in it posts the term's IRI, a statement its IRI; only a message from this frame's window
 * is read, and it opens only app routes: a term on the Data model beside, at the page's data
 * model version (F75); a statement its result beside, if it is one the document shows (D-07).
 * The page may tell its height, and the frame takes it, so the workspace is the one scroller.
 */
export default function PresentationFrame({ page, results }: { page: HtmlPage; results: readonly AcceptedResult[] }) {
  const { t, i18n } = useTranslation();
  const { theme } = useTheme();
  const workspace = useWorkspace();
  const frame = useRef<HTMLIFrameElement>(null);
  // Pages the frame has loaded: past the first, it left the page DMW chose, and what is in it now speaks for nothing (review R1).
  const loads = useRef(0);
  // The page's own height, once it tells it: the frame grows to it, so only the workspace scrolls.
  const [contentHeight, setContentHeight] = useState<number | null>(null);
  const commit = parseCollectionVersionRef(page.contentVersion)?.commit ?? null;
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      // A sandboxed page's origin is opaque: "null" is the only origin its own messages carry.
      if (frame.current === null || event.source !== frame.current.contentWindow || event.origin !== "null" || loads.current > 1) return;
      const height = heightOfMessage(event.data);
      if (height !== null) {
        setContentHeight(height);
        return;
      }
      const termIri = termOfMessage(event.data);
      if (termIri !== null) {
        if (commit !== null) workspace.open(appPaths.ontology({ version: commit, termIri }), { placement: "beside" });
        return;
      }
      const statement = statementOfMessage(event.data);
      const result = statement === null ? null : resultOfStatement(statement, results);
      if (result !== null) workspace.open(proposalPath(result.source), { placement: "beside" });
    };
    window.addEventListener("message", onMessage);
    return () => { window.removeEventListener("message", onMessage); };
  }, [commit, results, workspace]);
  const language = i18n.resolvedLanguage ?? "en";
  // The theme's colours are read where it set them; a change of theme or language is told again.
  const tellDisplay = useCallback(() => {
    const styles = getComputedStyle(document.documentElement);
    const colours = Object.fromEntries(Object.entries(PAGE_COLOURS).map(([variable, app]) => [variable, styles.getPropertyValue(app).trim()]));
    // A sandboxed frame has an opaque origin: "*" is the only target it answers to; nothing private is sent.
    frame.current?.contentWindow?.postMessage({ type: "dmw-display", language, colours, theme }, "*");
  }, [language, theme]);
  useEffect(tellDisplay, [tellDisplay]);
  return (
    <iframe
      ref={frame}
      src={htmlPageUrl(page)}
      sandbox="allow-scripts"
      referrerPolicy="no-referrer"
      title={t("presentation.frameTitle", { title: page.title })}
      className={`${contentHeight === null ? "h-[75vh] " : ""}box-content block w-full rounded border border-[var(--app-border)]`}
      style={contentHeight === null ? undefined : { height: contentHeight }}
      onLoad={() => { loads.current += 1; tellDisplay(); }}
    />
  );
}
