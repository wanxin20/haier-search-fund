import { memo } from 'react';
import { CheckCircle2, Circle, Loader2, ListChecks } from 'lucide-react';
import type { TodoItem } from '../hooks/agentTypes';

interface TodoListProps {
  todos: TodoItem[];
}

const STATUS_ICON: Record<TodoItem['status'], React.ReactNode> = {
  completed: <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />,
  in_progress: <Loader2 className="w-4 h-4 text-indigo-400 animate-spin shrink-0" />,
  pending: <Circle className="w-4 h-4 text-zinc-400 shrink-0" />,
};

export const TodoList = memo(function TodoList({ todos }: TodoListProps) {
  if (todos.length === 0) return null;

  const done = todos.reduce((n, t) => n + (t.status === 'completed' ? 1 : 0), 0);

  return (
    <div
      className="rounded-xl overflow-hidden"
      style={{ background: 'rgba(77,108,248,0.04)', border: '1px solid rgba(77,108,248,0.12)' }}
    >
      <div className="flex items-center gap-2 px-3 py-2 text-xs text-zinc-500">
        <ListChecks className="w-3.5 h-3.5 text-indigo-400" />
        <span>任务清单</span>
        <span className="ml-auto text-zinc-400">{done}/{todos.length}</span>
      </div>
      <div className="border-t" style={{ borderColor: 'rgba(77,108,248,0.08)' }}>
        {todos.map((todo) => (
          <div
            key={todo.id}
            className="flex items-center gap-3 px-3 py-2 text-sm"
            style={{ borderBottom: '1px solid rgba(77,108,248,0.05)' }}
          >
            {STATUS_ICON[todo.status]}
            <span
              className={
                todo.status === 'completed'
                  ? 'text-zinc-400 line-through'
                  : todo.status === 'in_progress'
                    ? 'text-indigo-600 font-medium'
                    : 'text-zinc-600'
              }
            >
              {todo.content}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
});
