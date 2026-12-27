"""Strategy Guide engine: dual-source Markdown storage, TOC & Obelisk stage parser, dark-theme HTML renderer."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

from src.core.paths import get_data_path, get_user_data_dir

QQ_GROUP_NUMBER = "1046893941"
QQ_GROUP_NAME = "Idle Obelisk Miner 玩家交流群"
READ_BEFORE_NOTICE = (
    "每人流程、氪度与玩法进度不同，攻略内容仅供参考；"
    f"有疑问、勘误或想交流配装思路，可加 QQ 群 {QQ_GROUP_NUMBER} 解答！"
)

EXTERNAL_GUIDE_FILENAME = "strategy_guide.md"


@dataclass
class GuideSection:
    anchor: str
    title: str
    short_label: str
    line_no: int
    ob_min: int | None = None
    ob_max: int | None = None


def get_bundled_guide_path() -> Path:
    return get_data_path("guides", "ob0_74_strategy.md")


def get_external_guide_path(user_dir: Path | None = None) -> Path:
    base = user_dir or get_user_data_dir()
    return base / EXTERNAL_GUIDE_FILENAME


def load_guide_markdown(user_dir: Path | None = None) -> tuple[str, str, Path]:
    """
    Load strategy guide Markdown.
    Prefers external portable `iom_calc_data/strategy_guide.md` if present, else bundled default.
    Returns (markdown_text, source_kind: 'external' | 'bundled', external_path).
    """
    ext_path = get_external_guide_path(user_dir)
    if ext_path.exists():
        try:
            text = ext_path.read_text(encoding="utf-8")
            if text.strip():
                return text, "external", ext_path
        except OSError:
            pass
    bundled = get_bundled_guide_path()
    text = bundled.read_text(encoding="utf-8") if bundled.exists() else "# 攻略文件未找到\n"
    return text, "bundled", ext_path


def save_external_guide(md_text: str, user_dir: Path | None = None) -> Path:
    """Save edited Markdown to portable external file so edits persist and never need exe rebuild."""
    ext_path = get_external_guide_path(user_dir)
    ext_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = ext_path.with_suffix(".md.tmp")
    tmp.write_text(md_text, encoding="utf-8")
    tmp.replace(ext_path)
    return ext_path


def ensure_external_guide_exists(user_dir: Path | None = None) -> Path:
    """Materialize external .md file from bundled default if it doesn't exist yet (for external editors)."""
    ext_path = get_external_guide_path(user_dir)
    if not ext_path.exists():
        text, _, _ = load_guide_markdown(user_dir)
        save_external_guide(text, user_dir)
    return ext_path


def reset_to_bundled_guide(user_dir: Path | None = None) -> str:
    """Delete external override file and return bundled default text."""
    ext_path = get_external_guide_path(user_dir)
    if ext_path.exists():
        ext_path.unlink(missing_ok=True)
    text, _, _ = load_guide_markdown(user_dir)
    return text


_OB_RANGE_RE = re.compile(r"OB\s*(\d+)\s*[-–~～]\s*(?:OB\s*)?(\d+)", re.IGNORECASE)


def parse_guide_sections(md_text: str) -> list[GuideSection]:
    """Extract all level-2 headings (`## ...`) as navigable TOC items with optional Obelisk level ranges."""
    sections: list[GuideSection] = []
    idx = 0
    for line_no, raw in enumerate(md_text.splitlines(), start=1):
        m = re.match(r"^\s*##\s+(.+?)\s*$", raw)
        if not m:
            continue
        title = m.group(1).strip()
        ob_min, ob_max = None, None
        om = _OB_RANGE_RE.search(title)
        if om:
            ob_min, ob_max = int(om.group(1)), int(om.group(2))
        # Build compact sidebar label
        short = re.sub(r"（.*?）", "", title).strip()
        short = re.sub(r"\(.*?\)", "", short).strip() or title
        sections.append(
            GuideSection(
                anchor=f"sec_{idx}",
                title=title,
                short_label=short,
                line_no=line_no,
                ob_min=ob_min,
                ob_max=ob_max,
            )
        )
        idx += 1
    return sections


def find_section_for_obelisk(sections: list[GuideSection], obelisk_level: int | None) -> GuideSection | None:
    """Return the stage section matching a player's current Obelisk level."""
    if obelisk_level is None:
        return None
    ob = int(obelisk_level)
    best_max: GuideSection | None = None
    for sec in sections:
        if sec.ob_min is not None and sec.ob_max is not None:
            if sec.ob_min <= ob <= sec.ob_max:
                return sec
            if ob > sec.ob_max:
                best_max = sec
    return best_max


def _format_inline(text: str, query: str = "") -> str:
    """Convert inline Markdown (`code`, **bold**, *italic*) to HTML and optionally highlight search matches."""
    # Protect inline code spans first
    code_tokens: list[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        code_tokens.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00CODE{len(code_tokens) - 1}\x00"

    work = re.sub(r"`([^`]+)`", _stash_code, text)
    work = html.escape(work)
    # Bold (**text**)
    work = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", work)
    # Italic (*text*)
    work = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<i>\1</i>", work)

    # Restore code spans
    for i, tok in enumerate(code_tokens):
        work = work.replace(f"\x00CODE{i}\x00", tok)

    # Highlight search keyword outside HTML tags
    q = (query or "").strip()
    if q:
        esc_q = re.escape(html.escape(q))
        parts = re.split(r"(<[^>]+>)", work)
        for i in range(0, len(parts), 2):
            parts[i] = re.sub(
                esc_q,
                lambda m: f"<span class='hl'>{m.group(0)}</span>",
                parts[i],
                flags=re.IGNORECASE,
            )
        work = "".join(parts)
    return work


def count_search_matches(md_text: str, query: str) -> int:
    q = (query or "").strip()
    if not q:
        return 0
    return len(re.findall(re.escape(q), md_text, flags=re.IGNORECASE))


def markdown_to_themed_html(md_text: str, highlight_query: str = "") -> str:
    """Render Markdown to Obsidian-themed HTML with explicit section anchors for QTextBrowser."""
    lines = md_text.splitlines()
    out: list[str] = [
        """<style>
            body { color: #E2E8F0; font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; font-size: 13.5px; line-height: 1.72; }
            h1 { color: #22D3EE; font-size: 21px; font-weight: 700; margin: 4px 0 12px 0; }
            h2 { color: #F59E0B; font-size: 16.5px; font-weight: 700; margin: 22px 0 8px 0; padding-bottom: 5px; border-bottom: 1px solid #263044; }
            h3 { color: #34D399; font-size: 14.5px; font-weight: 700; margin: 14px 0 6px 0; }
            p { color: #CBD5E1; margin: 6px 0; }
            ul, ol { margin: 5px 0 8px 0; padding-left: 22px; color: #CBD5E1; }
            li { margin: 3px 0; }
            b { color: #F8FAFC; }
            i { color: #94A3B8; }
            code { background-color: #1E293B; color: #67E8F9; padding: 1px 5px; border-radius: 4px; font-family: Consolas, monospace; font-size: 12.5px; }
            blockquote { background-color: #172033; border-left: 4px solid #22D3EE; margin: 10px 0; padding: 8px 12px; color: #CBD5E1; }
            hr { border: none; border-top: 1px solid #263044; margin: 16px 0; }
            table { border-collapse: collapse; width: 100%; margin: 10px 0; }
            th { background-color: #1E293B; color: #38BDF8; text-align: left; padding: 6px 10px; border: 1px solid #2D384F; }
            td { padding: 6px 10px; border: 1px solid #263044; color: #CBD5E1; }
            .hl { background-color: #F59E0B; color: #0B0E17; font-weight: 700; padding: 0 2px; border-radius: 2px; }
        </style>"""
    ]

    sec_idx = 0
    list_stack: list[tuple[int, str]] = []  # (indent, 'ul' | 'ol')
    in_quote = False
    quote_lines: list[str] = []
    i = 0
    n = len(lines)

    def _close_lists(target_indent: int = -1) -> None:
        while list_stack and list_stack[-1][0] >= target_indent:
            _, tag = list_stack.pop()
            out.append(f"</{tag}>")

    def _flush_quote() -> None:
        nonlocal in_quote, quote_lines
        if in_quote and quote_lines:
            joined = "<br/>".join(_format_inline(ql, highlight_query) for ql in quote_lines)
            out.append(f"<blockquote>{joined}</blockquote>")
        in_quote = False
        quote_lines = []

    while i < n:
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            _flush_quote()
            _close_lists(-1)
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            _close_lists(-1)
            in_quote = True
            qcontent = stripped[1:].strip()
            if qcontent:
                quote_lines.append(qcontent)
            i += 1
            continue
        else:
            _flush_quote()

        # Horizontal rule
        if re.match(r"^-{3,}$|^\*{3,}$", stripped):
            _close_lists(-1)
            out.append("<hr/>")
            i += 1
            continue

        # Headings
        hm = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if hm:
            _close_lists(-1)
            lvl = len(hm.group(1))
            content = _format_inline(hm.group(2).strip(), highlight_query)
            if lvl == 2:
                out.append(f"<a name='sec_{sec_idx}'></a><h2>{content}</h2>")
                sec_idx += 1
            elif lvl == 1:
                out.append(f"<h1>{content}</h1>")
            else:
                out.append(f"<h3>{content}</h3>")
            i += 1
            continue

        # Simple Markdown table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            _close_lists(-1)
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            out.append("<table><tr>" + "".join(f"<th>{_format_inline(h, highlight_query)}</th>" for h in headers) + "</tr>")
            i += 2
            while i < n and lines[i].strip().startswith("|"):
                cols = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{_format_inline(c, highlight_query)}</td>" for c in cols) + "</tr>")
                i += 1
            out.append("</table>")
            continue

        # Lists (unordered `* ` / `- ` or ordered `1. `)
        lm = re.match(r"^(\s*)([*\-]|\d+\.)\s+(.+)$", raw)
        if lm:
            indent = len(lm.group(1).replace("\t", "    "))
            tag = "ol" if lm.group(2).endswith(".") else "ul"
            item_txt = _format_inline(lm.group(3).strip(), highlight_query)
            # Adjust nesting stack
            while list_stack and list_stack[-1][0] > indent:
                _, old_tag = list_stack.pop()
                out.append(f"</{old_tag}>")
            if not list_stack or list_stack[-1][0] < indent:
                list_stack.append((indent, tag))
                out.append(f"<{tag}>")
            elif list_stack[-1][1] != tag:
                _, old_tag = list_stack.pop()
                out.append(f"</{old_tag}>")
                list_stack.append((indent, tag))
                out.append(f"<{tag}>")
            out.append(f"<li>{item_txt}</li>")
            i += 1
            continue

        # Paragraph
        _close_lists(-1)
        out.append(f"<p>{_format_inline(stripped, highlight_query)}</p>")
        i += 1

    _flush_quote()
    _close_lists(-1)
    return "\n".join(out)
