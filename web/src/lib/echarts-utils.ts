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

/** 将层级式产业图谱（l1_categories → l2_segments → l3_nodes）转为 ECharts graph option */
export function hierarchyGraphToEchartsOption(raw: Record<string, unknown>): Record<string, unknown> {
  const L1_COLOR = '#e74c3c';
  const L2_COLOR = '#f39c12';
  const L3_COLOR = '#3498db';

  const categories = [
    { name: '一级行业', itemStyle: { color: L1_COLOR } },
    { name: '二级环节', itemStyle: { color: L2_COLOR } },
    { name: '三级细分', itemStyle: { color: L3_COLOR } },
  ];

  const data: Record<string, unknown>[] = [];
  const links: Record<string, unknown>[] = [];
  const l1List = raw.l1_categories as Record<string, unknown>[];

  const rootName = String(raw.industry ?? '产业');
  data.push({ name: rootName, category: 0, symbolSize: 70, value: rootName, draggable: true });

  for (const l1 of l1List) {
    const l1Name = String(l1.name ?? '');
    data.push({
      name: l1Name, category: 0, symbolSize: 55, draggable: true,
      value: l1.value_share_pct != null ? `占比 ${l1.value_share_pct}%` : l1Name,
    });
    links.push({ source: rootName, target: l1Name, value: '包含' });

    const l2List = Array.isArray(l1.l2_segments) ? (l1.l2_segments as Record<string, unknown>[]) : [];
    for (const l2 of l2List) {
      const l2Name = String(l2.name ?? '');
      data.push({
        name: l2Name, category: 1, symbolSize: 40, draggable: true,
        value: l2.market_size_yi != null ? `${l2.market_size_yi}亿 | CAGR ${l2.cagr_pct ?? '?'}%` : l2Name,
      });
      links.push({ source: l1Name, target: l2Name, value: '包含' });

      const l3List = Array.isArray(l2.l3_nodes) ? (l2.l3_nodes as Record<string, unknown>[]) : [];
      for (const l3 of l3List) {
        const l3Name = String(l3.name ?? '');
        data.push({
          name: l3Name, category: 2, symbolSize: 28, draggable: true,
          value: l3.market_size_yi != null ? `${l3.market_size_yi}亿` : l3Name,
        });
        links.push({ source: l2Name, target: l3Name, value: '细分' });
      }
    }
  }

  return {
    title: { text: `${rootName} 产业图谱`, left: 'center', textStyle: { color: '#e4e4e7' } },
    tooltip: { trigger: 'item' },
    legend: { data: categories.map((c) => c.name), textStyle: { color: '#a1a1aa' }, top: 'bottom' },
    series: [{
      type: 'graph',
      layout: 'force',
      roam: true,
      draggable: true,
      label: { show: true, color: '#e4e4e7', fontSize: 11 },
      edgeLabel: { show: true, formatter: '{c}', fontSize: 9, color: '#a1a1aa' },
      force: { repulsion: 400, gravity: 0.05, edgeLength: [60, 180] },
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
    // 路径 4：层级式产业图谱（l1_categories → l2_segments → l3_nodes）
    if (Array.isArray(parsed.l1_categories)) {
      return hierarchyGraphToEchartsOption(parsed as Record<string, unknown>);
    }
  } catch { /* not valid JSON */ }
  return null;
}
