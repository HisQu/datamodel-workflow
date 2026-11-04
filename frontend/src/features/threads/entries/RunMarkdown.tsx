import { useContext, type AnchorHTMLAttributes } from "react";
import type { Components } from "react-markdown";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import { TermLink } from "../../knowledgeData";
import { useTermCardsByCommit } from "../../ontology";
import { ThreadContext } from "../page/threadPageContext";
import { runLinkKind } from "./runLinks";

/**
 * A link in a Run's text (Johannes, 4 Nov 15:59: "we should not assume things that aren't there
 * yet"): a term the data model knows at the Run's version opens DMW's own term card, by its name;
 * an address in the model's namespace that it doesn't know stays plain, copyable text, never a link
 * that may lead nowhere; any other link stays a link. Outside a Run, every link stays a link.
 */
function RunLink({ href = "", children, node: _node, ...anchorProps }: AnchorHTMLAttributes<HTMLAnchorElement> & { node?: unknown }) {
  const thread = useContext(ThreadContext);
  const commit = thread === null ? null : (parseCollectionVersionRef(thread.overview.bindings.content_version)?.commit ?? null);
  const cards = useTermCardsByCommit(thread?.overview.projectId ?? null, commit === null ? [] : [commit]).get(commit ?? "") ?? null;
  switch (runLinkKind(href, cards)) {
    case "term":
      return <TermLink iri={href} commit={commit} cards={cards} />;
    case "unvouched":
      return <span className="break-all">{children}</span>;
    case "web":
      return <a {...anchorProps} href={href}>{children}</a>;
  }
}

const RUN_COMPONENTS: Components = { a: RunLink };

/** A Run's Markdown: the app's renderer, with its links as `RunLink` says. */
export default function RunMarkdown({ content, className }: { content: string; className?: string }) {
  return <MarkdownRenderer content={content} className={className} components={RUN_COMPONENTS} />;
}
