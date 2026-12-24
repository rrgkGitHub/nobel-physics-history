import html
import re
import shutil
from collections import defaultdict
from pathlib import Path
import markdown

BOOK_TITLE = "诺贝尔物理学奖全史（1901–2026）"
BOOK_SUBTITLE = "从暗室微光到时空涟漪：百年物理群星、实验破局与公式直觉"
BOOK_AUTHOR = "开物拾光"  # <-- 在这里修改为你想公开显示的作者署名/笔名
BOOK_LICENSE = "CC BY-NC-SA 4.0 开源科普读本协议"
REPO_URL = "https://github.com/rrgkgithub/my-web-book"

VOLUME_TITLES = {
    "vol1": "第一卷 · 经典物理的深化与精密测量时代",
    "vol2": "第二卷 · 量子力学与量子电动力学",
    "vol3": "第三卷 · 原子核物理与粒子物理标准模型",
    "vol4": "第四卷 · 天体物理、相对论与宇宙学",
    "vol5": "第五卷 · 凝聚态物理、材料科学与宏观量子态",
    "vol6": "第六卷 · 光学、原子操控、信息科技与交叉前沿",
    "vol7": "第七卷 · 诺贝尔物理学奖的制度、停颁年份、争议与遗珠",
    "vol8": "附录 · 历届诺贝尔物理学奖完整编年总表",
}

FONT_CONTROL_CSS = """
    html { font-size: 16px; }
    .font-controls { display: inline-flex; align-items: center; gap: 6px; }
    .font-btn {
      padding: 4px 9px;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      background: #ffffff;
      color: #0f172a;
      font-size: 13px;
      line-height: 1.2;
      cursor: pointer;
    }
    .font-btn:hover { background: #f1f5f9; }
    .font-size-label { min-width: 44px; text-align: center; font-size: 12px; color: #64748b; font-variant-numeric: tabular-nums; }
"""

FONT_CONTROL_HEAD_SCRIPT = """
  <script>
    (function() {
      const MIN_SCALE = 80;
      const MAX_SCALE = 150;
      const STEP = 10;
      const STORAGE_KEY = 'nobel_physics_font_scale';

      function getSavedScale() {
        try {
          const raw = Number(localStorage.getItem(STORAGE_KEY));
          if (!Number.isFinite(raw)) return 100;
          return Math.min(MAX_SCALE, Math.max(MIN_SCALE, raw));
        } catch (_) {
          return 100;
        }
      }

      function applyFontScale(scale) {
        const clamped = Math.min(MAX_SCALE, Math.max(MIN_SCALE, scale));
        document.documentElement.style.fontSize = (16 * clamped / 100) + 'px';
        try {
          localStorage.setItem(STORAGE_KEY, String(clamped));
        } catch (_) {}
        document.querySelectorAll('[data-font-scale-label]').forEach(el => {
          el.textContent = clamped + '%';
        });
      }

      window.__bookFontControl = {
        step(delta) {
          applyFontScale(getSavedScale() + delta * STEP);
        },
        reset() {
          applyFontScale(100);
        }
      };

      applyFontScale(getSavedScale());
    })();
  </script>
"""

FONT_CONTROL_HTML = """
    <div class="font-controls" role="group" aria-label="调节字体大小">
      <button type="button" class="font-btn" onclick="window.__bookFontControl.step(-1)" title="缩小字体">A-</button>
      <span class="font-size-label" data-font-scale-label>100%</span>
      <button type="button" class="font-btn" onclick="window.__bookFontControl.step(1)" title="放大字体">A+</button>
      <button type="button" class="font-btn" onclick="window.__bookFontControl.reset()" title="恢复默认字号">重置</button>
    </div>
"""


def protect_math_blocks(md_text: str) -> tuple[str, list[str]]:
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


def extract_title_and_body(md_text: str, fallback_title: str) -> tuple[str, str]:
    """提取 Markdown 首行 '# 标题' 作为正式章节名，并避免正文重复渲染两个 H1。"""
    lines = md_text.splitlines()
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("# ") and not stripped.startswith("## "):
            title = stripped[2:].strip()
            remaining = "\n".join(lines[:i] + lines[i + 1 :]).lstrip()
            return title, remaining
        break
    return fallback_title, md_text


def build_cover_svg() -> str:
    """生成高清晰度矢量学术封面，无需额外外部图片依赖。"""
    safe_author = html.escape(BOOK_AUTHOR)
    return f"""
    <svg viewBox="0 0 300 400" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:100%;display:block;border-radius:6px 12px 12px 6px;">
      <defs>
        <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#0b132b"/>
          <stop offset="55%" stop-color="#1c2541"/>
          <stop offset="100%" stop-color="#090d16"/>
        </linearGradient>
        <linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#f59e0b"/>
          <stop offset="50%" stop-color="#fde68a"/>
          <stop offset="100%" stop-color="#d97706"/>
        </linearGradient>
      </defs>
      <rect width="300" height="400" fill="url(#bgGrad)"/>
      <rect x="0" y="0" width="10" height="400" fill="#d97706"/>
      <rect x="10" y="0" width="2" height="400" fill="rgba(255,255,255,0.2)"/>
      <rect x="20" y="16" width="264" height="368" fill="none" stroke="rgba(251,191,36,0.35)" stroke-width="1"/>

      <g transform="translate(155, 195)" opacity="0.28">
        <ellipse rx="88" ry="30" fill="none" stroke="#38bdf8" stroke-width="1.2" transform="rotate(-28)"/>
        <ellipse rx="88" ry="30" fill="none" stroke="#fbbf24" stroke-width="1.2" transform="rotate(32)"/>
        <ellipse rx="88" ry="30" fill="none" stroke="#a78bfa" stroke-width="1.2" transform="rotate(90)"/>
        <circle r="6" fill="#fbbf24"/>
        <circle cx="76" cy="-14" r="3" fill="#38bdf8"/>
        <circle cx="-64" cy="22" r="3" fill="#fde68a"/>
      </g>

      <text x="155" y="48" text-anchor="middle" fill="#fbbf24" font-size="10" font-family="sans-serif" letter-spacing="2.5">NOBEL PRIZE IN PHYSICS</text>
      <text x="155" y="66" text-anchor="middle" fill="#94a3b8" font-size="11" font-family="monospace" letter-spacing="2">1901 — 2026</text>

      <text x="155" y="122" text-anchor="middle" fill="#ffffff" font-size="25" font-weight="bold" font-family="serif, 'Noto Serif SC', SimSun">诺贝尔物理学奖</text>
      <text x="155" y="156" text-anchor="middle" fill="url(#goldGrad)" font-size="28" font-weight="bold" font-family="serif, 'Noto Serif SC', SimSun" letter-spacing="3">全 史</text>

      <line x1="75" y1="278" x2="235" y2="278" stroke="rgba(251,191,36,0.4)" stroke-width="1"/>
      <text x="155" y="300" text-anchor="middle" fill="#cbd5e1" font-size="11" font-family="sans-serif">百年物理群星 · 实验破局 · 公式直觉</text>

      <text x="155" y="352" text-anchor="middle" fill="#fde68a" font-size="13" font-weight="bold" font-family="sans-serif" letter-spacing="1.5">著 / {safe_author}</text>
      <text x="155" y="370" text-anchor="middle" fill="#64748b" font-size="9" font-family="sans-serif">OPEN SCIENCE EDITION</text>
    </svg>
    """


def build_book() -> None:
    chapters_dir = Path("chapters")
    out_dir = Path("public")
    out_dir.mkdir(parents=True, exist_ok=True)

    custom_cover_name = None
    for candidate in ("cover.png", "cover.jpg", "cover.webp"):
        if Path(candidate).exists():
            shutil.copy2(candidate, out_dir / candidate)
            custom_cover_name = candidate
            break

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

        raw_text = md_file.read_text(encoding="utf-8")
        clean_title, body_md = extract_title_and_body(raw_text, md_file.stem)

        chapters_meta.append({
            "md_file": md_file,
            "vol_key": vol_key,
            "chapter_title": clean_title,
            "body_md": body_md,
            "out_name": f"{slug_base}.html",
        })

    grouped_links = defaultdict(list)
    volume_order = []

    for idx, item in enumerate(chapters_meta):
        vol_key = item["vol_key"]
        chapter_title = item["chapter_title"]
        out_name = item["out_name"]
        vol_label = VOLUME_TITLES.get(vol_key, "正文篇章")

        protected_text, math_placeholders = protect_math_blocks(item["body_md"])
        body_html = markdown.markdown(
            protected_text, extensions=["extra", "toc", "tables", "fenced_code"]
        )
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
  <meta name="author" content="{html.escape(BOOK_AUTHOR)}" />
  <title>{html.escape(chapter_title)} - {html.escape(BOOK_TITLE)}</title>
  {FONT_CONTROL_HEAD_SCRIPT}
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
    {FONT_CONTROL_CSS}
    body {{ max-width: 800px; margin: 36px auto; padding: 0 20px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 1rem; line-height: 1.85; color: #1f2937; }}
    nav.top-nav {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 24px; padding-bottom: 12px; border-bottom: 1px solid #e5e7eb; font-size: 0.875rem; color: #6b7280; }}
    .top-nav-right {{ display: flex; align-items: center; gap: 12px; }}
    a {{ color: #0969da; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    h1 {{ font-size: 1.85em; line-height: 1.35; color: #0f172a; margin-bottom: 8px; }}
    .article-meta {{ font-size: 0.8125rem; color: #64748b; margin-bottom: 24px; }}
    blockquote {{ margin: 18px 0; padding: 12px 18px; background: #f8fafc; border-left: 4px solid #0284c7; border-radius: 0 8px 8px 0; color: #334155; }}
    table {{ width: 100%; border-collapse: collapse; margin: 20px 0; font-size: 0.875rem; display: block; overflow-x: auto; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 10px 12px; text-align: left; }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    pre {{ background: #f6f8fa; padding: 14px; overflow-x: auto; border-radius: 8px; font-size: 0.8125rem; }}
    .mermaid {{ margin: 24px 0; text-align: center; overflow-x: auto; }}
    .chapter-pager {{ display: flex; justify-content: space-between; gap: 16px; margin-top: 44px; padding-top: 20px; border-top: 1px solid #e5e7eb; }}
    .nav-btn {{ display: inline-block; padding: 10px 14px; border: 1px solid #d0d7de; border-radius: 8px; background: #f8fafc; max-width: 48%; word-break: break-word; font-size: 0.875rem; }}
    .nav-btn:hover {{ background: #eef2f6; text-decoration: none; }}
    .nav-placeholder {{ display: inline-block; width: 48%; }}
    .site-footer {{ margin-top: 32px; padding-top: 16px; border-top: 1px dashed #e2e8f0; text-align: center; font-size: 0.8125rem; color: #64748b; }}
  </style>
</head>
<body>
  <nav class="top-nav">
    <a href="index.html">← 返回全书总目录</a>
    <div class="top-nav-right">
      <span>{html.escape(vol_label)}</span>
      {FONT_CONTROL_HTML}
    </div>
  </nav>
  <h1>{html.escape(chapter_title)}</h1>
  <div class="article-meta">作者：{html.escape(BOOK_AUTHOR)} ｜ 出自《{html.escape(BOOK_TITLE)}》</div>
  <article>{body_html}</article>
  <footer class="chapter-pager">
    {prev_html}
    {next_html}
  </footer>
  <div class="site-footer">
    © 2026 {html.escape(BOOK_AUTHOR)} · {html.escape(BOOK_TITLE)}（{html.escape(BOOK_LICENSE)}）
  </div>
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
            toc_blocks.append(f'<section class="vol-card"><h2>前言</h2><ul>{items_html}</ul></section>')
        else:
            vol_heading = VOLUME_TITLES.get(vol_key, vol_key)
            toc_blocks.append(f'<section class="vol-card"><h2>{html.escape(vol_heading)}</h2><ul>{items_html}</ul></section>')

    if not toc_blocks:
        toc_blocks.append("<p>尚未检测到 chapters/ 下的 .md 章节文件。</p>")

    if custom_cover_name:
        cover_visual_html = f'<img src="{html.escape(custom_cover_name)}" alt="{html.escape(BOOK_TITLE)} 封面" style="width:100%;height:100%;object-fit:cover;border-radius:8px;display:block;" />'
    else:
        cover_visual_html = build_cover_svg()

    first_chapter_btn = (
        f'<a class="btn-primary" href="{html.escape(chapters_meta[0]["out_name"])}">开始阅读：{html.escape(chapters_meta[0]["chapter_title"])} →</a>'
        if chapters_meta
        else ""
    )

    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="author" content="{html.escape(BOOK_AUTHOR)}" />
  <title>{html.escape(BOOK_TITLE)} - {html.escape(BOOK_AUTHOR)}</title>
  {FONT_CONTROL_HEAD_SCRIPT}
  <style>
    {FONT_CONTROL_CSS}
    body {{ max-width: 860px; margin: 36px auto; padding: 0 20px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 1rem; line-height: 1.8; color: #1f2937; background: #f8fafc; }}
    .index-toolbar {{ display: flex; justify-content: flex-end; margin-bottom: 14px; }}
    .hero-card {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 32px;
      padding: 34px;
      margin-bottom: 36px;
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
      border-radius: 16px;
      color: #f8fafc;
      box-shadow: 0 18px 38px rgba(15, 23, 42, 0.22);
    }}
    .cover-box {{
      flex: 0 0 210px;
      width: 210px;
      height: 280px;
      box-shadow: -8px 12px 24px rgba(0, 0, 0, 0.45);
      border-radius: 6px 12px 12px 6px;
    }}
    .hero-info {{ flex: 1; min-width: 250px; }}
    .hero-badge {{ display: inline-block; font-size: 0.75rem; color: #fbbf24; background: rgba(251, 191, 36, 0.14); border: 1px solid rgba(251, 191, 36, 0.35); padding: 2px 10px; border-radius: 999px; margin-bottom: 12px; }}
    .hero-info h1 {{ margin: 0 0 8px 0; font-size: 1.75rem; line-height: 1.3; color: #ffffff; border: none; }}
    .hero-sub {{ font-size: 0.9375rem; color: #94a3b8; margin-bottom: 14px; }}
    .hero-author {{ font-size: 0.9375rem; color: #fde68a; font-weight: 600; margin-bottom: 14px; }}
    .hero-desc {{ font-size: 0.875rem; line-height: 1.75; color: #cbd5e1; margin-bottom: 22px; }}
    .hero-actions {{ display: flex; flex-wrap: wrap; gap: 12px; }}
    .btn-primary {{ background: #f59e0b; color: #0f172a; padding: 10px 20px; border-radius: 8px; font-weight: 700; text-decoration: none; font-size: 0.875rem; }}
    .btn-primary:hover {{ background: #fbbf24; text-decoration: none; }}
    .btn-secondary {{ background: rgba(255, 255, 255, 0.1); color: #f8fafc; padding: 10px 16px; border-radius: 8px; text-decoration: none; font-size: 0.875rem; border: 1px solid rgba(255, 255, 255, 0.22); }}
    .btn-secondary:hover {{ background: rgba(255, 255, 255, 0.18); text-decoration: none; }}
    .vol-card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 20px 26px; margin-bottom: 20px; box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03); }}
    .vol-card h2 {{ margin: 0 0 12px 0; font-size: 1.18em; color: #0f172a; padding-bottom: 10px; border-bottom: 1px solid #f1f5f9; }}
    .vol-card ul {{ margin: 0; padding-left: 20px; line-height: 2.1; }}
    a {{ color: #0969da; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    .home-footer {{ text-align: center; font-size: 0.8125rem; color: #64748b; margin-top: 36px; padding-bottom: 20px; }}
  </style>
</head>
<body>
  <div class="index-toolbar">
    {FONT_CONTROL_HTML}
  </div>
  <header class="hero-card">
    <div class="cover-box">{cover_visual_html}</div>
    <div class="hero-info">
      <div class="hero-badge">开源科学史读本 · 已收录 {len(chapters_meta)} 篇深度长文</div>
      <h1>{html.escape(BOOK_TITLE)}</h1>
      <div class="hero-sub">{html.escape(BOOK_SUBTITLE)}</div>
      <div class="hero-author">作者：{html.escape(BOOK_AUTHOR)}</div>
      <div class="hero-desc">
        立足诺贝尔奖官方档案与原始科学论文，用基础物理直觉拆解百年核心公式，还原大师们在实验室破局、科研抉择与时代洪流中的真实面孔。
      </div>
      <div class="hero-actions">
        {first_chapter_btn}
        <a class="btn-secondary" href="{html.escape(REPO_URL)}" target="_blank">GitHub 开源仓库</a>
      </div>
    </div>
  </header>

  <main>
    {''.join(toc_blocks)}
  </main>

  <footer class="home-footer">
    作者：{html.escape(BOOK_AUTHOR)} ｜ 采用 {html.escape(BOOK_LICENSE)} 免费分享
  </footer>
</body>
</html>"""

    (out_dir / "index.html").write_text(index_html, encoding="utf-8")


if __name__ == "__main__":
    build_book()