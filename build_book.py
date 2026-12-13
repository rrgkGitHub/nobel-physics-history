import html
import re
from collections import defaultdict
from pathlib import Path
import markdown

BOOK_TITLE = "诺贝尔物理学奖全史（1901–2026）"
VOLUME_TITLES = {
    "vol1": "第一卷_经典物理的深化与精密测量时代",
    "vol2": "第二卷_量子力学与量子电动力学",
    "vol3": "第三卷_原子核物理与粒子物理标准模型",
    "vol4": "第四卷_天体物理相对论与宇宙学",
    "vol5": "第五卷_凝聚态物理材料科学与宏观量子态",
    "vol6": "第六卷_光学原子操控信息科技与交叉前沿",
    "vol7": "第七卷_诺贝尔物理学奖的制度停颁年份争议与遗珠",
    "vol8": "附录_历届诺贝尔物理学奖完整编年总表",
}


def protect_math_blocks(md_text: str) -> tuple[str, list[str]]:
    # 先保护多行/单行 $$...$$ 与行内 $...$，避免 Markdown 解析器误伤下标 _ 或强调符号 *
    placeholders: list[str] = []
    math_pattern = re.compile(
        r"(\$\$[\s\S]*?\$\$|\$(?!\$)(?:\\.|[^$\n])+?\$(?!\$))",
    )

    def _save_math(match: re.Match) -> str:
        idx = len(placeholders)
        placeholders.append(match.group(1))
        return f"MATHPLACEHOLDER{idx}ENDMATH"

    protected = math_pattern.sub(_save_math, md_text)
    return protected, placeholders


def restore_math_blocks(html_text: str, placeholders: list[str]) -> str:
    for idx, raw_math in enumerate(placeholders):
        token = f"MATHPLACEHOLDER{idx}ENDMATH"
        html_text = html_text.replace(token, html.escape(raw_math))
    return html_text


def render_mermaid_blocks(html_text: str) -> str:
    pattern = re.compile(
        r'<pre><code class="language-mermaid">(.*?)</code></pre>',
        re.DOTALL,
    )

    def _replace(match: re.Match) -> str:
        code_content = html.unescape(match.group(1)).strip()
        return f'<div class="mermaid">\n{code_content}\n</div>'

    return pattern.sub(_replace, html_text)


def build_book() -> None:
    chapters_dir = Path("chapters")
    out_dir = Path("public")
    out_dir.mkdir(parents=True, exist_ok=True)

    md_files = sorted(chapters_dir.rglob("*.md")) if chapters_dir.exists() else []
    chapters_meta = []

    for md_file in md_files:
        rel_parts = md_file.relative_to(chapters_dir).parts
        if len(rel_parts) >= 2:
            vol_key = rel_parts[0]
            slug_base = "__".join(rel_parts[:-1] + (md_file.stem,))
        else:
            vol_key = "_root"
            slug_base = md_file.stem

        chapters_meta.append({
            "md_file": md_file,
            "vol_key": vol_key,
            "chapter_title": md_file.stem,
            "out_name": f"{slug_base}.html",
        })

    grouped_links = defaultdict(list)
    volume_order = []

    for idx, item in enumerate(chapters_meta):
        vol_key = item["vol_key"]
        chapter_title = item["chapter_title"]
        out_name = item["out_name"]
        raw_text = item["md_file"].read_text(encoding="utf-8")

        protected_text, math_placeholders = protect_math_blocks(raw_text)
        body_html = markdown.markdown(protected_text, extensions=["extra", "toc"])
        body_html = restore_math_blocks(body_html, math_placeholders)
        body_html = render_mermaid_blocks(body_html)

        if vol_key not in grouped_links:
            volume_order.append(vol_key)

        prev_item = chapters_meta[idx - 1] if idx > 0 else None
        next_item = chapters_meta[idx + 1] if idx + 1 < len(chapters_meta) else None

        prev_html = (
            f'<a class="nav-btn" href="{html.escape(prev_item["out_name"])}">← 上一章：{html.escape(prev_item["chapter_title"])}</a>'
            if prev_item
            else '<span class="nav-placeholder"></span>'
        )
        next_html = (
            f'<a class="nav-btn" href="{html.escape(next_item["out_name"])}">下一章：{html.escape(next_item["chapter_title"])} →</a>'
            if next_item
            else '<span class="nav-placeholder"></span>'
        )

        page_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(chapter_title)} - {html.escape(BOOK_TITLE)}</title>
  <script>
    window.MathJax = {{
      tex: {{
        inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
        displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']]
      }},
      svg: {{
        fontCache: 'global'
      }}
    }};
  </script>
  <script id="MathJax-script" async src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js"></script>
  <style>
    body {{ max-width: 780px; margin: 40px auto; padding: 0 20px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.85; color: #222; }}
    nav.top-nav {{ margin-bottom: 24px; padding-bottom: 12px; border-bottom: 1px solid #e5e5e5; }}
    a {{ color: #0969da; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    pre {{ background: #f6f8fa; padding: 14px; overflow-x: auto; border-radius: 6px; }}
    .mermaid {{ margin: 24px 0; text-align: center; overflow-x: auto; }}
    .chapter-pager {{ display: flex; justify-content: space-between; gap: 16px; margin-top: 40px; padding-top: 20px; border-top: 1px solid #e5e5e5; }}
    .nav-btn {{ display: inline-block; padding: 8px 14px; border: 1px solid #d0d7de; border-radius: 6px; background: #f6f8fa; max-width: 48%; word-break: break-word; }}
    .nav-btn:hover {{ background: #eef2f6; text-decoration: none; }}
    .nav-placeholder {{ display: inline-block; width: 48%; }}
  </style>
</head>
<body>
  <nav class="top-nav"><a href="index.html">← 返回目录</a></nav>
  <h1>{html.escape(chapter_title)}</h1>
  <article>{body_html}</article>
  <footer class="chapter-pager">
    {prev_html}
    {next_html}
  </footer>
  <script type="module">
    import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';
    mermaid.initialize({{ startOnLoad: true }});
  </script>
</body>
</html>"""

        (out_dir / out_name).write_text(page_html, encoding="utf-8")
        grouped_links[vol_key].append(
            f'<li><a href="{html.escape(out_name)}">{html.escape(chapter_title)}</a></li>'
        )

    toc_blocks = []
    for vol_key in volume_order:
        items_html = "".join(grouped_links[vol_key])
        if vol_key == "_root":
            toc_blocks.append(f"<h2>其他章节</h2><ul>{items_html}</ul>")
        else:
            vol_heading = VOLUME_TITLES.get(vol_key, vol_key)
            toc_blocks.append(f"<h2>{html.escape(vol_heading)}</h2><ul>{items_html}</ul>")

    if not toc_blocks:
        toc_blocks.append("<p>尚未检测到 chapters/ 下的 .md 章节文件。</p>")

    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(BOOK_TITLE)}</title>
  <style>
    body {{ max-width: 780px; margin: 40px auto; padding: 0 20px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.8; color: #222; }}
    h1 {{ border-bottom: 1px solid #e5e5e5; padding-bottom: 12px; }}
    h2 {{ margin-top: 28px; font-size: 1.2em; color: #111; }}
    ul {{ line-height: 2.0; }}
    a {{ color: #0969da; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <h1>{html.escape(BOOK_TITLE)}</h1>
  {''.join(toc_blocks)}
</body>
</html>"""

    (out_dir / "index.html").write_text(index_html, encoding="utf-8")


if __name__ == "__main__":
    build_book()
