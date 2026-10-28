import { useCallback, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { htmlPageUrl, type HtmlPage } from "../../../../api/threads/htmlPagesApi";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useWorkspace } from "../../../../shell/workspace";
import { useTheme } from "../../../../theme/themeContext";
import { proposalPath } from "../../../knowledgeData/extractions/proposalPath";
import { resultOfStatement, statementOfMessage, termOfMessage } from "./frameMessages";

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
 * same. When it loads, it is told DMW's language and colours, so it brings none of its own
 * (H-11). A term link in it posts the term's IRI, a statement its IRI; only a message from
 * this frame's window is read. A term opens on the Data model beside, at the page's model
 * version (F75); a statement opens its result beside, if it is one of the document's
 * `results` (D-07).
 */
export default function PresentationFrame({ page, results }: { page: HtmlPage; results: readonly { readonly source: string; readonly iri: string }[] }) {
  const { t, i18n } = useTranslation();
  const { theme } = useTheme();
  const workspace = useWorkspace();
  const frame = useRef<HTMLIFrameElement>(null);
  const commit = page.contentVersion.slice(page.contentVersion.indexOf("@") + 1);
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (frame.current === null || event.source !== frame.current.contentWindow) return;
      const termIri = termOfMessage(event.data);
      if (termIri !== null) {
        workspace.open(appPaths.ontology({ version: commit, termIri }), { placement: "beside" });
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
      title={t("sources.document.presentation.frameTitle", { title: page.title })}
      className="h-[75vh] w-full rounded border border-[var(--app-border)]"
      onLoad={tellDisplay}
    />
  );
}
