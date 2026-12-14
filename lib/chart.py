"""An eval report's numbers as horizontal bars, in a page T3's `html_render` shows in a thread.

`bars(title, groups)` returns a full HTML document: one group per model, one bar per series in
it, each sized by its share (`num/den`) and labelled with the count. `height(groups)` is the
frame height `html_render` asks for, so the page needs no `html_preview` to measure it. Colours are T3's theme
variables, so the page reads in light and dark mode alike; outside T3 any browser opens it.
"""

from html import escape

CSS = """
body{font-family:var(--font-sans);margin:0}
h1{font-size:15px;margin:0 0 12px}
.group{margin:0 0 12px}
.name{font-size:13px;margin:0 0 4px}
.row{display:flex;align-items:center;gap:8px;font-size:12px;margin:2px 0}
.label{width:180px;color:var(--muted-foreground)}
.track{flex:1;height:14px;border-radius:var(--radius);background:var(--muted)}
.bar{height:14px;border-radius:var(--radius)}
.value{width:110px;font-family:var(--font-mono)}
"""


def height(groups):
    """The page's height in CSS pixels: the title, then each group's name and bars."""
    return 16 + 30 + sum(24 + 20 * len(series) for _, series in groups)


def bars(title, groups):
    """groups: [(group label, [(series label, num, den)])]; a series with den 0 shows as unmeasured."""
    out = [f"<!doctype html><html><head><meta charset=utf-8><style>{CSS}</style></head><body>",
           f"<h1>{escape(title)}</h1>"]
    for name, series in groups:
        out.append(f'<div class=group><div class=name>{escape(name)}</div>')
        for i, (label, num, den) in enumerate(series):
            share = round(100 * num / den) if den else 0
            value = f"{num}/{den} ({share}%)" if den else "none measured"
            out.append(f'<div class=row><span class=label>{escape(label)}</span><span class=track>'
                       f'<div class=bar style="width:{share}%;background:var(--chart-{i % 6 + 1})"></div>'
                       f'</span><span class=value>{value}</span></div>')
        out.append("</div>")
    out.append("</body></html>\n")
    return "".join(out)
