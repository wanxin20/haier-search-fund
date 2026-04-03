import { useRef, useEffect, useState, useCallback } from 'react';
import { AlertTriangle, Loader2, ZoomIn, ZoomOut } from 'lucide-react';
import * as pdfjsLib from 'pdfjs-dist';

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

interface PdfPreviewProps {
  data: ArrayBuffer;
  fileName: string;
}

const SCALE_STEP = 0.25;
const SCALE_MIN = 0.5;
const SCALE_MAX = 3;
const DEFAULT_SCALE = 1.2;

export function PdfPreview({ data, fileName }: PdfPreviewProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [pageCount, setPageCount] = useState(0);
  const [scale, setScale] = useState(DEFAULT_SCALE);
  const pdfDocRef = useRef<pdfjsLib.PDFDocumentProxy | null>(null);

  const zoomIn = useCallback(() => setScale((s) => Math.min(SCALE_MAX, s + SCALE_STEP)), []);
  const zoomOut = useCallback(() => setScale((s) => Math.max(SCALE_MIN, s - SCALE_STEP)), []);

  // 加载 PDF 文档
  useEffect(() => {
    if (!data) return;
    setLoading(true);
    setError(null);

    const loadTask = pdfjsLib.getDocument({ data: data.slice(0) });

    loadTask.promise
      .then((doc) => {
        pdfDocRef.current = doc;
        setPageCount(doc.numPages);
        setLoading(false);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'PDF 加载失败');
        setLoading(false);
      });

    return () => {
      loadTask.destroy();
      pdfDocRef.current?.destroy();
      pdfDocRef.current = null;
    };
  }, [data]);

  // 渲染所有页面
  useEffect(() => {
    const doc = pdfDocRef.current;
    const container = containerRef.current;
    if (!doc || !container || pageCount === 0) return;

    let cancelled = false;

    (async () => {
      // 清空旧 canvas
      container.innerHTML = '';

      for (let i = 1; i <= pageCount; i++) {
        if (cancelled) break;
        const page = await doc.getPage(i);
        const viewport = page.getViewport({ scale });

        const canvas = document.createElement('canvas');
        canvas.width = Math.floor(viewport.width * window.devicePixelRatio);
        canvas.height = Math.floor(viewport.height * window.devicePixelRatio);
        canvas.style.width = `${Math.floor(viewport.width)}px`;
        canvas.style.height = `${Math.floor(viewport.height)}px`;
        canvas.style.display = 'block';
        canvas.style.margin = '0 auto 12px';
        canvas.style.boxShadow = '0 1px 6px rgba(0,0,0,0.12)';
        canvas.style.background = '#fff';

        await page.render({ canvas, viewport }).promise;

        if (!cancelled) container.appendChild(canvas);
      }
    })();

    return () => { cancelled = true; };
  }, [pageCount, scale]);

  return (
    <div className="flex flex-col h-full overflow-hidden" style={{ background: '#f0f0f0' }}>
      {/* 顶栏：免责提示 + 缩放 + 页数 */}
      <div
        className="shrink-0 px-3 py-1.5 flex items-center gap-3 text-xs bg-amber-50 text-amber-600"
        style={{ borderBottom: '1px solid rgba(245,158,11,0.15)' }}
      >
        <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
        <span className="flex-1">预览效果仅供参考，请以下载后的原始文件为准</span>
        {pageCount > 0 && (
          <span className="text-zinc-500 shrink-0">{pageCount} 页</span>
        )}
        <div className="flex items-center gap-1 shrink-0">
          <button onClick={zoomOut} disabled={scale <= SCALE_MIN} className="p-0.5 rounded hover:bg-amber-100 disabled:opacity-30">
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <span className="text-[10px] text-zinc-500 w-8 text-center">{Math.round(scale * 100)}%</span>
          <button onClick={zoomIn} disabled={scale >= SCALE_MAX} className="p-0.5 rounded hover:bg-amber-100 disabled:opacity-30">
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {loading && (
        <div className="flex-1 flex items-center justify-center text-zinc-400 text-xs">
          <Loader2 className="w-4 h-4 animate-spin mr-1.5" />
          正在加载 {fileName}...
        </div>
      )}

      {error && (
        <div className="flex-1 flex items-center justify-center gap-2 text-xs text-red-500 px-4">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          {error}
        </div>
      )}

      {/* PDF 页面渲染容器 */}
      <div ref={containerRef} className="flex-1 overflow-auto py-3" />
    </div>
  );
}
