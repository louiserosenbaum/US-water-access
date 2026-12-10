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
