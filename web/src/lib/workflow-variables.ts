/** 工作流指令变量工具 — 与后端 `_VARIABLE_PATTERN` 保持一致 */

export const VARIABLE_PATTERN = /\{\{\s*([\w\u4e00-\u9fa5]+)\s*\}\}/g;

/** 扫描指令列表，返回去重后的变量名列表（按出现顺序） */
export function extractVariables(instructions: { content: string }[]): string[] {
  const seen = new Set<string>();
  const ordered: string[] = [];
  for (const ins of instructions) {
    let m: RegExpExecArray | null;
    const re = new RegExp(VARIABLE_PATTERN.source, 'g');
    while ((m = re.exec(ins.content)) !== null) {
      if (!seen.has(m[1])) {
        seen.add(m[1]);
        ordered.push(m[1]);
      }
    }
  }
  return ordered;
}
