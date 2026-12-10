"""Shared top bar for the story pages, so readers can switch between the Minnesota and U.S. views."""

CSS = """
  .sitenav { position:sticky; top:0; z-index:1000; background:#0b2647; color:#fff;
             font-family:Inter, system-ui, -apple-system, sans-serif; }
  .sitenav .in { max-width:1100px; margin:0 auto; padding:0 20px; display:flex; align-items:center;
                 justify-content:space-between; height:48px; gap:12px; }
  .sitenav .brand { font-weight:700; font-size:15px; color:#fff; text-decoration:none; white-space:nowrap; }
  .sitenav .tabs { display:flex; gap:4px; background:rgba(255,255,255,.1); border-radius:999px; padding:3px; }
  .sitenav .tabs a { color:#dbe6f3; text-decoration:none; font-size:14px; padding:6px 14px; border-radius:999px; white-space:nowrap; }
  .sitenav .tabs a.on { background:#fff; color:#0b2647; font-weight:600; }
  .sitenav .code { color:#dbe6f3; font-size:14px; text-decoration:none; white-space:nowrap; }
  @media (max-width:560px) { .sitenav .brand, .sitenav .code { display:none; } .sitenav .in { justify-content:center; } }
"""


def bar(active, root):
    """active: 'mn' or 'us'. root: relative path to the site root ('' or '../')."""
    on = lambda k: ' class="on"' if k == active else ""
    return f"""<nav class="sitenav"><div class="in">
  <a class="brand" href="{root}">U.S. Water Access</a>
  <div class="tabs"><a href="{root}"{on('mn')}>Minnesota</a><a href="{root}us/"{on('us')}>United States</a></div>
  <a class="code" href="https://github.com/louiserosenbaum/US-water-access">Code &amp; method &rarr;</a>
</div></nav>"""


TERMS_CSS = """
  .terms { background:#efece0; border:1px solid #e3dfcf; border-radius:14px; padding:18px 22px; margin-top:22px; }
  .terms h3 { margin:0 0 10px; font-size:16px; }
  .terms .tgrid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px 28px; }
  .terms .tgrid b { font-size:15px; }
  .terms .tgrid p { margin:4px 0 0; font-size:14px; line-height:1.5; color:#5f6b76; }
"""

TERMS = {
    "violation": ("Health-based violation", "A water system broke a rule meant to protect health, like having too much of a contaminant "
                  "in the water or skipping required treatment."),
    "community": ("Public water (community system)", "A system that serves the same people year-round, like a city utility or a "
                  "mobile home park. It doesn't include private wells."),
    "small": ("Small system", "One that serves fewer than 500 people. Small systems have the most violations everywhere, "
              "so comparisons here use them."),
    "tribal": ("Tribal systems", "Tribes are sovereign nations, so the federal EPA oversees their water systems instead of the state."),
}


def terms_box(keys):
    items = "".join(f"<div><b>{TERMS[k][0]}</b><p>{TERMS[k][1]}</p></div>" for k in keys)
    words = {2: "Two", 3: "Three", 4: "Four"}.get(len(keys), str(len(keys)))
    return f'<section class="terms"><h3>{words} terms this page uses</h3><div class="tgrid">{items}</div></section>'
