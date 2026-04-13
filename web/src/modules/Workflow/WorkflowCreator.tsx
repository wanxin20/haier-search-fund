/**
 * WorkflowCreator — 工作流创建/编辑页面
 *
 * 左侧：工作流基本信息 + 节点列表（可排序、添加/删除）
 * 右侧：选中节点的配置面板
 */

import { useState, useCallback } from 'react';
import {
  Plus, Trash2, Save, ArrowLeft,
  ChevronUp, ChevronDown, Loader2, GitMerge,
} from 'lucide-react';
import { Input } from '../../components/ui/input';
import { Textarea } from '../../components/ui/textarea';
import { Button } from '../../components/ui/button';
import { Badge } from '../../components/ui/badge';
import { ScrollArea } from '../../components/ui/scroll-area';
import { NodeConfigPanel } from './NodeConfigPanel';
import { createCloudWorkflow } from '../../lib/cloud-api';
import { useProjectContext } from '../../contexts/ProjectContext';
import type { NodeConfig } from './types';

interface EditableNode {
  id: string;
  name: string;
  config: NodeConfig;
}

function nextNodeId(): string {
  return crypto.randomUUID();
}

function createEmptyNode(): EditableNode {
  return {
    id: nextNodeId(),
    name: '',
    config: { system_prompt: '' },
  };
}

interface WorkflowCreatorProps {
  onBack: () => void;
  onCreated: () => void;
}

export function WorkflowCreator({ onBack, onCreated }: WorkflowCreatorProps) {
  const { activeProject } = useProjectContext();
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [nodes, setNodes] = useState<EditableNode[]>([createEmptyNode()]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedNode = nodes[activeIndex];

  // ── 节点操作 ──

  const addNode = useCallback(() => {
    setNodes(prev => {
      setActiveIndex(prev.length);
      return [...prev, createEmptyNode()];
    });
  }, []);

  const removeNode = useCallback((index: number) => {
    setNodes(prev => {
      if (prev.length <= 1) return prev;
      const next = prev.filter((_, i) => i !== index);
      setActiveIndex(ai => Math.min(ai, next.length - 1));
      return next;
    });
  }, []);

  const moveNode = useCallback((index: number, direction: -1 | 1) => {
    setNodes(prev => {
      const target = index + direction;
      if (target < 0 || target >= prev.length) return prev;
      const copy = [...prev];
      [copy[index], copy[target]] = [copy[target], copy[index]];
      setActiveIndex(target);
      return copy;
    });
  }, []);

  const updateNodeName = useCallback((index: number, newName: string) => {
    setNodes(prev => prev.map((n, i) => i === index ? { ...n, name: newName } : n));
  }, []);

  const updateNodeConfig = useCallback((index: number, config: NodeConfig) => {
    setNodes(prev => prev.map((n, i) => i === index ? { ...n, config } : n));
  }, []);

  // ── 保存 ──

  const handleSave = useCallback(async () => {
    if (!name.trim()) { setError('请输入工作流名称'); return; }
    if (!activeProject) { setError('请先选择项目'); return; }
    if (nodes.some(n => !n.name.trim())) { setError('所有节点必须有名称'); return; }
    if (nodes.some(n => !n.config.system_prompt.trim())) { setError('所有节点必须有系统提示词'); return; }

    setSaving(true);
    setError(null);
    try {
      await createCloudWorkflow({
        project_id: activeProject.id,
        name: name.trim(),
        description: description.trim() || undefined,
        steps: nodes.map(n => ({
          id: n.id,
          name: n.name,
          action: 'agent',
          params: null,
          system_prompt: n.config.system_prompt,
          model: n.config.model,
          tools: n.config.tools,
          mcp_servers: n.config.mcp_servers,
          skills: n.config.skills,
          max_turns: n.config.max_turns,
        })),
      });
      onCreated();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '保存失败');
    } finally {
      setSaving(false);
    }
  }, [name, description, nodes, activeProject, onCreated]);

  return (
    <div className="flex h-full bg-zinc-950 overflow-hidden">
      {/* ── 左侧：基本信息 + 节点列表 ── */}
      <div className="w-[400px] border-r border-zinc-800 flex flex-col bg-zinc-900/50">
        {/* 头部 */}
        <div className="p-4 border-b border-zinc-800 bg-zinc-900 flex items-center justify-between">
          <Button variant="ghost" size="sm" onClick={onBack} className="h-8 px-3 text-zinc-400 hover:text-zinc-100">
            <ArrowLeft className="w-3.5 h-3.5 mr-1.5" /> 返回
          </Button>
          <Button
            size="sm"
            onClick={handleSave}
            disabled={saving}
            className="bg-indigo-600 hover:bg-indigo-700 text-white h-8 px-4 text-xs"
          >
            {saving ? <Loader2 className="w-3 h-3 mr-1.5 animate-spin" /> : <Save className="w-3 h-3 mr-1.5" />}
            保存工作流
          </Button>
        </div>

        <ScrollArea className="flex-1">
          <div className="p-5 space-y-5">
            {/* 基本信息 */}
            <div className="space-y-4">
              <div className="space-y-2">
                <label className="text-xs font-semibold text-zinc-300">工作流名称 *</label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="例如：产业分析工作流"
                  className="bg-zinc-800 border-zinc-800 text-zinc-100 h-10 placeholder:text-zinc-500"
                />
              </div>
              <div className="space-y-2">
                <label className="text-xs font-semibold text-zinc-300">描述</label>
                <Textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="简要描述工作流的用途..."
                  className="bg-zinc-800 border-zinc-800 text-zinc-100 text-sm min-h-[72px] resize-none placeholder:text-zinc-500"
                />
              </div>
            </div>

            {/* 分隔线 */}
            <div className="border-t border-zinc-800" />

            {/* 节点列表 */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold text-zinc-300">节点列表 ({nodes.length})</span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={addNode}
                  className="h-7 px-2.5 text-xs text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10"
                >
                  <Plus className="w-3.5 h-3.5 mr-1" /> 添加节点
                </Button>
              </div>

              <div className="space-y-2">
                {nodes.map((node, i) => (
                  <div
                    key={node.id}
                    onClick={() => setActiveIndex(i)}
                    className={`group flex items-center gap-2.5 p-3 rounded-xl cursor-pointer transition-all ${
                      activeIndex === i
                        ? 'bg-indigo-500/10 border border-indigo-500/30 shadow-sm'
                        : 'bg-zinc-800/50 border border-zinc-800 hover:bg-zinc-800 hover:border-zinc-700'
                    }`}
                  >
                    {/* 排序 */}
                    <div className="flex flex-col gap-0 shrink-0">
                      <button
                        onClick={(e) => { e.stopPropagation(); moveNode(i, -1); }}
                        disabled={i === 0}
                        className="text-zinc-500 hover:text-zinc-200 disabled:opacity-20 p-0.5"
                      >
                        <ChevronUp className="w-3 h-3" />
                      </button>
                      <button
                        onClick={(e) => { e.stopPropagation(); moveNode(i, 1); }}
                        disabled={i === nodes.length - 1}
                        className="text-zinc-500 hover:text-zinc-200 disabled:opacity-20 p-0.5"
                      >
                        <ChevronDown className="w-3 h-3" />
                      </button>
                    </div>

                    {/* 序号 */}
                    <div className={`w-7 h-7 rounded-lg flex items-center justify-center text-xs font-bold shrink-0 ${
                      activeIndex === i
                        ? 'bg-indigo-500/20 text-indigo-400 border border-indigo-500/30'
                        : 'bg-zinc-800 text-zinc-400 border border-zinc-700'
                    }`}>
                      {i + 1}
                    </div>

                    {/* 名称输入 */}
                    <Input
                      value={node.name}
                      onChange={(e) => updateNodeName(i, e.target.value)}
                      onClick={(e) => e.stopPropagation()}
                      placeholder={`节点 ${i + 1} 名称`}
                      className="bg-transparent border-none text-sm text-zinc-100 h-7 px-1 focus-visible:ring-0 focus-visible:ring-offset-0 placeholder:text-zinc-500"
                    />

                    {/* 状态 */}
                    {node.config.system_prompt ? (
                      <Badge className="text-[9px] bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 shrink-0">已配</Badge>
                    ) : (
                      <Badge variant="outline" className="text-[9px] text-zinc-500 border-zinc-700 shrink-0">未配</Badge>
                    )}

                    {/* 删除 */}
                    {nodes.length > 1 && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-6 w-6 p-0 text-zinc-600 hover:text-red-400 opacity-0 group-hover:opacity-100 shrink-0"
                        onClick={(e) => { e.stopPropagation(); removeNode(i); }}
                      >
                        <Trash2 className="w-3 h-3" />
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* 错误提示 */}
            {error && (
              <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-400">
                {error}
              </div>
            )}
          </div>
        </ScrollArea>
      </div>

      {/* ── 右侧：选中节点的配置面板 ── */}
      <div className="flex-1 flex flex-col bg-zinc-950">
        <div className="h-14 border-b border-zinc-800 flex items-center px-6 bg-zinc-900 shrink-0">
          <GitMerge className="w-4 h-4 text-indigo-400 mr-2.5" />
          <span className="text-sm font-semibold text-zinc-100">
            {selectedNode?.name || `节点 ${activeIndex + 1}`}
          </span>
          <span className="text-xs text-zinc-500 ml-2">— 配置</span>
        </div>

        <ScrollArea className="flex-1">
          <div className="max-w-2xl mx-auto p-8">
            {selectedNode ? (
              <div className="p-6 rounded-2xl bg-zinc-900/50 border border-zinc-800">
                <NodeConfigPanel
                  config={selectedNode.config}
                  onChange={(cfg) => updateNodeConfig(activeIndex, cfg)}
                />
              </div>
            ) : (
              <div className="text-center text-zinc-500 py-20">选择一个节点进行配置</div>
            )}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
