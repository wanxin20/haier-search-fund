import React, { useState, useCallback, memo } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkBreaks from 'remark-breaks';
import rehypeHighlight from 'rehype-highlight';
import { Check, Copy } from 'lucide-react';

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = useCallback(() => {
    navigator.clipboard.writeText(text).then(
      () => {
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      },
      () => { /* clipboard unavailable — silently ignore */ },
    );
  }, [text]);

  return (
    <button
      onClick={handleCopy}
      className="absolute top-2 right-2 p-1.5 rounded-md bg-zinc-700/50 hover:bg-zinc-600/50 text-zinc-400 hover:text-zinc-200 transition-colors opacity-0 group-hover:opacity-100"
      title="复制代码"
    >
      {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
    </button>
  );
}

// Hoisted to module level to avoid re-parse on every render
// remarkBreaks：将单 \n 渲染为 <br>，匹配聊天场景下 LLM 的直觉换行
const remarkPluginsConfig = [remarkGfm, remarkBreaks];
const rehypePluginsConfig = [rehypeHighlight];

const markdownComponents = {
  pre({ children, ...props }: any) {
    const codeElement = Array.isArray(children)
      ? children.find((c: any) => React.isValidElement(c) && c.type === 'code')
      : React.isValidElement(children) && (children as any).type === 'code' ? children : null;
    const codeText = codeElement?.props?.children
      ? String(codeElement.props.children).replace(/\n$/, '')
      : '';

    return (
      <div className="relative group">
        <pre className="rounded-lg bg-zinc-900 border border-zinc-800 p-4 overflow-x-auto text-sm" {...props}>
          {children}
        </pre>
        {codeText && <CopyButton text={codeText} />}
      </div>
    );
  },
  code({ className, children, ...props }: any) {
    const isInline = !className;
    if (isInline) {
      return (
        <code className="px-1.5 py-0.5 rounded bg-zinc-800 text-indigo-300 text-xs" {...props}>
          {children}
        </code>
      );
    }
    return (
      <code className={className} {...props}>
        {children}
      </code>
    );
  },
  a({ href, children, ...props }: any) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer" className="text-indigo-400 hover:text-indigo-300 underline" {...props}>
        {children}
      </a>
    );
  },
  table({ children, ...props }: any) {
    return (
      <div className="overflow-x-auto">
        <table className="w-full border-collapse border border-zinc-700 text-sm" {...props}>
          {children}
        </table>
      </div>
    );
  },
  th({ children, ...props }: any) {
    return <th className="border border-zinc-700 bg-zinc-800 px-3 py-2 text-left text-zinc-200 font-semibold" {...props}>{children}</th>;
  },
  td({ children, ...props }: any) {
    return <td className="border border-zinc-700 px-3 py-2 text-zinc-300" {...props}>{children}</td>;
  },
};

interface MarkdownContentProps {
  content: string;
  className?: string;
}

export const MarkdownContent = memo(function MarkdownContent({ content, className }: MarkdownContentProps) {
  return (
    <div className={`prose prose-invert prose-sm max-w-none ${className ?? ''}`}>
      <ReactMarkdown
        remarkPlugins={remarkPluginsConfig}
        rehypePlugins={rehypePluginsConfig}
        components={markdownComponents}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
});
