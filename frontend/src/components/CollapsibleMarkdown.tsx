import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkSectionize from "remark-sectionize";
import remarkSqueezeParagraphs from "remark-squeeze-paragraphs";

interface CollapsibleMarkdownProps {
  markdown: string;
}

type MarkdownNode = {
  type?: string;
  tagName?: string;
  value?: string;
  children?: MarkdownNode[];
};

const HEADING_TAGS = new Set(["h1", "h2", "h3", "h4", "h5", "h6"]);

function getNodeText(node?: MarkdownNode): string {
  if (!node) {
    return "";
  }
  if (typeof node.value === "string") {
    return node.value;
  }
  if (!Array.isArray(node.children)) {
    return "";
  }
  return node.children.map((child) => getNodeText(child)).join("");
}

const CollapsibleMarkdown: React.FC<CollapsibleMarkdownProps> = ({ markdown }) => {
  if (!markdown || !markdown.trim()) {
    return null;
  }

  return (
    <div className="prose prose-sm max-w-none text-gray-700 [&_p]:my-1 [&_ul]:my-1 [&_ol]:my-1 [&_li]:my-0.5 [&_h1]:my-1.5 [&_h2]:my-1.5 [&_h3]:my-1">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkSqueezeParagraphs, remarkSectionize]}
        components={{
          section: ({ node, children }) => {
            const sectionNode = node as unknown as MarkdownNode;
            const headingNode = sectionNode.children?.find((child) =>
              HEADING_TAGS.has(String(child.tagName || ""))
            );
            const summary = getNodeText(headingNode).trim();

            return (
              <details open className="my-1">
                <summary className="cursor-pointer font-medium text-gray-800 marker:text-gray-500">
                  {summary || "Abschnitt"}
                </summary>
                <div className="pl-3 [&>*:first-child]:hidden">{children}</div>
              </details>
            );
          },
        }}
      >
        {markdown}
      </ReactMarkdown>
    </div>
  );
};

export default CollapsibleMarkdown;
