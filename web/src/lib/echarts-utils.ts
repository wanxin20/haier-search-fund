/**
 * 图表 JSON 检测与转换 + 共享文件类型常量 — 供结果区和项目文件区复用。
 */

/** 图片扩展名（不含点号），供构造正则共享 */
export const IMAGE_EXTS = 'png|jpg|jpeg|gif|webp|bmp|svg|ico';
export const IMAGE_RE = new RegExp(`\\.(${IMAGE_EXTS})$`, 'i');

/** 将自定义图谱格式（顶层 nodes+edges）转为标准 ECharts graph option */
export function graphDataToEchartsOption(raw: Record<string, unknown>): Record<string, unknown> {
  const rawCats = Array.isArray(raw.categories) ? (raw.categories as Record<string, unknown>[]) : [];
  const rawNodes = Array.isArray(raw.nodes) ? (raw.nodes as Record<string, unknown>[]) : [];
  const rawEdges = Array.isArray(raw.edges) ? (raw.edges as Record<string, unknown>[]) : [];

  const idToName = new Map<string, string>();
  for (const n of rawNodes) {
    if (n.id && n.name) idToName.set(String(n.id), String(n.name));
  }

  const categories = rawCats.map((c) => ({
    name: c.name,
    ...(c.color ? { itemStyle: { color: c.color } } : {}),
  }));

  const data = rawNodes.map((n) => ({
    name: String(n.name ?? n.id ?? ''),
    category: n.category,
    symbolSize: n.symbolSize ?? 40,
    value: n.value,
    draggable: n.draggable ?? true,
    ...(n.label && typeof n.label === 'object' ? { label: n.label } : {}),
  }));

  const links = rawEdges.map((e) => ({
    source: idToName.get(String(e.source)) ?? String(e.source),
    target: idToName.get(String(e.target)) ?? String(e.target),
    value: e.label ?? e.value,
    ...(e.lineStyle && typeof e.lineStyle === 'object' ? { lineStyle: e.lineStyle } : {}),
  }));

  return {
    ...(typeof raw.title === 'string'
      ? { title: { text: raw.title, left: 'center', textStyle: { color: '#e4e4e7' } } }
      : {}),
    tooltip: { trigger: 'item' },
    legend: {
      data: categories.map((c) => c.name),
      textStyle: { color: '#a1a1aa' },
      top: 'bottom',
    },
    series: [{
      type: 'graph',
      layout: 'force',
      roam: true,
      draggable: true,
      label: { show: true, color: '#e4e4e7', fontSize: 11 },
      edgeLabel: { show: true, formatter: '{c}', fontSize: 9, color: '#a1a1aa' },
      force: { repulsion: 300, gravity: 0.1, edgeLength: [80, 200] },
      categories,
      data,
      links,
    }],
  };
}

/**
 * 从 JSON 字符串中检测 ECharts option，返回可直接渲染的 option 对象。
 * 返回 null 表示非图表数据。
 */
export function detectEchartsOption(jsonStr: string): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(jsonStr);
    if (!parsed || typeof parsed !== 'object') return null;
    // 路径 1：标准 _artifact 信封
    if (parsed._artifact === 'echarts' && parsed.option) {
      return parsed.option as Record<string, unknown>;
    }
    // 路径 2：原生 ECharts option（含 series 数组）
    if (Array.isArray(parsed.series)) {
      return parsed as Record<string, unknown>;
    }
    // 路径 3：自定义图谱格式（nodes + edges）
    if (Array.isArray(parsed.nodes) && Array.isArray(parsed.edges)) {
      return graphDataToEchartsOption(parsed as Record<string, unknown>);
    }
  } catch { /* not valid JSON */ }
  return null;
}
