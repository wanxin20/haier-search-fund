import React, { useState, useMemo, memo } from 'react';
import { Bot, User, Brain, ChevronRight, ChevronDown, FileText, BarChart3, GitBranch, Table2, Loader2 } from 'lucide-react';
import { type ChatMessage, type ArtifactEvent, ARTIFACT_LABELS } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';
import { MarkdownContent } from '../../components/MarkdownContent';
import { ToolTrace } from '../../components/ToolTrace';

export function UserBubble({ content }: { content: string }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0" style={{ background: 'var(--th-bg-elevated, #edf1fc)' }}>
        <User className="w-4 h-4 text-zinc-400" />
      </div>
      <div className="flex-1 space-y-2">
        <div className="font-medium text-zinc-800">你</div>
        <div className="text-zinc-700 leading-relaxed whitespace-pre-wrap rounded-2xl px-4 py-3" style={{ background: 'rgba(77, 108, 248, 0.08)', border: '1px solid rgba(77, 108, 248, 0.1)' }}>{content}</div>
      </div>
    </div>
  );
}

export function ThinkingBlock({ content }: { content: string }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-lg overflow-hidden border border-zinc-800/60">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-3 px-3 py-2.5 hover:bg-zinc-800/30 transition-colors text-xs text-zinc-400"
      >
        {open ? <ChevronDown className="w-3.5 h-3.5 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0" />}
        <Brain className="w-3.5 h-3.5 shrink-0 text-zinc-500" />
        <span className="text-zinc-300">思考过程</span>
      </button>
      {open && (
        <div className="px-3 pb-3 border-t border-zinc-800/50">
          <div className="mt-2 text-xs text-zinc-500 whitespace-pre-wrap leading-relaxed">{content}</div>
        </div>
      )}
    </div>
  );
}

// ── 流式状态指示器 ──

const TOOL_VERBS: Record<string, string> = {
  Read: '读取', Write: '写入', Edit: '编辑',
  Bash: '执行命令', Glob: '搜索文件', Grep: '搜索内容',
  WebSearch: '搜索网络', WebFetch: '获取网页',
  Skill: '调用技能', Task: '创建任务', Agent: '调用子代理',
};

/** 从 tool_call input 中提取简短目标描述 */
function toolTarget(tool: string, input: Record<string, unknown>): string {
  const file = input.file_path ?? input.path;
  if (typeof file === 'string' && file) {
    const name = file.split(/[/\\]/).pop() ?? file;
    return name.length > 30 ? name.slice(0, 27) + '...' : name;
  }
  if (tool === 'Bash' && typeof input.command === 'string') {
    const cmd = input.command.slice(0, 30);
    return cmd + (input.command.length > 30 ? '...' : '');
  }
  if (tool === 'Skill' && typeof input.skill === 'string') return input.skill as string;
  if (tool === 'WebSearch' && typeof input.query === 'string') return (input.query as string).slice(0, 25);
  if (tool === 'Grep' && typeof input.pattern === 'string') return (input.pattern as string).slice(0, 25);
  if (tool === 'WebFetch' && typeof input.url === 'string' && input.url) {
    try { return new URL(input.url as string).hostname; } catch { /* ignore */ }
  }
  return '';
}

export const StreamingStatus = memo(function StreamingStatus({ msg }: { msg: ChatMessage }) {
  const toolCalls = msg.toolCalls ?? [];
  const toolResults = msg.toolResults ?? [];

  const status = useMemo(() => {
    const resultIds = new Set(toolResults.map(r => r.call_id));
    const pendingTool = toolCalls.findLast(tc => !resultIds.has(tc.call_id));
    if (pendingTool) {
      const verb = TOOL_VERBS[pendingTool.tool] ?? pendingTool.tool;
      const target = toolTarget(pendingTool.tool, pendingTool.input);
      return target ? `正在${verb} ${target}` : `正在${verb}`;
    }
    if (!msg.content && msg.thinking) return '正在思考';
    if (msg.content) return '正在回复';
    return '正在处理';
  }, [toolCalls, toolResults, msg.content, msg.thinking]);

  return (
    <div className="flex items-center gap-2 text-xs text-indigo-500">
      <Loader2 className="w-3.5 h-3.5 animate-spin" />
      <span className="truncate">{status}...</span>
    </div>
  );
});

export const AssistantBubble = memo(function AssistantBubble({ msg, isStreaming }: { msg: ChatMessage; isStreaming: boolean }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm" style={{ background: 'linear-gradient(135deg, rgba(77,108,248,0.15), rgba(77,108,248,0.05))' }}>
        <Bot className="w-4 h-4 text-indigo-400" />
      </div>
      <div className="flex-1 space-y-3 min-w-0">
        <div className="font-medium text-indigo-600">Agent</div>

        {msg.thinking && <ThinkingBlock content={msg.thinking} />}

        {(msg.toolCalls?.length ?? 0) > 0 && (
          <ToolTrace toolCalls={msg.toolCalls!} toolResults={msg.toolResults ?? []} />
        )}

        {msg.content && (
          <div className="text-zinc-700 leading-relaxed rounded-2xl px-4 py-3" style={{ background: '#f8f9fb', border: '1px solid rgba(77,108,248,0.08)', boxShadow: '0 1px 4px rgba(0,0,0,0.03)' }}>
            <MarkdownContent content={msg.content} />
          </div>
        )}

        {msg.artifacts?.map((a, i) => (
          <ArtifactCard key={i} artifact={a} />
        ))}

      </div>
    </div>
  );
});

const ARTIFACT_ICONS: Record<string, React.ReactNode> = {
  echarts: <BarChart3 className="w-3.5 h-3.5 text-indigo-400" />,
  mermaid: <GitBranch className="w-3.5 h-3.5 text-indigo-400" />,
  table: <Table2 className="w-3.5 h-3.5 text-indigo-400" />,
};

/** 对话区产物卡片 — 紧凑显示，完整内容在右侧结果区查看 */
function ArtifactCard({ artifact }: { artifact: ArtifactEvent }) {
  const { artifact_type, data } = artifact;

  if (artifact_type === 'file') {
    const name = (data?.file_name as string) || '文件';
    const isResult = data?.is_result === true;
    return (
      <div
        className="inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs"
        style={{
          background: isResult ? 'rgba(77,108,248,0.06)' : 'rgba(161,161,170,0.06)',
          border: `1px solid ${isResult ? 'rgba(77,108,248,0.15)' : 'rgba(161,161,170,0.12)'}`,
        }}
      >
        <FileText className={`w-3.5 h-3.5 shrink-0 ${isResult ? 'text-indigo-400' : 'text-zinc-500'}`} />
        <span className={isResult ? 'text-indigo-300' : 'text-zinc-500'}>{name}</span>
        {isResult && <span className="text-[10px] text-zinc-500">→ 结果区查看</span>}
      </div>
    );
  }

  const icon = ARTIFACT_ICONS[artifact_type];
  const label = ARTIFACT_LABELS[artifact_type] ?? artifact_type;

  return (
    <div className="space-y-2">
      {icon && (
        <div className="inline-flex items-center gap-1.5 text-[10px] text-zinc-500">
          {icon} <span>{label}</span>
          <span>→ 结果区查看大图</span>
        </div>
      )}
      <ArtifactRenderer artifact={artifact} />
    </div>
  );
}
