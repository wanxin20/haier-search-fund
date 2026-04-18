import { useState, useCallback, useMemo } from 'react';
import { FileText, FileCode, Copy, Check, ChevronDown, ChevronRight, Download, AlertTriangle, Network } from 'lucide-react';
import { MarkdownContent } from '../MarkdownContent';
import { MindmapView, isMindmapMarkdown } from './MindmapView';
import { downloadBlob } from '../../lib/download';

interface FileViewProps {
  fileName: string;
  content?: string;
  mimeType?: string;
  truncated?: boolean;
}

/** 文件扩展名 → 语言映射（模块级常量，避免每次调用重建） */
const LANG_MAP: Record<string, string> = {
  py: 'python', js: 'javascript', ts: 'typescript', tsx: 'tsx', jsx: 'jsx',
  json: 'json', yaml: 'yaml', yml: 'yaml', toml: 'toml', xml: 'xml',
  html: 'html', css: 'css', scss: 'scss', sql: 'sql', sh: 'bash',
  bash: 'bash', zsh: 'bash', rs: 'rust', go: 'go', java: 'java',
  kt: 'kotlin', rb: 'ruby', php: 'php', c: 'c', cpp: 'cpp', h: 'c',
  cs: 'csharp', swift: 'swift', r: 'r', lua: 'lua', dart: 'dart',
};

/** 根据文件扩展名推断语言，用于代码高亮 */
function detectLanguage(fileName: string): string | null {
  const ext = fileName.split('.').pop()?.toLowerCase();
  return ext ? (LANG_MAP[ext] ?? null) : null;
}

/** 判断是否为 markdown 文件 */
function isMarkdown(fileName: string): boolean {
  return /\.(md|mdx|markdown)$/i.test(fileName);
}

/** 文件图标选择（接收预计算结果，避免重复解析） */
function FileIcon({ lang, md }: { lang: string | null; md: boolean }) {
  if (md) return <FileText className="w-4 h-4 text-blue-400" />;
  if (lang) return <FileCode className="w-4 h-4 text-emerald-400" />;
  return <FileText className="w-4 h-4 text-indigo-400" />;
}

export function FileView({ fileName, content, mimeType, truncated }: FileViewProps) {
  const [expanded, setExpanded] = useState(true);
  const [copied, setCopied] = useState(false);
  const hasContent = typeof content === 'string' && content.length > 0;
  const md = isMarkdown(fileName);
  const lang = useMemo(() => detectLanguage(fileName), [fileName]);
  const canPreview = hasContent && (md || lang !== null);
  const isMindmap = md && hasContent && isMindmapMarkdown(fileName, content!);
  // 思维导图默认以图形式展示；用户可切到源码查看 .md 原文
  const [mindmapMode, setMindmapMode] = useState<'graph' | 'source'>('graph');
  // 缓存 code fence 字符串，避免 copy/expand 等无关状态变化时重建，保护 MarkdownContent 的 memo
  const codeFenceContent = useMemo(
    () => (canPreview && lang) ? `\`\`\`${lang}\n${content}\n\`\`\`` : null,
    [canPreview, lang, content],
  );

  const handleCopy = useCallback(() => {
    if (!content) return;
    navigator.clipboard.writeText(content).then(
      () => { setCopied(true); setTimeout(() => setCopied(false), 2000); },
      () => { /* clipboard unavailable — silently ignore */ },
    );
  }, [content]);

  const handleDownload = useCallback(() => {
    if (!content) return;
    const blob = new Blob([content], { type: mimeType || 'text/plain;charset=utf-8' });
    downloadBlob(blob, fileName);
  }, [content, fileName, mimeType]);

  /* 没有内容时仅显示文件卡片 */
  if (!hasContent) {
    return (
      <div className="flex items-center gap-3 p-3 glass-card" style={{ background: 'var(--glass-bg-strong, rgba(255,255,255,0.85))' }}>
        <FileIcon lang={lang} md={md} />
        <div className="min-w-0 flex-1">
          <div className="text-sm text-zinc-200 truncate">{fileName}</div>
          {mimeType && <div className="text-xs text-zinc-500">{mimeType}</div>}
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden glass-card" style={{ background: '#fff' }}>
      {/* 文件头部 */}
      <div className="flex items-center gap-2 px-3 py-2" style={{ background: 'var(--th-bg-surface, #f5f8ff)', borderBottom: '1px solid var(--glass-border, rgba(0,90,170,0.08))' }}>
        <button
          onClick={() => setExpanded(!expanded)}
          className="flex items-center gap-2 flex-1 min-w-0 text-left hover:text-zinc-100 transition-colors"
        >
          {expanded ? <ChevronDown className="w-3.5 h-3.5 text-zinc-500 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 text-zinc-500 shrink-0" />}
          <FileIcon lang={lang} md={md} />
          <span className="text-sm text-zinc-200 truncate">{fileName}</span>
          {lang && <span className="text-[10px] text-zinc-500 uppercase tracking-wider shrink-0">{lang}</span>}
          {isMindmap ? (
            <span className="text-[10px] text-indigo-500 uppercase tracking-wider shrink-0">mindmap</span>
          ) : md ? (
            <span className="text-[10px] text-blue-400/70 uppercase tracking-wider shrink-0">preview</span>
          ) : null}
        </button>

        <div className="flex items-center gap-1 shrink-0">
          {isMindmap && (
            <div className="flex items-center rounded-md border border-zinc-200 overflow-hidden h-6 mr-1">
              <button
                onClick={() => setMindmapMode('graph')}
                className={`px-1.5 h-full text-[10px] flex items-center gap-0.5 transition-colors ${
                  mindmapMode === 'graph'
                    ? 'bg-indigo-500/15 text-indigo-500'
                    : 'text-zinc-500 hover:bg-zinc-50'
                }`}
                title="图谱视图"
              >
                <Network className="w-3 h-3" /> 图
              </button>
              <button
                onClick={() => setMindmapMode('source')}
                className={`px-1.5 h-full text-[10px] flex items-center gap-0.5 border-l border-zinc-200 transition-colors ${
                  mindmapMode === 'source'
                    ? 'bg-indigo-500/15 text-indigo-500'
                    : 'text-zinc-500 hover:bg-zinc-50'
                }`}
                title="源码视图"
              >
                <FileCode className="w-3 h-3" /> 源码
              </button>
            </div>
          )}
          <button
            onClick={handleCopy}
            className="p-1 rounded text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10 transition-colors"
            title="复制内容"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          </button>
          <button
            onClick={handleDownload}
            className="p-1 rounded text-zinc-500 hover:text-indigo-400 hover:bg-indigo-500/10 transition-colors"
            title="下载文件"
          >
            <Download className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* 文件内容 */}
      {expanded && (
        <div className={`flex-1 min-h-0 ${isMindmap && mindmapMode === 'graph' ? 'overflow-hidden' : 'overflow-auto'}`}>
          {isMindmap && mindmapMode === 'graph' ? (
            <MindmapView markdown={content!} />
          ) : md ? (
            /* Markdown 渲染预览 — 白底适配，适应产物区宽度 */
            <div className="px-5 py-4 prose-fileview">
              <MarkdownContent content={content!} />
            </div>
          ) : codeFenceContent ? (
            /* 代码文件 — 用 MarkdownContent 渲染 code fence 以获得 rehype-highlight 语法高亮 */
            <div className="p-4">
              <MarkdownContent content={codeFenceContent} />
            </div>
          ) : (
            /* 纯文本 / 无法识别的文件类型 */
            <pre className="p-4 text-xs text-zinc-300 leading-relaxed whitespace-pre-wrap break-all">{content}</pre>
          )}

          {truncated && (
            <div className="flex items-center gap-2 px-3 py-2 text-xs text-amber-500" style={{ borderTop: '1px solid var(--glass-border, rgba(0,90,170,0.08))', background: 'rgba(245,158,11,0.05)' }}>
              <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
              <span>文件内容已截断，仅显示前 50,000 字符</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
