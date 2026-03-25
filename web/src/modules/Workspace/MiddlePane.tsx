import React, { useState, useRef, useEffect } from 'react';
import { Send, Paperclip, Mic, Bot, User, Check, ChevronRight, ChevronDown, Loader2, FileText, Square } from 'lucide-react';
import { ScrollArea } from '../../components/ui/scroll-area';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { useAgent, type ChatMessage, type ToolCallEvent, type ToolResultEvent } from '../../hooks/useAgent';
import { ArtifactRenderer } from '../../components/artifact/ArtifactRenderer';

// ── Sub-components (pure presentation, unchanged UI) ──

function UserBubble({ content }: { content: string }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full bg-zinc-800 flex items-center justify-center shrink-0">
        <User className="w-4 h-4 text-zinc-400" />
      </div>
      <div className="flex-1 space-y-2">
        <div className="font-medium text-zinc-200">你</div>
        <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap">{content}</div>
      </div>
    </div>
  );
}

function ToolTrace({ toolCalls, toolResults }: { toolCalls: ToolCallEvent[]; toolResults: ToolResultEvent[] }) {
  const [expanded, setExpanded] = useState(true);
  if (toolCalls.length === 0) return null;

  const resultMap = new Map(toolResults.map((r) => [r.call_id, r]));

  return (
    <div className="ml-12 border border-zinc-800 rounded-lg bg-zinc-900/50 overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between p-3 hover:bg-zinc-800/50 transition-colors text-sm text-zinc-400"
      >
        <div className="flex items-center gap-2">
          {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <span className="font-mono">智能体编排追踪 ({toolCalls.length} 步)</span>
        </div>
      </button>

      {expanded && (
        <div className="p-4 border-t border-zinc-800 space-y-3 font-mono text-xs text-zinc-400 bg-black/20">
          {toolCalls.map((tc) => {
            const result = resultMap.get(tc.call_id);
            const done = !!result;
            return (
              <div key={tc.call_id} className="flex items-start gap-3">
                {done ? (
                  <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                ) : (
                  <Loader2 className="w-4 h-4 text-amber-500 animate-spin shrink-0 mt-0.5" />
                )}
                <div>
                  <span className={done ? 'text-emerald-400' : 'text-amber-400'}>[{tc.tool}]</span>
                  <div className="text-zinc-400 mt-1">
                    {done ? result!.output.slice(0, 200) : '执行中...'}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function AssistantBubble({ msg, isStreaming }: { msg: ChatMessage; isStreaming: boolean }) {
  return (
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center shrink-0">
        <Bot className="w-4 h-4 text-indigo-400" />
      </div>
      <div className="flex-1 space-y-4">
        <div className="font-medium text-indigo-300">Agent</div>

        {/* Thinking (collapsed by default) */}
        {msg.thinking && (
          <details className="text-xs text-zinc-500 bg-zinc-900/50 rounded p-2 border border-zinc-800">
            <summary className="cursor-pointer text-zinc-400">思考过程...</summary>
            <div className="mt-2 whitespace-pre-wrap">{msg.thinking}</div>
          </details>
        )}

        {/* Tool trace */}
        {(msg.toolCalls?.length ?? 0) > 0 && (
          <ToolTrace toolCalls={msg.toolCalls!} toolResults={msg.toolResults ?? []} />
        )}

        {/* Main text */}
        {msg.content && (
          <div className="text-zinc-300 leading-relaxed whitespace-pre-wrap">
            {msg.content}
            {isStreaming && <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse" />}
          </div>
        )}

        {/* Artifacts */}
        {msg.artifacts?.map((a, i) => (
          <div key={i}>
            <ArtifactRenderer artifact={a} />
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Main Component ──

interface MiddlePaneProps {
  agent: ReturnType<typeof useAgent>;
}

export function MiddlePane({ agent }: MiddlePaneProps) {
  const { messages, isRunning, error, send, stop } = agent;
  const [input, setInput] = useState('');
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new content
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSend = () => {
    const text = input.trim();
    if (!text || isRunning) return;
    setInput('');
    send(text);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-zinc-950 relative">
      {/* Header */}
      <div className="h-14 border-b border-zinc-800 flex items-center justify-between px-6 shrink-0 bg-zinc-900/80 backdrop-blur-sm">
        <div className="flex items-center gap-3">
          <div className={`w-2 h-2 rounded-full ${isRunning ? 'bg-emerald-500 animate-pulse' : 'bg-zinc-600'}`} />
          <span className="font-medium text-zinc-100">对话</span>
          <Badge variant="outline" className="text-zinc-400 border-zinc-700 bg-zinc-800/50">Claude Agent SDK</Badge>
        </div>
        {error && (
          <span className="text-sm text-red-400">{error}</span>
        )}
      </div>

      {/* Chat Area */}
      <ScrollArea className="flex-1 p-6" ref={scrollRef}>
        <div className="max-w-3xl mx-auto space-y-8 pb-20">
          {messages.length === 0 && (
            <div className="text-center text-zinc-500 mt-20">
              <Bot className="w-12 h-12 mx-auto mb-4 text-zinc-700" />
              <p className="text-lg">Haier Search Fund AI 助手</p>
              <p className="text-sm mt-1">发送消息开始对话</p>
            </div>
          )}

          {messages.map((msg, i) => (
            <div key={i}>
              {msg.role === 'user' ? (
                <UserBubble content={msg.content} />
              ) : (
                <AssistantBubble
                  msg={msg}
                  isStreaming={isRunning && i === messages.length - 1}
                />
              )}
            </div>
          ))}
        </div>
      </ScrollArea>

      {/* Input Area */}
      <div className="p-4 bg-zinc-950 border-t border-zinc-800 shrink-0">
        <div className="max-w-3xl mx-auto relative">
          <div className="relative rounded-xl border border-zinc-700 bg-zinc-900 focus-within:border-indigo-500 focus-within:ring-1 focus-within:ring-indigo-500 transition-all shadow-lg">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={isRunning}
              placeholder={isRunning ? '等待回复中...' : '发送消息给 Agent...'}
              className="w-full bg-transparent border-0 focus:ring-0 resize-none p-4 text-zinc-100 placeholder:text-zinc-400 min-h-[80px] max-h-[200px] text-sm"
              rows={2}
            />
            <div className="flex items-center justify-between p-2 border-t border-zinc-800/50">
              <div className="flex items-center gap-1">
                <Button variant="ghost" size="icon" className="h-8 w-8 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 rounded-full">
                  <Paperclip className="w-4 h-4" />
                </Button>
                <Button variant="ghost" size="icon" className="h-8 w-8 text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 rounded-full">
                  <Mic className="w-4 h-4" />
                </Button>
              </div>
              {isRunning ? (
                <Button
                  size="icon"
                  onClick={stop}
                  className="h-8 w-8 bg-red-600 hover:bg-red-700 text-white rounded-full transition-colors"
                >
                  <Square className="w-3 h-3" />
                </Button>
              ) : (
                <Button
                  size="icon"
                  onClick={handleSend}
                  disabled={!input.trim()}
                  className="h-8 w-8 bg-indigo-600 hover:bg-indigo-700 text-white rounded-full transition-colors disabled:opacity-50"
                >
                  <Send className="w-4 h-4" />
                </Button>
              )}
            </div>
          </div>
          <div className="text-center mt-2">
            <span className="text-[10px] text-zinc-400 font-mono uppercase tracking-widest">Haier Search Fund Agent</span>
          </div>
        </div>
      </div>
    </div>
  );
}
