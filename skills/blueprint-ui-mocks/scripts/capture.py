#!/usr/bin/env python3
"""Serve a working copy of a frontend and save rendered pages from it as mocks.

    python3 capture.py <folder to serve> <bundle>/ui/mocks [--port 8790]

Open the page in a browser, drive it into a state, then run this in the page:

    await import('/__capture.js').then(m => m.save('ask--answer'))

The page is saved as ask--answer.html: form values kept, styles and images inlined, scripts
removed, and a modal dialog pinned where it was shown. Listens on 127.0.0.1 only.
"""
import argparse
import functools
import http.server
import pathlib
import re

JS = r"""
const dataUri = async url => {
  const blob = await (await fetch(url)).blob();
  return new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(blob); });
};
const inlineUrls = async (css, base) => {
  for (const [whole, , ref] of [...css.matchAll(/url\((['"]?)([^'")]+)\1\)/g)]) {
    if (/^(data:|#)/.test(ref)) continue;
    try { css = css.replaceAll(whole, `url("${await dataUri(new URL(ref, base))}")`); } catch { console.warn('not inlined', ref); }
  }
  return css;
};
export async function save(name) {
  const notes = [], root = document.documentElement, copy = root.cloneNode(true);
  const live = [...root.querySelectorAll('*')], twin = [...copy.querySelectorAll('*')];
  for (let i = 0; i < live.length; i++) {
    const a = live[i], b = twin[i], tag = a.localName;
    if (tag === 'input') {
      if (!['file', 'password'].includes(a.type)) b.setAttribute('value', a.value);
      b.toggleAttribute('checked', a.checked);
    } else if (tag === 'textarea') b.textContent = a.value;
    else if (tag === 'option') b.toggleAttribute('selected', a.selected);
    else if (tag === 'canvas') { try { const im = document.createElement('img'); im.src = a.toDataURL(); im.className = a.className; b.replaceWith(im); } catch { notes.push('canvas not saved'); } }
    else if (tag === 'img' && a.currentSrc && !a.currentSrc.startsWith('data:')) {
      try { b.src = await dataUri(a.currentSrc); b.removeAttribute('srcset'); } catch { notes.push('image not inlined: ' + a.currentSrc); }
    } else if (tag === 'link' && a.rel.includes('stylesheet')) {
      try { const s = document.createElement('style'); s.textContent = await inlineUrls(await (await fetch(a.href)).text(), a.href); b.replaceWith(s); }
      catch { notes.push('stylesheet not inlined: ' + a.href); }
    } else if (tag === 'style') {
      // Styles added by script (CSS-in-JS) exist only as rules, not as text.
      const text = a.textContent.trim() || [...(a.sheet?.cssRules || [])].map(r => r.cssText).join('\n');
      b.textContent = await inlineUrls(text, location.href);
    } else if (tag === 'dialog' && a.matches(':modal')) {
      const box = a.getBoundingClientRect(), shade = getComputedStyle(a, '::backdrop').backgroundColor;
      b.setAttribute('data-mock-modal', '');
      b.style.cssText += `;position:fixed;top:${box.top}px;left:0;right:0;margin:0 auto;z-index:2147483647;box-shadow:0 0 0 200vmax ${shade}`;
    }
    if (a.shadowRoot) notes.push('shadow DOM not saved: ' + tag);
    for (const at of [...b.attributes]) if (/^on/.test(at.name)) b.removeAttribute(at.name);
  }
  copy.querySelectorAll('script,noscript,base,link:not([rel~=icon]),link[rel~=icon]:not([href^="data:"])').forEach(n => n.remove());
  const r = await fetch('/__save/' + encodeURIComponent(name), {
    method: 'POST', headers: { 'X-Capture': '1' }, body: '<!DOCTYPE html>\n' + copy.outerHTML });
  return { saved: r.ok, message: await r.text(), notes };
}
"""


class Handler(http.server.SimpleHTTPRequestHandler):
    mocks = None

    def reply(self, code, text, kind="text/plain"):
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.split("?")[0] == "/__capture.js":
            return self.reply(200, JS, "text/javascript")
        return super().do_GET()

    def do_POST(self):
        name = re.fullmatch(r"/__save/([a-z0-9]+(?:-+[a-z0-9]+)*)", self.path)
        # The custom header stops other websites open in the same browser from posting here.
        if not name or not self.headers.get("X-Capture"):
            return self.reply(400, "names use a-z, 0-9 and hyphens, for example ask--answer")
        target = self.mocks / f"{name[1]}.html"
        target.write_bytes(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        return self.reply(200, f"{target} ({target.stat().st_size} bytes)")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("mocks")
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args()
    Handler.mocks = pathlib.Path(args.mocks).resolve()
    Handler.mocks.mkdir(parents=True, exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port),
                                             functools.partial(Handler, directory=args.folder))
    print(f"http://127.0.0.1:{args.port}/ serving {args.folder}, saving to {Handler.mocks}", flush=True)
    server.serve_forever()
