import { useEffect, useState, type ReactNode } from 'react';
import { ChevronDown, Pencil, Loader2 } from 'lucide-react';
import { Button } from '../../components/ui/button';

interface EditableStepCardProps {
  /** 步骤序号（从 0 开始，显示 +1） */
  index: number;
  /** 步骤当前内容 */
  content: string;
  /** 是否允许编辑（用于权限控制，普通用户传 false 不显示编辑按钮） */
  canEdit: boolean;
  /** 保存回调，失败请抛错让卡片恢复编辑态 */
  onSave: (newContent: string) => Promise<void>;
  /** 禁用编辑按钮（如运行中） */
  editDisabled?: boolean;
  /** 折叠/展开态右上角（状态图标、duration 等） */
  rightBadge?: ReactNode;
  /** 展开态 content 下方的额外内容（note、tag 等） */
  children?: ReactNode;
  /** card 外层自定义样式（用于执行态的颜色区分） */
  cardClassName?: string;
  /** 序号徽章样式（用于执行态的颜色区分） */
  indexBadgeClassName?: string;
}

/** 可折叠 + 可编辑的步骤卡片，Detail 和 Execution 两处共用。
 *  折叠态只显示首行预览，展开态显示完整内容 + 编辑按钮。 */
export function EditableStepCard({
  index, content, canEdit, onSave,
  editDisabled, rightBadge, children,
  cardClassName = 'border-zinc-800 bg-zinc-900/30',
  indexBadgeClassName = 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30',
}: EditableStepCardProps) {
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(content);
  const [saving, setSaving] = useState(false);

  // content 从外部变化时（保存成功后 / 外部重新加载），重置草稿
  useEffect(() => { setDraft(content); }, [content]);

  const preview = content.split('\n')[0].slice(0, 60) || '(空指令)';

  const handleSave = async () => {
    if (!draft.trim()) return;
    if (draft === content) { setEditing(false); return; }
    setSaving(true);
    try {
      await onSave(draft);
      setEditing(false);
    } catch { /* 保留编辑态，父层已 toast */ }
    finally { setSaving(false); }
  };

  const handleCancel = () => {
    setDraft(content);
    setEditing(false);
  };

  return (
    <div className={`rounded-xl border transition-all ${cardClassName}`}>
      {/* Header：始终可见，点击切换折叠 */}
      <button
        type="button"
        onClick={() => !editing && setExpanded(e => !e)}
        disabled={editing}
        className="w-full flex items-center gap-3 p-4 text-left disabled:cursor-default"
      >
        <div className={`w-8 h-8 rounded-lg border flex items-center justify-center text-xs font-bold shrink-0 ${indexBadgeClassName}`}>
          {index + 1}
        </div>
        <div className="flex-1 min-w-0">
          {!expanded && (
            <div className="text-sm text-zinc-300 truncate">{preview}{content.length > 60 || content.includes('\n') ? '...' : ''}</div>
          )}
        </div>
        {rightBadge}
        {!editing && (
          <ChevronDown className={`w-4 h-4 text-zinc-500 transition-transform shrink-0 ${expanded ? 'rotate-180' : ''}`} />
        )}
      </button>

      {/* Body：仅展开态可见 */}
      {expanded && (
        <div className="px-4 pb-4 pl-[4.5rem]">
          {editing ? (
            <>
              <textarea
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                rows={Math.min(12, Math.max(3, draft.split('\n').length))}
                className="w-full rounded-lg bg-zinc-950 border border-zinc-700 text-sm text-zinc-100 p-3 resize-y focus:outline-none focus:ring-1 focus:ring-indigo-500"
                autoFocus
              />
              <div className="flex justify-end gap-2 mt-2">
                <Button variant="ghost" size="sm" onClick={handleCancel} disabled={saving} className="text-xs text-zinc-400 hover:text-zinc-200">
                  取消
                </Button>
                <Button size="sm" onClick={handleSave} disabled={saving || !draft.trim()} className="text-xs bg-indigo-600 hover:bg-indigo-700">
                  {saving ? <><Loader2 className="w-3 h-3 mr-1 animate-spin" /> 保存中...</> : '保存'}
                </Button>
              </div>
            </>
          ) : (
            <>
              <div className="text-sm text-zinc-200 whitespace-pre-wrap break-words">{content}</div>
              {children}
              {canEdit && (
                <div className="flex justify-end mt-3">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setEditing(true)}
                    disabled={editDisabled}
                    className="text-xs text-zinc-500 hover:text-indigo-400 h-7"
                  >
                    <Pencil className="w-3 h-3 mr-1" /> 编辑
                  </Button>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
