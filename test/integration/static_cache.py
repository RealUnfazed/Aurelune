"""A deploy must reach the browser: the app's own code is revalidated, never served from a stale time-based cache.

  - headers: scripts, styles, the page and the service worker are `no-cache` with a strong, content-based ETag; an unchanged file answers 304,
    a changed one 200; fonts/icons keep an ordinary cache
  - in a real browser, with and without the service worker: a script changed on the server shows up after a NORMAL reload
    (before this, `max-age=1h` kept the old copy for up to an hour: a fix could be deployed and still be invisible)
(python3 test/integration/static_cache.py against a server on :3000 started from this checkout; PUB=/path/to/public if the server runs elsewhere)"""
import atexit, os, time
from playwright.sync_api import sync_playwright
BASE=os.environ.get('BASE','http://127.0.0.1:3000')
PUB=os.environ.get('PUB', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'public'))
PROBE=os.path.join(PUB,'__cache_probe.js')
ok=bad=0
def ck(n,c,x=''):
    global ok,bad
    ok+=bool(c); bad+=not c; print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
def write(v):
    open(PROBE,'w').write(f'export default {v};\n')        # same length every time: only the bytes differ
    t=time.time()+write.n; os.utime(PROBE,(t,t)); write.n+=2  # a normal edit moves the mtime forward
write.n=0
atexit.register(lambda: os.path.exists(PROBE) and os.remove(PROBE))

with sync_playwright() as p:
    b=p.chromium.launch()
    # ---------- headers ----------
    ctx=b.new_context(service_workers='block'); r=ctx.request
    for path in ('/', '/js/app.js', '/js/components.js', '/css/styles.css', '/sw.js'):
        h=r.get(BASE+path).headers
        ck(f'{path}: no-cache + strong content ETag', 'no-cache' in h.get('cache-control','') and h.get('etag','').startswith('"'), (h.get('cache-control'), h.get('etag')))
    h=r.get(BASE+'/js/app.js').headers; et=h['etag']
    ck('unchanged file + If-None-Match -> 304', r.get(BASE+'/js/app.js',headers={'If-None-Match':et}).status==304)
    ck('another validator -> 200 with the file', r.get(BASE+'/js/app.js',headers={'If-None-Match':'"x"'}).status==200)
    ck('a client-side route gets the same page, revalidated', 'no-cache' in r.get(BASE+'/artist/abc').headers.get('cache-control',''))
    hi=r.get(BASE+'/icon.svg').headers
    ck('icons keep an ordinary cache (not forced to revalidate)', 'max-age' in hi.get('cache-control','') and 'no-cache' not in hi.get('cache-control',''), hi.get('cache-control'))
    write(1); e1=r.get(BASE+'/__cache_probe.js').headers['etag']; write(2); e2=r.get(BASE+'/__cache_probe.js').headers['etag']
    ck('an edit that keeps the file size still changes the ETag', e1!=e2, (e1,e2))
    ctx.close()
    # ---------- a real browser ----------
    for sw in (False, True):
        label='service worker ON ' if sw else 'service worker OFF'
        ctx=b.new_context(service_workers='allow' if sw else 'block'); pg=ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        write(1)
        pg.goto(BASE+'/'); pg.wait_for_selector('.auth-card, .nav'); pg.wait_for_timeout(1000)
        if sw: pg.evaluate('navigator.serviceWorker.ready.then(()=>true)'); pg.reload(); pg.wait_for_selector('.auth-card, .nav'); pg.wait_for_timeout(1000)
        v1=pg.evaluate('import("/__cache_probe.js").then(m=>m.default)')
        write(2)                                                 # "deploy" a new version of a script
        pg.reload(); pg.wait_for_selector('.auth-card, .nav'); pg.wait_for_timeout(1000)   # an ordinary reload, not a hard one
        v2=pg.evaluate('import("/__cache_probe.js").then(m=>m.default)')
        ck(f'{label}: first load saw v1, and a normal reload after the change sees v2', (v1,v2)==(1,2), (v1,v2))
        ck(f'{label}: no page errors', not errs, errs)
        ctx.close()
    b.close()
if os.path.exists(PROBE): os.remove(PROBE)
print(f'\n{ok} passed, {bad} failed'); raise SystemExit(1 if bad else 0)
