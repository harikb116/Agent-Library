#!/usr/bin/env python3
"""Build ui/index.html, a browsable gallery of the mocks listed in ui/screens.json.

    python3 gallery.py <bundle>/ui
"""
import html
import json
import pathlib
import sys

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(app)s: UI mocks</title><style>
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,sans-serif;display:grid;grid-template-columns:270px 1fr;height:100vh;color:#1c1f23}
nav{overflow:auto;border-right:1px solid #d9dce0;padding:16px;background:#f7f8f9}nav h1{font-size:16px;margin:0 0 4px}
nav h2{font-size:13px;margin:18px 0 0}nav small{color:#5c646d;display:block;overflow-wrap:anywhere}
nav a{display:block;padding:5px 8px;margin:2px -8px;border-radius:5px;color:inherit;text-decoration:none}
nav a:hover{background:#e9ecef}nav a[aria-current=true]{background:#1c1f23;color:#fff}
main{display:flex;flex-direction:column;min-width:0;min-height:0}
header{padding:10px 16px;border-bottom:1px solid #d9dce0;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header p{margin:0;flex:1;min-width:200px}header select{font:inherit}
#stage{flex:1;overflow:auto;background:#cfd4d9;padding:16px}
#stage{overflow:hidden}iframe{display:block;border:0;background:#fff;transform-origin:0 0}
@media(max-width:700px){body{grid-template-columns:1fr;grid-template-rows:35vh 1fr}nav{border-right:0;border-bottom:1px solid #d9dce0}}
</style></head><body><nav><h1>%(app)s</h1><small>%(count)s mocks, extracted from the original app</small>%(nav)s</nav>
<main><header><p id="info"></p><label>Width <select id="w"><option value="">as designed</option><option>375</option><option>768</option><option>1200</option></select></label>
<a id="open" target="_blank">Open alone</a></header><div id="stage"><iframe id="f" title="Mock"></iframe></div></main>
<script>
const links=[...document.querySelectorAll('nav a')],f=document.getElementById('f'),w=document.getElementById('w');let cur;
const stage=document.getElementById('stage');
// Wide mocks are scaled down to fit, so nothing is cut off.
const size=()=>{const want=+(w.value||cur.dataset.width),room=stage.clientWidth-32,k=Math.min(1,room/want);
f.style.width=want+'px';f.style.height=(stage.clientHeight-32)/k+'px';f.style.transform=`scale(${k})`;f.style.marginLeft=Math.max(0,(room-want)/2)+'px'};
addEventListener('resize',()=>cur&&size());
function show(a){cur=a;links.forEach(l=>l.setAttribute('aria-current',l===a));f.src=a.dataset.file;
document.getElementById('open').href=a.dataset.file;document.getElementById('info').textContent=a.dataset.info;size()}
links.forEach(a=>a.onclick=()=>{setTimeout(()=>show(a))});w.onchange=size;
show(links.find(a=>a.hash===decodeURI(location.hash))||links[0]);
</script></body></html>
"""


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    ui = pathlib.Path(sys.argv[1])
    data = json.loads((ui / "screens.json").read_text(encoding="utf-8"))
    listed, shown, nav = [], [], []
    esc = lambda v: html.escape(str(v), quote=True)
    for screen in data["screens"]:
        nav.append(f"<h2>{esc(screen['title'])}</h2><small>{esc(screen.get('route', ''))}</small>")
        for state in screen["states"]:
            listed.append(state["file"])
            shown.append((state["file"], state.get("width", 1200)))
            info = f"{screen['title']}, {state['name']}. Shown when: {state.get('trigger', 'not stated')}."
            if screen.get("roles"):
                info += f" Roles: {', '.join(screen['roles'])}."
            if state.get("items"):
                info += f" Inventory: {', '.join(state['items'])}."
            nav.append(f'<a href="#{esc(state["file"])}@{esc(state.get("width", 1200))}" data-file="mocks/{esc(state["file"])}" '
                       f'data-width="{esc(state.get("width", 1200))}" data-info="{esc(info)}">{esc(state["name"])}</a>')
    present = {p.name for p in (ui / "mocks").glob("*.html")}
    problems = [f"listed but missing: {n}" for n in sorted(set(listed) - present)]
    problems += [f"not listed in screens.json: {n}" for n in sorted(present - set(listed))]
    problems += [f"listed twice: {n}" for n in sorted({f"{n} at width {w}" for n, w in shown if shown.count((n, w)) > 1})]
    if problems or not listed:
        sys.exit("\n".join(problems or ["screens.json lists no mocks"]))
    (ui / "index.html").write_text(PAGE % {"app": esc(data["app"]), "count": len(present), "nav": "".join(nav)},
                                   encoding="utf-8")
    print(f"{ui / 'index.html'}: {len(data['screens'])} screens, {len(listed)} states, {len(present)} mock files")


if __name__ == "__main__":
    main()
