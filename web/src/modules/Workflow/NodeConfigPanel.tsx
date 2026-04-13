/**
 * NodeConfigPanel — 节点配置面板
 *
 * 支持编辑节点的 system_prompt / model，
 * 以及展开高级配置（tools / mcp_servers / skills / max_turns）。
 */

import { useState } from 'react';
import { ChevronDown, ChevronRight, Settings2, Sparkles } from 'lucide-react';
import { Button } from '../../components/ui/button';
import { Textarea } from '../../components/ui/textarea';
import { Input } from '../../components/ui/input';
import { Badge } from '../../components/ui/badge';
import type { NodeConfig } from './types';

interface NodeConfigPanelProps {
  config: NodeConfig;
  onChange: (config: NodeConfig) => void;
  disabled?: boolean;
}

export function NodeConfigPanel({ config, onChange, disabled }: NodeConfigPanelProps) {
  const [showAdvanced, setShowAdvanced] = useState(false);

  const update = <K extends keyof NodeConfig>(key: K, value: NodeConfig[K]) => {
    onChange({ ...config, [key]: value });
  };

  return (
    <div className="space-y-5">
      {/* System Prompt */}
      <div className="space-y-2">
        <label className="text-xs font-semibold text-zinc-300 flex items-center gap-1.5">
          <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
          系统提示词
        </label>
        <Textarea
          value={config.system_prompt}
          onChange={(e) => update('system_prompt', e.target.value)}
          disabled={disabled}
          placeholder="定义这个节点的任务指令..."
          className="bg-zinc-800 border-zinc-800 text-zinc-100 text-sm min-h-[140px] resize-y placeholder:text-zinc-500"
        />
      </div>

      {/* Model */}
      <div className="space-y-2">
        <label className="text-xs font-semibold text-zinc-300">模型</label>
        <Input
          value={config.model ?? ''}
          onChange={(e) => update('model', e.target.value || undefined)}
          disabled={disabled}
          placeholder="留空则继承全局配置"
          className="bg-zinc-800 border-zinc-800 text-zinc-100 text-sm h-10 placeholder:text-zinc-500"
        />
      </div>

      {/* Advanced Toggle */}
      <Button
        variant="ghost"
        size="sm"
        className="w-full justify-start text-xs text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800/50 h-9 px-3 rounded-lg"
        onClick={() => setShowAdvanced(!showAdvanced)}
      >
        {showAdvanced ? <ChevronDown className="w-3.5 h-3.5 mr-2" /> : <ChevronRight className="w-3.5 h-3.5 mr-2" />}
        <Settings2 className="w-3.5 h-3.5 mr-2" />
        高级配置
        {(config.tools || config.mcp_servers || config.skills) && (
          <Badge className="ml-auto text-[9px] bg-indigo-500/15 text-indigo-400 border border-indigo-500/30">已配置</Badge>
        )}
      </Button>

      {showAdvanced && (
        <div className="space-y-4 pl-4 border-l-2 border-zinc-800">
          {/* Tools */}
          <div className="space-y-2">
            <label className="text-[11px] font-semibold text-zinc-400">工具白名单</label>
            <Input
              value={config.tools?.join(', ') ?? ''}
              onChange={(e) => {
                const v = e.target.value.trim();
                update('tools', v ? v.split(',').map(s => s.trim()).filter(Boolean) : undefined);
              }}
              disabled={disabled}
              placeholder="Bash, Read, WebSearch（逗号分隔）"
              className="bg-zinc-800 border-zinc-800 text-zinc-100 text-xs h-9 placeholder:text-zinc-500"
            />
          </div>

          {/* MCP Servers */}
          <div className="space-y-2">
            <label className="text-[11px] font-semibold text-zinc-400">MCP 服务器</label>
            <Input
              value={config.mcp_servers?.join(', ') ?? ''}
              onChange={(e) => {
                const v = e.target.value.trim();
                update('mcp_servers', v ? v.split(',').map(s => s.trim()).filter(Boolean) : undefined);
              }}
              disabled={disabled}
              placeholder="server-name-1, server-name-2（逗号分隔）"
              className="bg-zinc-800 border-zinc-800 text-zinc-100 text-xs h-9 placeholder:text-zinc-500"
            />
          </div>

          {/* Skills */}
          <div className="space-y-2">
            <label className="text-[11px] font-semibold text-zinc-400">技能</label>
            <Input
              value={config.skills?.join(', ') ?? ''}
              onChange={(e) => {
                const v = e.target.value.trim();
                update('skills', v ? v.split(',').map(s => s.trim()).filter(Boolean) : undefined);
              }}
              disabled={disabled}
              placeholder="skill-name-1（逗号分隔）"
              className="bg-zinc-800 border-zinc-800 text-zinc-100 text-xs h-9 placeholder:text-zinc-500"
            />
          </div>

          {/* Max Turns */}
          <div className="space-y-2">
            <label className="text-[11px] font-semibold text-zinc-400">最大推理轮次</label>
            <Input
              type="number"
              value={config.max_turns ?? 20}
              onChange={(e) => update('max_turns', parseInt(e.target.value) || 20)}
              disabled={disabled}
              min={1}
              max={100}
              className="bg-zinc-800 border-zinc-800 text-zinc-100 text-xs h-9 w-28 placeholder:text-zinc-500"
            />
          </div>
        </div>
      )}
    </div>
  );
}
