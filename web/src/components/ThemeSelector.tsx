import { Check } from 'lucide-react';
import { useTheme, type ThemeOption } from '../hooks/useTheme';

function ThemeCard({ option, isActive, onSelect }: {
  option: ThemeOption;
  isActive: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      onClick={onSelect}
      className={`relative w-full p-3 rounded-lg border transition-all text-left ${
        isActive
          ? 'border-indigo-500 ring-1 ring-indigo-500'
          : 'border-zinc-700 hover:border-zinc-600'
      }`}
    >
      {isActive && (
        <div className="absolute top-2 right-2 w-5 h-5 rounded-full bg-indigo-600 flex items-center justify-center">
          <Check className="w-3 h-3 text-white" />
        </div>
      )}

      {/* Color preview */}
      <div className="flex gap-2 mb-2">
        <div
          className="w-8 h-8 rounded-md border border-zinc-700"
          style={{ backgroundColor: option.preview.bg }}
        />
        <div
          className="w-8 h-8 rounded-md"
          style={{ backgroundColor: option.preview.accent }}
        />
        <div
          className="w-8 h-8 rounded-md border border-zinc-700 flex items-center justify-center"
          style={{ backgroundColor: option.preview.bg }}
        >
          <span className="text-xs font-bold" style={{ color: option.preview.text }}>
            Aa
          </span>
        </div>
      </div>

      <div className="text-sm font-medium text-zinc-200">{option.name}</div>
      <div className="text-xs text-zinc-400 mt-0.5">{option.description}</div>
    </button>
  );
}

export function ThemeSelector() {
  const { theme, setTheme, themes } = useTheme();

  return (
    <div className="space-y-3">
      <h3 className="text-sm font-medium text-zinc-300 px-1">主题</h3>
      <div className="grid grid-cols-1 gap-2">
        {themes.map((t) => (
          <div key={t.id}>
            <ThemeCard
              option={t}
              isActive={theme === t.id}
              onSelect={() => setTheme(t.id)}
            />
          </div>
        ))}
      </div>
    </div>
  );
}
