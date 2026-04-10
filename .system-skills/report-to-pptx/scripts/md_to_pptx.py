# -*- coding: utf-8 -*-
"""Markdown 行业分析报告 → PPTX 转换工具。

从 Markdown 文件动态读取内容并生成专业 PowerPoint 演示文稿。
不在代码中硬编码任何报告文本。

使用方式：
    python md_to_pptx.py --input report.md --output report.pptx
    python md_to_pptx.py --input report.md --output report.pptx --theme-name haier
    python md_to_pptx.py --input report.md --output report.pptx --font "Source Han Sans SC" --accent FF6600
    python md_to_pptx.py --input report.md --output report.pptx --logo "海创汇基金" --title "行业分析"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Windows 终端编码修复
if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE


# ── 主题配色 ──────────────────────────────────────────────────

@dataclass
class Theme:
    """PPTX 主题配色方案。"""

    font: str = "Microsoft YaHei"
    slide_w: float = 13.333
    slide_h: float = 7.5

    bg_dark: RGBColor = field(default_factory=lambda: RGBColor(0x0F, 0x1B, 0x2D))
    header_bg: RGBColor = field(default_factory=lambda: RGBColor(0x1A, 0x34, 0x52))
    card_bg: RGBColor = field(default_factory=lambda: RGBColor(0x16, 0x2A, 0x44))
    accent_blue: RGBColor = field(default_factory=lambda: RGBColor(0x00, 0x78, 0xD4))
    accent_teal: RGBColor = field(default_factory=lambda: RGBColor(0x00, 0xB4, 0xAA))
    accent_orange: RGBColor = field(default_factory=lambda: RGBColor(0xFF, 0x8C, 0x00))
    accent_green: RGBColor = field(default_factory=lambda: RGBColor(0x00, 0xC8, 0x78))
    accent_red: RGBColor = field(default_factory=lambda: RGBColor(0xFF, 0x50, 0x50))
    accent_yellow: RGBColor = field(default_factory=lambda: RGBColor(0xFF, 0xC1, 0x07))
    white: RGBColor = field(default_factory=lambda: RGBColor(0xFF, 0xFF, 0xFF))
    light_gray: RGBColor = field(default_factory=lambda: RGBColor(0xCC, 0xD5, 0xE0))
    med_gray: RGBColor = field(default_factory=lambda: RGBColor(0x99, 0xA8, 0xB8))
    table_header: RGBColor = field(default_factory=lambda: RGBColor(0x0A, 0x2E, 0x50))
    table_alt: RGBColor = field(default_factory=lambda: RGBColor(0x12, 0x24, 0x3A))
    table_dark: RGBColor = field(default_factory=lambda: RGBColor(0x0E, 0x20, 0x36))

    logo: str = ""  # 右下角 Logo 文字

    @staticmethod
    def _hex_to_rgb(hex_str: str) -> RGBColor:
        """十六进制颜色字符串转 RGBColor。"""
        hex_str = hex_str.lstrip("#")
        if len(hex_str) != 6:
            raise ValueError(f"无效的颜色值: {hex_str}")
        return RGBColor(
            int(hex_str[0:2], 16),
            int(hex_str[2:4], 16),
            int(hex_str[4:6], 16),
        )

    @classmethod
    def from_json(cls, path: str | Path, theme_name: str = "") -> Theme:
        """从 JSON 配置文件加载主题。

        Args:
            path: JSON 配置文件路径
            theme_name: 主题名称（dark/light/haier），留空使用配置文件中的 default_theme
        """
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        name = theme_name or data.get("default_theme", "dark")
        theme_data = data.get("themes", {}).get(name, {})
        if not theme_data:
            available = list(data.get("themes", {}).keys())
            print(f"警告：主题 '{name}' 不存在，可选: {available}，使用默认 dark", file=sys.stderr)
            theme_data = data.get("themes", {}).get("dark", {})

        colors = theme_data.get("colors", {})
        theme = cls()
        theme.font = theme_data.get("font", theme.font)
        theme.slide_w = theme_data.get("slide_width_inches", theme.slide_w)
        theme.slide_h = theme_data.get("slide_height_inches", theme.slide_h)
        for attr, hex_str in colors.items():
            if hasattr(theme, attr) and isinstance(hex_str, str) and len(hex_str) == 6:
                setattr(theme, attr, cls._hex_to_rgb(hex_str))
        return theme

    def apply_overrides(
        self,
        font: str = "",
        accent: str = "",
        logo: str = "",
    ) -> None:
        """应用用户运行时覆盖参数。"""
        if font:
            self.font = font
        if logo:
            self.logo = logo
        if accent:
            try:
                color = self._hex_to_rgb(accent)
                self.accent_blue = color
                self.accent_teal = color
            except ValueError:
                print(f"警告：无效的强调色 '{accent}'，已忽略", file=sys.stderr)


# ── Markdown 解析器 ──────────────────────────────────────────

@dataclass
class MdTable:
    """解析后的 Markdown 表格。"""
    headers: list[str]
    rows: list[list[str]]


@dataclass
class MdSection:
    """解析后的 Markdown 章节。"""
    level: int  # 1=h1, 2=h2, 3=h3
    title: str
    paragraphs: list[str] = field(default_factory=list)
    tables: list[MdTable] = field(default_factory=list)
    conclusion: str = ""
    bullets: list[str] = field(default_factory=list)
    meta: str = ""  # > blockquote 元信息


_RE_BOLD = re.compile(r"\*\*(.*?)\*\*")
_RE_TABLE_SEP = re.compile(r"^\|[\s\-:]+\|")
_RE_CONCLUSION = re.compile(r"^\*\*结论[：:]")
_RE_CONCLUSION_STRIP = re.compile(r"^\*\*结论[：:]\s*")
_RE_BULLET = re.compile(r"^[-*]\s+")
_RE_PLACEHOLDER = re.compile(r"^\{[a-z_]+\}$")


def _strip_bold(text: str) -> str:
    """移除 Markdown 加粗标记。"""
    return _RE_BOLD.sub(r"\1", text)


def _is_table_sep(line: str) -> bool:
    """判断是否为表格分隔行 |---|---|。"""
    return bool(_RE_TABLE_SEP.match(line))


def _parse_table_row(line: str) -> list[str]:
    """解析表格行为单元格列表。"""
    cells = line.strip().strip("|").split("|")
    return [_strip_bold(c.strip()) for c in cells]


def parse_markdown(text: str) -> list[MdSection]:
    """将 Markdown 文本解析为结构化章节列表。"""
    lines = text.split("\n")
    sections: list[MdSection] = []
    current: MdSection | None = None
    i = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 跳过 HTML 注释
        if stripped.startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue

        # 跳过水平线
        if stripped == "---":
            i += 1
            continue

        # h1 标题
        if stripped.startswith("# ") and not stripped.startswith("## "):
            current = MdSection(level=1, title=stripped[2:].strip())
            sections.append(current)
            i += 1
            continue

        # h2 标题
        if stripped.startswith("## "):
            current = MdSection(level=2, title=stripped[3:].strip())
            sections.append(current)
            i += 1
            continue

        # h3 标题
        if stripped.startswith("### "):
            current = MdSection(level=3, title=stripped[4:].strip())
            sections.append(current)
            i += 1
            continue

        # blockquote 元信息
        if stripped.startswith("> ") and current is not None:
            current.meta += _strip_bold(stripped[2:].strip()) + "\n"
            i += 1
            continue

        # 表格
        if stripped.startswith("|") and current is not None:
            header_line = stripped
            # 下一行应该是分隔符
            if i + 1 < len(lines) and _is_table_sep(lines[i + 1].strip()):
                headers = _parse_table_row(header_line)
                i += 2  # 跳过 header 和分隔符
                rows: list[list[str]] = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append(_parse_table_row(lines[i]))
                    i += 1
                current.tables.append(MdTable(headers=headers, rows=rows))
                continue
            # 不是合法表格，当普通文本处理
            i += 1
            continue

        # 结论行
        if current is not None and _RE_CONCLUSION.match(stripped):
            conclusion_text = _RE_CONCLUSION_STRIP.sub("", stripped)
            conclusion_text = conclusion_text.rstrip("*").strip()
            current.conclusion = conclusion_text
            i += 1
            continue

        # 列表项
        if current is not None and _RE_BULLET.match(stripped):
            bullet_text = _RE_BULLET.sub("", stripped)
            current.bullets.append(_strip_bold(bullet_text))
            i += 1
            continue

        # 普通段落（非空行）
        if stripped and current is not None:
            # 跳过模板占位符（如 {xxx}）
            if _RE_PLACEHOLDER.match(stripped):
                i += 1
                continue
            current.paragraphs.append(_strip_bold(stripped))
            i += 1
            continue

        i += 1

    return sections


# ── PPTX 生成器 ──────────────────────────────────────────────

class PptxBuilder:
    """将解析后的 Markdown 章节渲染为 PPTX 幻灯片。"""

    def __init__(self, theme: Theme):
        self.theme = theme
        self.prs = Presentation()
        self.prs.slide_width = Inches(theme.slide_w)
        self.prs.slide_height = Inches(theme.slide_h)

    # ── 基础绘图原语 ────────────────────────────

    def _new_slide(self) -> Any:
        """创建空白幻灯片并添加 Logo（统一入口）。"""
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        return sl

    def _finalize_slide(self, slide):
        """幻灯片完成后的统一收尾（Logo 等）。"""
        if self.theme.logo:
            self._textbox(
                slide, Inches(self.theme.slide_w - 3.5),
                Inches(self.theme.slide_h - 0.5),
                Inches(3), Inches(0.4),
                self.theme.logo, 10, self.theme.med_gray, False, PP_ALIGN.RIGHT,
            )

    def _add_bg(self, slide, color: RGBColor | None = None):
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = color or self.theme.bg_dark

    def _rect(self, slide, l, t, w, h, color: RGBColor):
        s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, h)
        s.fill.solid()
        s.fill.fore_color.rgb = color
        s.line.fill.background()
        return s

    def _style_para(self, p, sz: int, color: RGBColor, bold: bool = False,
                    align=PP_ALIGN.LEFT):
        """统一设置段落字体样式。"""
        p.font.size = Pt(sz)
        p.font.color.rgb = color
        p.font.bold = bold
        p.font.name = self.theme.font
        p.alignment = align

    def _textbox(self, slide, l, t, w, h, text: str, sz: int = 18,
                 color: RGBColor | None = None, bold: bool = False,
                 align=PP_ALIGN.LEFT) -> Any:
        color = color or self.theme.white
        bx = slide.shapes.add_textbox(l, t, w, h)
        tf = bx.text_frame
        tf.word_wrap = True
        self._style_para(tf.paragraphs[0], sz, color, bold, align)
        tf.paragraphs[0].text = text
        return tf

    def _add_para(self, tf, text: str, sz: int = 14,
                  color: RGBColor | None = None, bold: bool = False,
                  align=PP_ALIGN.LEFT):
        color = color or self.theme.light_gray
        if len(tf.paragraphs) == 1 and tf.paragraphs[0].text == "":
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.text = text
        self._style_para(p, sz, color, bold, align)
        p.space_before = Pt(4)
        p.space_after = Pt(2)
        return p

    def _accent_bar(self, slide, l, t, h, color: RGBColor | None = None):
        color = color or self.theme.accent_blue
        s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, Inches(0.06), h)
        s.fill.solid()
        s.fill.fore_color.rgb = color
        s.line.fill.background()

    def _slide_header(self, slide, title: str, subtitle: str = ""):
        self._add_bg(slide)
        self._rect(slide, Inches(0), Inches(0),
                   self.prs.slide_width, Inches(1.3), self.theme.header_bg)
        self._accent_bar(slide, Inches(0.6), Inches(0.25), Inches(0.7))
        self._textbox(slide, Inches(0.9), Inches(0.25), Inches(10), Inches(0.6),
                      title, 28, self.theme.white, True)
        if subtitle:
            self._textbox(slide, Inches(0.9), Inches(0.8), Inches(10), Inches(0.4),
                          subtitle, 14, self.theme.med_gray)

    def _style_cell(self, cell, sz: int, color: RGBColor,
                    bg_color: RGBColor, bold: bool = False,
                    align=PP_ALIGN.LEFT):
        """统一设置表格单元格样式。"""
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg_color
        for pg in cell.text_frame.paragraphs:
            self._style_para(pg, sz, color, bold, align)

    def _add_table(self, slide, l, t, w, h, headers: list[str],
                   rows: list[list[str]]):
        """添加格式化表格到幻灯片。"""
        nc = len(headers)
        max_rows = min(len(rows) + 1, 12)
        ts = slide.shapes.add_table(max_rows, nc, l, t, w, h)
        tbl = ts.table

        for i, hd in enumerate(headers):
            tbl.cell(0, i).text = hd
            self._style_cell(tbl.cell(0, i), 11, self.theme.white,
                             self.theme.table_header, True, PP_ALIGN.CENTER)

        for r_idx in range(min(len(rows), max_rows - 1)):
            row = rows[r_idx]
            bg = self.theme.table_alt if r_idx % 2 == 1 else self.theme.table_dark
            for c_idx in range(nc):
                cell = tbl.cell(r_idx + 1, c_idx)
                cell.text = row[c_idx] if c_idx < len(row) else ""
                self._style_cell(cell, 10, self.theme.light_gray, bg)
        return ts

    def _add_conclusion(self, slide, text: str, y: float):
        """在幻灯片底部添加结论高亮条。"""
        if not text:
            return
        self._textbox(
            slide, Inches(1), Inches(y), Inches(11), Inches(0.8),
            f"结论：{text}", 14, self.theme.accent_teal, True,
        )

    def _add_card(self, slide, l, t, w, h, title: str, items: list[str],
                  title_color: RGBColor | None = None):
        """添加卡片式内容块。"""
        title_color = title_color or self.theme.accent_blue
        self._rect(slide, l, t, w, h, self.theme.card_bg)
        tf = self._textbox(
            slide, l + Inches(0.2), t + Inches(0.15),
            w - Inches(0.4), h - Inches(0.3),
            title, 16, title_color, True,
        )
        for item in items:
            self._add_para(tf, f"• {item}", 12, self.theme.light_gray)

    # ── 幻灯片类型 ────────────────────────────

    def add_cover(self, title: str, subtitle: str = "", meta: str = ""):
        """封面页。"""
        sl = self._new_slide()
        self._add_bg(sl)
        self._rect(sl, Inches(0), Inches(3.2),
                   self.prs.slide_width, Inches(0.06), self.theme.accent_blue)
        self._textbox(sl, Inches(1), Inches(1.5), Inches(11), Inches(1.2),
                      title, 42, self.theme.white, True, PP_ALIGN.CENTER)
        if subtitle:
            self._textbox(sl, Inches(1), Inches(3.5), Inches(11), Inches(0.6),
                          subtitle, 20, self.theme.accent_teal, False, PP_ALIGN.CENTER)
        if meta:
            self._textbox(sl, Inches(1), Inches(5.0), Inches(11), Inches(0.5),
                          meta.strip(), 14, self.theme.med_gray, False, PP_ALIGN.CENTER)
        self._finalize_slide(sl)

    def add_toc(self, chapters: list[tuple[str, str, str]]):
        """目录页。chapters = [(编号, 标题, 描述), ...]"""
        sl = self._new_slide()
        self._slide_header(sl, "目录", "REPORT AGENDA")
        for i, (num, title, desc) in enumerate(chapters):
            y = Inches(1.7 + i * 1.05)
            self._rect(sl, Inches(1.2), y, Inches(0.7), Inches(0.7),
                       self.theme.accent_blue)
            self._textbox(sl, Inches(1.2), y + Inches(0.12), Inches(0.7), Inches(0.5),
                          num, 22, self.theme.white, True, PP_ALIGN.CENTER)
            self._textbox(sl, Inches(2.2), y + Inches(0.05), Inches(5), Inches(0.4),
                          title, 20, self.theme.white, True)
            self._textbox(sl, Inches(2.2), y + Inches(0.4), Inches(8), Inches(0.35),
                          desc, 12, self.theme.med_gray)
        self._finalize_slide(sl)

    def add_chapter_divider(self, num: str, title: str):
        """章节分隔页。"""
        sl = self._new_slide()
        self._add_bg(sl)
        self._rect(sl, Inches(0), Inches(2.8),
                   self.prs.slide_width, Inches(2.0), self.theme.header_bg)
        self._textbox(sl, Inches(1.5), Inches(2.0), Inches(2), Inches(1),
                      num, 60, self.theme.accent_blue, True, PP_ALIGN.CENTER)
        self._textbox(sl, Inches(1.5), Inches(3.2), Inches(10), Inches(0.8),
                      title, 32, self.theme.white, True, PP_ALIGN.CENTER)
        self._finalize_slide(sl)

    def add_table_slide(self, title: str, table: MdTable,
                        conclusion: str = "", subtitle: str = ""):
        """表格内容页。"""
        sl = self._new_slide()
        self._slide_header(sl, title, subtitle)

        n_rows = len(table.rows)
        table_h = min(Inches(0.4 * min(n_rows + 1, 12)), Inches(4.8))
        self._add_table(
            sl, Inches(0.8), Inches(1.6),
            Inches(11.7), table_h,
            table.headers, table.rows,
        )

        conclusion_y = 1.6 + (table_h / Inches(1)) + 0.3
        if conclusion_y > 6.5:
            conclusion_y = 6.5
        self._add_conclusion(sl, conclusion, conclusion_y)
        self._finalize_slide(sl)

    def add_text_slide(self, title: str, paragraphs: list[str],
                       bullets: list[str] | None = None,
                       conclusion: str = "", subtitle: str = ""):
        """纯文本/列表内容页。"""
        sl = self._new_slide()
        self._slide_header(sl, title, subtitle)

        y = 1.7
        if paragraphs:
            tf = self._textbox(sl, Inches(1), Inches(y), Inches(11), Inches(2),
                               paragraphs[0], 16, self.theme.light_gray)
            for p_text in paragraphs[1:]:
                self._add_para(tf, p_text, 14)
            y += 2.2

        if bullets:
            if len(bullets) <= 6:
                self._add_card(sl, Inches(1), Inches(y), Inches(11), Inches(3),
                               "要点", bullets)
            else:
                mid = (len(bullets) + 1) // 2
                self._add_card(sl, Inches(0.8), Inches(y), Inches(5.6), Inches(3),
                               "要点", bullets[:mid])
                self._add_card(sl, Inches(6.8), Inches(y), Inches(5.6), Inches(3),
                               "", bullets[mid:])

        self._add_conclusion(sl, conclusion, 6.3)
        self._finalize_slide(sl)

    def add_dual_card_slide(self, title: str,
                            left_title: str, left_items: list[str],
                            right_title: str, right_items: list[str],
                            conclusion: str = "", subtitle: str = "",
                            left_color: RGBColor | None = None,
                            right_color: RGBColor | None = None):
        """双卡片布局页。"""
        sl = self._new_slide()
        self._slide_header(sl, title, subtitle)
        self._add_card(sl, Inches(0.8), Inches(1.7), Inches(5.6), Inches(4.2),
                       left_title, left_items, left_color)
        self._add_card(sl, Inches(6.8), Inches(1.7), Inches(5.6), Inches(4.2),
                       right_title, right_items, right_color)
        self._add_conclusion(sl, conclusion, 6.3)
        self._finalize_slide(sl)

    def add_end_slide(self, text: str = "谢谢"):
        """结束页。"""
        sl = self._new_slide()
        self._add_bg(sl)
        self._textbox(sl, Inches(1), Inches(2.5), Inches(11), Inches(2),
                      text, 48, self.theme.white, True, PP_ALIGN.CENTER)
        self._finalize_slide(sl)

    def save(self, path: str | Path):
        self.prs.save(str(path))


# ── 智能映射：章节 → 幻灯片 ──────────────────────────────────

# 匹配章节编号 "01 基本情况"、"02 行业情况" 等
_RE_CHAPTER_NUM = re.compile(r"^(\d{2})\s+(.+)$")
# 匹配小节编号 "1.1 基本概念..."
_RE_SECTION_NUM = re.compile(r"^(\d+\.\d+)\s+(.+)$")

# 目录表格中提取章节信息
_RE_TOC_CHAPTER = re.compile(r"\*?\*?(\d{2})\s+(.+?)\*?\*?")


def _extract_toc(sections: list[MdSection]) -> list[tuple[str, str, str]]:
    """从目录章节的表格中提取 (编号, 标题, 描述)。"""
    toc_items: list[tuple[str, str, str]] = []
    for sec in sections:
        if sec.level == 2 and "目录" in sec.title:
            for tbl in sec.tables:
                for row in tbl.rows:
                    if len(row) >= 2:
                        match = _RE_TOC_CHAPTER.search(row[0])
                        if match:
                            num = match.group(1)
                            title = match.group(2).strip()
                            desc = row[1].strip() if len(row) >= 2 else ""
                            # 截取描述前60字符
                            if len(desc) > 60:
                                desc = desc[:60] + "..."
                            toc_items.append((num, title, desc))
    return toc_items


def build_pptx(sections: list[MdSection], theme: Theme,
               title_override: str = "", subtitle_override: str = "") -> PptxBuilder:
    """将解析后的 Markdown 章节映射为 PPTX 幻灯片。"""
    builder = PptxBuilder(theme)

    # 1. 封面
    cover_title = title_override
    cover_meta = ""
    for sec in sections:
        if sec.level == 1:
            if not cover_title:
                cover_title = sec.title
            cover_meta = sec.meta.strip()
            break

    cover_subtitle = subtitle_override
    if not cover_subtitle:
        # 尝试从元信息中提取
        for sec in sections:
            if sec.level == 1 and sec.meta:
                cover_subtitle = sec.meta.strip().split("\n")[0]
                break

    builder.add_cover(cover_title, cover_subtitle, cover_meta)

    # 2. 目录
    toc = _extract_toc(sections)
    if toc:
        builder.add_toc(toc)

    # 3. 逐章节生成幻灯片
    current_chapter_num = ""
    for sec in sections:
        # 跳过 h1（已做封面）和目录
        if sec.level == 1:
            continue
        if sec.level == 2 and "目录" in sec.title:
            continue
        # 跳过附录
        if sec.level == 2 and "附录" in sec.title:
            continue

        # h2 = 章节分隔页
        if sec.level == 2:
            match = _RE_CHAPTER_NUM.match(sec.title)
            if match:
                current_chapter_num = match.group(1)
                chapter_title = match.group(2)
                builder.add_chapter_divider(current_chapter_num, chapter_title)

                # 如果章节本身有表格/内容，也生成内容页
                if sec.tables:
                    for tbl in sec.tables:
                        builder.add_table_slide(sec.title, tbl, sec.conclusion)
                elif sec.paragraphs or sec.bullets:
                    builder.add_text_slide(sec.title, sec.paragraphs,
                                           sec.bullets, sec.conclusion)
            continue

        # h3 = 内容页
        if sec.level == 3:
            subtitle = ""
            match = _RE_SECTION_NUM.match(sec.title)
            if match:
                subtitle = f"{current_chapter_num} | {match.group(1)}"

            # 优先用表格布局
            if sec.tables:
                for i, tbl in enumerate(sec.tables):
                    # 第一个表格带完整标题，后续表格简化
                    slide_title = sec.title if i == 0 else f"{sec.title}（续）"
                    # 只在最后一个表格页显示结论
                    conclusion = sec.conclusion if i == len(sec.tables) - 1 else ""
                    builder.add_table_slide(slide_title, tbl, conclusion, subtitle)

                # 如果还有额外的段落或列表，再加一页
                if sec.paragraphs or sec.bullets:
                    builder.add_text_slide(
                        sec.title, sec.paragraphs, sec.bullets, "", subtitle,
                    )
            elif sec.bullets and len(sec.bullets) >= 4:
                # 列表较多时用卡片布局
                builder.add_text_slide(sec.title, sec.paragraphs,
                                       sec.bullets, sec.conclusion, subtitle)
            elif sec.paragraphs or sec.bullets:
                builder.add_text_slide(sec.title, sec.paragraphs,
                                       sec.bullets, sec.conclusion, subtitle)
            elif sec.conclusion:
                # 只有结论的小节
                builder.add_text_slide(sec.title, [], [], sec.conclusion, subtitle)

    # 4. 结束页
    builder.add_end_slide()

    return builder


# ── CLI 入口 ──────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Markdown 行业分析报告 → PPTX 转换工具",
    )
    parser.add_argument("--input", "-i", required=True,
                        help="输入 Markdown 报告文件路径")
    parser.add_argument("--output", "-o", required=True,
                        help="输出 PPTX 文件路径")
    parser.add_argument("--theme", "-t", default=None,
                        help="自定义主题配置 JSON 文件路径")
    parser.add_argument("--theme-name", default="",
                        help="内置主题名称：dark / light / haier（默认 dark）")
    parser.add_argument("--font", default="",
                        help="字体名称，覆盖主题默认字体")
    parser.add_argument("--title", default="",
                        help="覆盖封面标题（留空从 MD 提取）")
    parser.add_argument("--subtitle", default="",
                        help="覆盖封面副标题（留空从 MD 提取）")
    parser.add_argument("--logo", default="",
                        help="右下角 Logo 文字（留空不显示）")
    parser.add_argument("--accent", default="",
                        help="自定义强调色，十六进制如 FF6600")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}", file=sys.stderr)
        sys.exit(1)

    # 加载主题
    theme_name = args.theme_name
    if args.theme:
        theme = Theme.from_json(args.theme, theme_name)
    else:
        default_theme = Path(__file__).parent.parent / "assets" / "theme-config.json"
        if default_theme.exists():
            theme = Theme.from_json(default_theme, theme_name)
        else:
            theme = Theme()

    # 应用用户运行时覆盖
    theme.apply_overrides(
        font=args.font,
        accent=args.accent,
        logo=args.logo,
    )

    # 打印配置摘要
    print(f"主题: {theme_name or 'dark'} | 字体: {theme.font}"
          f"{' | Logo: ' + theme.logo if theme.logo else ''}"
          f"{' | 强调色: ' + args.accent if args.accent else ''}")

    # 读取 Markdown
    md_text = input_path.read_text(encoding="utf-8")

    # 解析
    sections = parse_markdown(md_text)
    print(f"解析完成：{len(sections)} 个章节")

    # 生成 PPTX
    builder = build_pptx(sections, theme, args.title, args.subtitle)

    # 保存
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    builder.save(output_path)

    slide_count = len(builder.prs.slides)
    file_size = output_path.stat().st_size / 1024
    print(f"生成完成：{output_path}")
    print(f"幻灯片数：{slide_count} 页")
    print(f"文件大小：{file_size:.0f} KB")


if __name__ == "__main__":
    main()
