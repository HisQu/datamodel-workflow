import { remarkAlert } from "remark-github-blockquote-alert";
import type { AnchorHTMLAttributes } from "react";
import type { Components } from "react-markdown";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import { isHelpPageId } from "../content/helpPages";
import remarkSectionIds from "../content/remarkSectionIds";
import HelpPageLink from "./HelpPageLink";

// Callouts are GitHub's alerts with a title: `> [!TIP/Title]`.
const HELP_SYNTAX = [remarkSectionIds, [remarkAlert, { legacyTitle: true }]] as const;
const REMARK_PLUGINS = [...HELP_SYNTAX] as NonNullable<Parameters<typeof MarkdownRenderer>[0]["extraRemarkPlugins"]>;

const HELP_PAGE_ADDRESS = new RegExp(`^${ROUTE_PATTERNS.help}/([a-z-]+)(?:#([a-z0-9-]+))?$`);

/** A link in the text: a heading's own link and a link to another help page stay in the help; any other opens its own tab. */
function ArticleLink({
  href = "",
  children,
  node: _node,
  ...anchorProps
}: AnchorHTMLAttributes<HTMLAnchorElement> & { node?: unknown }) {
  const match = HELP_PAGE_ADDRESS.exec(href);
  const page = match?.[1];
  if (match !== null && isHelpPageId(page)) {
    return <HelpPageLink place={{ page, section: match[2] ?? null }}>{children}</HelpPageLink>;
  }
  if (href.startsWith("#"))
    return (
      <a {...anchorProps} href={href}>
        {children}
      </a>
    );
  return (
    <a {...anchorProps} href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

const COMPONENTS: Components = { a: ArticleLink };

/** One help page's text, in the app's Markdown style with the help's sections and callouts. */
export default function HelpArticle({ markdown }: { markdown: string }) {
  return (
    <MarkdownRenderer
      content={markdown}
      className="help-article prose w-full max-w-none break-words"
      extraRemarkPlugins={REMARK_PLUGINS}
      components={COMPONENTS}
    />
  );
}
