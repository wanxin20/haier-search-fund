import { useRef, useEffect, useState } from 'react';
import { renderAsync } from 'docx-preview';
import { AlertTriangle, Loader2 } from 'lucide-react';

interface DocxPreviewProps {
  /** .docx 文件的原始二进制数据 */
  data: ArrayBuffer;
  fileName: string;
}

/**
 * 使用 docx-preview 在前端直接渲染 .docx 文件。
 * 保留标题、表格、列表、字体样式等格式，呈现类似 A4 纸张的预览效果。
 */
export function DocxPreview({ data, fileName }: DocxPreviewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !data) return;

    setLoading(true);
    setError(null);

    renderAsync(data, el, undefined, {
      className: 'docx-preview-body',
      inWrapper: true,
      ignoreWidth: false,
      ignoreHeight: false,
      renderHeaders: true,
      renderFooters: true,
      renderFootnotes: true,
    })
      .then(() => setLoading(false))
      .catch((err) => {
        setError(err instanceof Error ? err.message : '文档渲染失败');
        setLoading(false);
      });

    return () => {
      el.innerHTML = '';
    };
  }, [data]);

  return (
    <div className="flex-1 flex flex-col overflow-hidden min-h-0" style={{ background: '#fff' }}>
      {/* 免责提示 */}
      <div
        className="px-3 py-2 text-xs text-amber-600 bg-amber-50 flex items-center gap-1.5"
        style={{ borderBottom: '1px solid rgba(245,158,11,0.15)' }}
      >
        <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
        预览效果仅供参考，可能与实际文件存在差异，请以下载后的原始文件为准
      </div>

      {loading && (
        <div className="flex items-center justify-center py-10 text-zinc-400 text-xs">
          <Loader2 className="w-4 h-4 animate-spin mr-1.5" />
          正在渲染 {fileName}...
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 px-4 py-3 text-xs text-red-500">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          {error}
        </div>
      )}

      {/* docx-preview 渲染容器 */}
      <div ref={containerRef} className="docx-preview-container flex-1 overflow-auto min-h-0" />
    </div>
  );
}
