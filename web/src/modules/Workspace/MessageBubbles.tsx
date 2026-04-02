import { useState, memo } from 'react';
import { Bot, User, Brain, ChevronRight, ChevronDown } from 'lucide-react';
import type { ChatMessage } from '../../hooks/useAgent';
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
        <div className="font-medium text-zinc-200">你</div>
        <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap rounded-2xl px-4 py-3" style={{ background: 'rgba(77, 108, 248, 0.04)' }}>{content}</div>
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

export const AssistantBubble = memo(function AssistantBubble({ msg, isStreaming }: { msg: ChatMessage; isStreaming: boolean }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm" style={{ background: 'linear-gradient(135deg, rgba(77,108,248,0.15), rgba(77,108,248,0.05))' }}>
        <Bot className="w-4 h-4 text-indigo-400" />
      </div>
      <div className="flex-1 space-y-3 min-w-0">
        <div className="font-medium text-indigo-300">Agent</div>

        {msg.thinking && <ThinkingBlock content={msg.thinking} />}

        {(msg.toolCalls?.length ?? 0) > 0 && (
          <ToolTrace toolCalls={msg.toolCalls!} toolResults={msg.toolResults ?? []} />
        )}

        {msg.content && (
          <div className="text-zinc-300 leading-relaxed rounded-2xl px-4 py-3" style={{ background: '#fff', boxShadow: 'var(--glass-shadow-sm, 0 2px 8px rgba(77,108,248,0.06))' }}>
            <MarkdownContent content={msg.content} />
            {isStreaming && <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse" />}
          </div>
        )}

        {msg.artifacts?.map((a, i) => (
          <ArtifactRenderer key={i} artifact={a} />
        ))}
      </div>
    </div>
  );
});
