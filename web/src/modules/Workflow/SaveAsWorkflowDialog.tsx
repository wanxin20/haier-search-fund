/**
 * SaveAsWorkflowDialog — 从当前对话一键录制为工作流的弹窗
 *
 * 流程：打开弹窗 → 自动调用提炼接口 → 展示可编辑指令列表 → 命名保存
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Loader2, Save, Plus, Trash2, ChevronUp, ChevronDown,
  FileWarning, Wand2, RotateCcw,
} from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '../../components/ui/dialog';
import { Input } from '../../components/ui/input';
import { Textarea } from '../../components/ui/textarea';
import { Button } from '../../components/ui/button';
import { extractInstructionsFromSession } from '../../lib/api';
import { createCloudWorkflow } from '../../lib/cloud-api';
import { useProjectContext } from '../../contexts/ProjectContext';

interface EditableInstruction {
  id: string;
  content: string;
  note: string;
  requires_attachment: boolean;
}

interface EditableVariable {
  key: string;
  question: string;
  default: string;
  hint: string;
}

interface SaveAsWorkflowDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  sessionId: string | null;
}

export function SaveAsWorkflowDialog({ open, onOpenChange, sessionId }: SaveAsWorkflowDialogProps) {
  const { activeProject } = useProjectContext();
  const [extracting, setExtracting] = useState(false);
  const [instructions, setInstructions] = useState<EditableInstruction[]>([]);
  const [variables, setVariables] = useState<EditableVariable[]>([]);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // 记录上次提炼成功的 sessionId。同一 session 再次打开不重置，保留用户编辑
  const lastExtractedSessionRef = useRef<string | null>(null);

  const runExtract = useCallback(async () => {
    if (!sessionId) return;
    setExtracting(true);
    setError(null);
    try {
      const res = await extractInstructionsFromSession(sessionId);
      setInstructions(res.instructions.map(ins => ({
        id: ins.id,
        content: ins.content,
        note: ins.note ?? '',
        requires_attachment: ins.requires_attachment ?? false,
      })));
      setVariables(res.variables.map(v => ({
        key: v.key,
        question: v.question,
        default: v.default ?? '',
        hint: v.hint ?? '',
      })));
      lastExtractedSessionRef.current = sessionId;
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '提炼失败');
    } finally {
      setExtracting(false);
    }
  }, [sessionId]);

  // 同一 session 再次打开：保留上次编辑的结果；换了 session：清空并重新提炼
  useEffect(() => {
    if (!open) return;
    if (lastExtractedSessionRef.current === sessionId && sessionId !== null) {
      return;
    }
    setInstructions([]);
    setVariables([]);
    setName('');
    setDescription('');
    setError(null);
    runExtract();
  }, [open, sessionId, runExtract]);

  const handleReExtract = useCallback(() => {
    const hasEdits =
      name.trim() ||
      description.trim() ||
      instructions.some(i => i.content.trim() || i.note.trim()) ||
      variables.some(v => v.question.trim() || v.default.trim());
    if (hasEdits && !window.confirm('重新提炼会覆盖当前编辑内容，确定继续？')) return;
    setInstructions([]);
    setVariables([]);
    setError(null);
    runExtract();
  }, [name, description, instructions, variables, runExtract]);

  const updateVariable = useCallback((i: number, patch: Partial<EditableVariable>) => {
    setVariables(prev => prev.map((v, j) => j === i ? { ...v, ...patch } : v));
  }, []);

  const removeVariable = useCallback((i: number) => {
    setVariables(prev => prev.filter((_, j) => j !== i));
  }, []);

  const update = useCallback((i: number, patch: Partial<EditableInstruction>) => {
    setInstructions(prev => prev.map((ins, j) => j === i ? { ...ins, ...patch } : ins));
  }, []);

  const add = useCallback(() => {
    setInstructions(prev => [...prev, {
      id: crypto.randomUUID(),
      content: '',
      note: '',
      requires_attachment: false,
    }]);
  }, []);

  const remove = useCallback((i: number) => {
    setInstructions(prev => prev.filter((_, j) => j !== i));
  }, []);

  const move = useCallback((i: number, direction: -1 | 1) => {
    setInstructions(prev => {
      const target = i + direction;
      if (target < 0 || target >= prev.length) return prev;
      const copy = [...prev];
      [copy[i], copy[target]] = [copy[target], copy[i]];
      return copy;
    });
  }, []);

  const handleSave = useCallback(async () => {
    if (!name.trim()) { setError('请输入工作流名称'); return; }
    if (instructions.length === 0) { setError('至少需要一条指令'); return; }
    if (instructions.some(i => !i.content.trim())) { setError('所有指令必须有内容'); return; }
    if (variables.some(v => !v.question.trim())) { setError('所有变量必须填写提问文案'); return; }

    setSaving(true);
    setError(null);
    try {
      await createCloudWorkflow({
        name: name.trim(),
        description: description.trim() || undefined,
        steps: instructions.map((ins, idx) => ({
          id: ins.id,
          order: idx,
          content: ins.content,
          note: ins.note || undefined,
          requires_attachment: ins.requires_attachment,
        })),
        variables: variables.map(v => ({
          key: v.key.trim(),
          question: v.question.trim(),
          default: v.default.trim() || undefined,
          hint: v.hint.trim() || undefined,
        })),
        source_session_id: sessionId ?? undefined,
        // 记录录制时所在的项目，供跨项目运行时告警
        source_project_id: activeProject?.id,
      });
      onOpenChange(false);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '保存失败');
    } finally {
      setSaving(false);
    }
  }, [activeProject?.id, name, description, instructions, variables, sessionId, onOpenChange]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl sm:max-w-2xl w-[calc(100vw-2rem)] h-[min(85vh,720px)] p-0 overflow-hidden bg-zinc-950 border border-zinc-800 gap-0 grid-rows-[auto_1fr_auto]">
        <DialogHeader className="p-4 border-b border-zinc-800 bg-zinc-900/50">
          <DialogTitle className="flex items-center gap-2 text-zinc-100">
            <Wand2 className="w-4 h-4 text-indigo-400" />
            录制为工作流
          </DialogTitle>
        </DialogHeader>

        <div className="overflow-y-auto min-h-0">
          <div className="p-5 space-y-4">
            {extracting ? (
              <div className="py-12 text-center text-zinc-400">
                <Loader2 className="w-6 h-6 mx-auto mb-3 animate-spin text-indigo-400" />
                <p className="text-sm">正在从对话中提炼指令...</p>
                <p className="text-xs text-zinc-600 mt-1">最长 2 分钟</p>
              </div>
            ) : (
              <>
                <div className="space-y-3">
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-zinc-300">工作流名称 *</label>
                    <Input
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="例如：产业分析流程"
                      className="bg-zinc-800 border-zinc-800 text-zinc-100 h-9 placeholder:text-zinc-500"
                    />
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-zinc-300">描述</label>
                    <Textarea
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      placeholder="简要描述这个工作流..."
                      className="bg-zinc-800 border-zinc-800 text-zinc-100 text-sm min-h-[56px] resize-none placeholder:text-zinc-500"
                    />
                  </div>
                </div>

                <div className="border-t border-zinc-800" />

                {/* 参数化变量（运行前用户填写） */}
                {variables.length > 0 && (
                  <>
                    <div>
                      <div className="flex items-center justify-between mb-2">
                        <div>
                          <span className="text-xs font-semibold text-zinc-300">参数化变量 ({variables.length})</span>
                          <p className="text-[11px] text-zinc-500 mt-0.5">
                            运行前会以表单形式让用户填写。默认值来自原对话中用户的选择。
                          </p>
                        </div>
                      </div>
                      <div className="space-y-2">
                        {variables.map((v, i) => (
                          <div key={v.key + '_' + i} className="p-3 rounded-lg bg-zinc-900/50 border border-zinc-800">
                            <div className="flex items-start gap-2">
                              <div className="flex-1 min-w-0 space-y-1.5">
                                <div className="flex items-center gap-2">
                                  <code className="text-[11px] text-indigo-400 bg-zinc-800 px-1.5 py-0.5 rounded shrink-0">
                                    {`{{${v.key}}}`}
                                  </code>
                                </div>
                                <Input
                                  value={v.question}
                                  onChange={(e) => updateVariable(i, { question: e.target.value })}
                                  placeholder="提问（面向用户，运行时作为 label）"
                                  className="bg-zinc-800 border-zinc-800 text-zinc-100 text-xs h-8 placeholder:text-zinc-500"
                                />
                                <Input
                                  value={v.default}
                                  onChange={(e) => updateVariable(i, { default: e.target.value })}
                                  placeholder="默认值（运行时预填，可空）"
                                  className="bg-zinc-800 border-zinc-800 text-zinc-300 text-xs h-8 placeholder:text-zinc-500"
                                />
                              </div>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => removeVariable(i)}
                                className="h-6 w-6 p-0 text-zinc-600 hover:text-red-400 shrink-0"
                                title="删除该变量（不会移除指令中的 {{占位符}}）"
                              >
                                <Trash2 className="w-3 h-3" />
                              </Button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                    <div className="border-t border-zinc-800" />
                  </>
                )}

                <div>
                  <div className="flex items-center justify-between mb-2">
                    <div>
                      <span className="text-xs font-semibold text-zinc-300">指令序列 ({instructions.length})</span>
                      <p className="text-[11px] text-zinc-500 mt-0.5">
                        用 <code className="text-indigo-400 bg-zinc-800 px-1 rounded">{'{{变量}}'}</code> 标记可替换实体
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={handleReExtract}
                        disabled={extracting || !sessionId}
                        className="h-7 px-2 text-xs text-zinc-400 hover:text-indigo-300 hover:bg-indigo-500/10"
                        title="从当前对话重新提炼（会覆盖当前编辑）"
                      >
                        <RotateCcw className="w-3 h-3 mr-1" /> 重新提炼
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={add}
                        className="h-7 px-2 text-xs text-indigo-400 hover:text-indigo-300 hover:bg-indigo-500/10"
                      >
                        <Plus className="w-3 h-3 mr-1" /> 添加
                      </Button>
                    </div>
                  </div>

                  {instructions.length === 0 ? (
                    <div className="p-6 text-center text-zinc-500 rounded-lg border border-dashed border-zinc-800 text-xs">
                      提炼结果为空，可手动添加指令
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {instructions.map((ins, i) => (
                        <div key={ins.id} className="p-3 rounded-lg bg-zinc-900/50 border border-zinc-800">
                          <div className="flex items-start gap-2">
                            <div className="flex flex-col shrink-0">
                              <button
                                onClick={() => move(i, -1)}
                                disabled={i === 0}
                                className="text-zinc-600 hover:text-zinc-300 disabled:opacity-20 p-0.5"
                              >
                                <ChevronUp className="w-3 h-3" />
                              </button>
                              <button
                                onClick={() => move(i, 1)}
                                disabled={i === instructions.length - 1}
                                className="text-zinc-600 hover:text-zinc-300 disabled:opacity-20 p-0.5"
                              >
                                <ChevronDown className="w-3 h-3" />
                              </button>
                            </div>
                            <div className="w-6 h-6 rounded bg-indigo-500/15 text-indigo-400 border border-indigo-500/30 flex items-center justify-center text-[11px] font-bold shrink-0">
                              {i + 1}
                            </div>
                            <div className="flex-1 space-y-1.5 min-w-0">
                              <Textarea
                                value={ins.content}
                                onChange={(e) => update(i, { content: e.target.value })}
                                placeholder="指令内容..."
                                className="bg-zinc-800 border-zinc-800 text-zinc-100 text-xs min-h-[56px] resize-y placeholder:text-zinc-500"
                              />
                              <Input
                                value={ins.note}
                                onChange={(e) => update(i, { note: e.target.value })}
                                placeholder="备注（可选）"
                                className="bg-transparent border-zinc-800 text-zinc-400 text-[11px] h-7 placeholder:text-zinc-600"
                              />
                              {ins.requires_attachment && (
                                <div className="flex items-center gap-1 text-[10px] text-amber-400">
                                  <FileWarning className="w-3 h-3" /> 依赖附件
                                </div>
                              )}
                            </div>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => remove(i)}
                              className="h-6 w-6 p-0 text-zinc-600 hover:text-red-400 shrink-0"
                            >
                              <Trash2 className="w-3 h-3" />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {error && (
                  <div className="p-2.5 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-400">
                    {error}
                  </div>
                )}
              </>
            )}
          </div>
        </div>

        <DialogFooter className="border-t border-zinc-800 bg-zinc-900/50 p-3">
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={saving}
            className="h-9 px-4 text-xs border-zinc-700 text-zinc-300 hover:bg-zinc-800"
          >
            取消
          </Button>
          <Button
            onClick={handleSave}
            disabled={saving || extracting || instructions.length === 0}
            className="bg-indigo-600 hover:bg-indigo-700 text-white h-9 px-4 text-xs"
          >
            {saving ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <Save className="w-3.5 h-3.5 mr-1.5" />}
            保存工作流
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
