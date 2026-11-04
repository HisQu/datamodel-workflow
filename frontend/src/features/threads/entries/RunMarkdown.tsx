import { Children, useContext, type AnchorHTMLAttributes } from "react";
import type { Components } from "react-markdown";
import { parseCollectionVersionRef } from "../../../shared/references/contentReferences";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import { TermLink } from "../../knowledgeData";
import { useTermCardsByCommit } from "../../ontology";
import { ThreadContext } from "../page/threadPageContext";
import { runLinkKind } from "./runLinks";

/**
 * A link in a Run's text (Johannes, 4 Nov 15:59: "we should not assume things that aren't there
 * yet"): a term the data model knows at the Run's version opens DMW's own term card, by its name
 * or by the words the link was written with; an address DMW can't vouch for (`runLinkKind`: one
 * written bare that isn't a known term, built provisionally), or any address before the model
 * says what it is, stays plain, copyable text with the link's words, never a link that may lead
 * nowhere; a link written with its own words stays a link. Outside a Run, every link stays a link.
 */
function RunLink({ href = "", children, node: _node, ...anchorProps }: AnchorHTMLAttributes<HTMLAnchorElement> & { node?: unknown }) {
  const thread = useContext(ThreadContext);
  const commit = thread === null ? null : (parseCollectionVersionRef(thread.overview.bindings.content_version)?.commit ?? null);
  const cards = useTermCardsByCommit(thread?.overview.projectId ?? null, commit === null ? [] : [commit]).get(commit ?? "") ?? null;
  // An address written bare, autolinked: its words are the address itself.
  const words = Children.toArray(children);
  const bare = words.length === 1 && words[0] === href;
  switch (commit === null ? "web" : runLinkKind(href, cards, bare)) {
    case "term":
      return <TermLink iri={href} commit={commit} cards={cards}>{bare ? undefined : children}</TermLink>;
    case "unvouched":
      return bare ? <span className="break-all">{href}</span> : <span>{children} (<span className="break-all">{href}</span>)</span>;
    case "web":
      return <a {...anchorProps} href={href}>{children}</a>;
  }
}

const RUN_COMPONENTS: Components = { a: RunLink };

/** A Run's Markdown: the app's renderer, with its links as `RunLink` says. */
export default function RunMarkdown({ content, className }: { content: string; className?: string }) {
  return <MarkdownRenderer content={content} className={className} components={RUN_COMPONENTS} />;
}
