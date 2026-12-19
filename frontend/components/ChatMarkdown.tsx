"use client";

import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function ChatMarkdown({ text }: { text: string }) {
  return (
    <div className="chat-markdown">
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          table: ({ node: _node, ...props }) => (
            <div className="chat-table-scroll"><table {...props} /></div>
          ),
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}
