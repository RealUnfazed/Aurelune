"""Download rings with REAL concurrent downloads, measured frame by frame.

dl_ring.py fakes the download events. This one clicks the real buttons and runs the real downloads.js (streaming, AES-GCM chunks, IndexedDB)
against a stream that behaves like the production file host: dribbled in small pieces and, in the main case, WITHOUT a Content-Length, so the
size is unknown for the whole download and the ring is in its indeterminate "spinning" state the entire time (also run with a known size).

What the listener sees is what is measured: every animation frame, the angle of every spinning ring. A ring that is restarted or rebuilt at a
different angle shows up as a JUMP (it "goes wild"); rings that were started at different moments show up as a large phase SPREAD.
  - rows: one ring per button, never rebuilt, no jumps, all rings turning in step
  - player bar: it is redrawn on every play/pause (re-creating its ring), and the ring must still carry on without a jump
  - known size: the spinning ring finishes its turn and stops at 12 o'clock instead of snapping back from a random angle
(python3 test/integration/dl_ring_real.py against a server on :3000 with the demo seed; BASE=http://host:port to point elsewhere)"""
import json, os, sys
from playwright.sync_api import sync_playwright
BASE=os.environ.get('BASE','http://127.0.0.1:3000'); API=BASE+'/api/v1'
N=5
ONLY={x for x in os.environ.get('ONLY','').split(',') if x}   # ONLY=phone,player to run just those scenarios
want=lambda n: not ONLY or n in ONLY
ok=bad=0
def ck(n,c,x=''):
    global ok,bad
    ok+=bool(c); bad+=not c; print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))

INIT = r"""
(() => {
  // ---- a CDN-like download stream: ~3 MB in 60 KB pieces, one piece per 45 ms after a 700 ms wait for the first byte;
  //      Content-Length only in 'known' mode ----
  const realFetch = window.fetch.bind(window);
  window.__dlMode = 'unknown';
  window.fetch = (input, init) => {
    const url = typeof input === 'string' ? input : input.url;
    if (!/[?&]dl=1/.test(url)) return realFetch(input, init);
    const SIZE = 3000000, STEP = 60000, EVERY = 45; let sent = 0, first = true;
    const stream = new ReadableStream({
      async pull(c) {
        await new Promise((r) => setTimeout(r, first ? 700 : EVERY)); first = false;
        if (init?.signal?.aborted) return c.error(new DOMException('Aborted', 'AbortError'));
        const n = Math.min(STEP, SIZE - sent); c.enqueue(new Uint8Array(n)); sent += n; if (sent >= SIZE) c.close();
      },
    });
    const headers = { 'content-type': 'audio/mpeg' }; if (window.__dlMode === 'known') headers['content-length'] = String(SIZE);
    return Promise.resolve(new Response(stream, { status: 200, headers }));
  };

  // ---- measurements ----
  const S = window.__m = { creates: {}, jumps: [], settle: [], spread: 0, frames: 0, prev: {}, turn: {} };
  const keyOf = (r) => r.closest('[data-dl]')?.dataset.dl || '?';
  const where = (r) => r.closest('#player-bar') ? 'bar' : r.closest('#full-player, .fp') ? 'full' : 'row';
  const ang = (r) => { const m = new DOMMatrix(getComputedStyle(r).transform); return (Math.atan2(m.b, m.a) * 180 / Math.PI + 360) % 360; };
  new MutationObserver((ms) => { for (const m of ms) for (const n of m.addedNodes) {
    if (n.nodeType !== 1) continue;
    for (const r of (n.matches?.('svg.dl-ring') ? [n] : [...(n.querySelectorAll?.('svg.dl-ring') || [])])) { const k = keyOf(r) + '@' + where(r); S.creates[k] = (S.creates[k] || 0) + 1; }
  } }).observe(document, { childList: true, subtree: true });
  // the moment a ring stops spinning: what angle was it at?
  new MutationObserver((ms) => { for (const m of ms) {
    const r = m.target;
    if (r.nodeType === 1 && r.matches?.('svg.dl-ring') && (m.oldValue || '').includes('spin') && !r.classList.contains('spin')) { const p = S.prev[keyOf(r) + '@' + where(r)]; if (p) S.settle.push(Math.round(p.ang)); }
  } }).observe(document, { attributes: true, attributeFilter: ['class'], attributeOldValue: true, subtree: true });
  const loop = (ts) => {
    const seen = new Set(), angs = [];
    for (const r of document.querySelectorAll('svg.dl-ring.spin')) {
      if (!r.getClientRects().length) continue;                    // not on screen (hidden panel): nobody sees it
      const k = keyOf(r) + '@' + where(r);
      if (seen.has(k)) { S.twins = (S.twins || 0) + 1; continue; }   // two rings for one button in the same frame (old one not gone yet): judge the first only
      seen.add(k);
      const a = ang(r); angs.push(a);
      const p = S.prev[k];
      if (p && ts - p.t < 60) {                                   // the same button, seen on the previous frame: has the ring moved smoothly?
        const dev = (((a - p.ang - 360 * (ts - p.t) / 1000) % 360) + 540) % 360 - 180;
        if (Math.abs(dev) > 40) { const an = r.getAnimations()[0]; S.jumps.push({ k, dev: Math.round(dev), from: Math.round(p.ang), to: Math.round(a), same: p.el === r, delay: r.style.animationDelay, pending: an?.pending, frameDt: Math.round(ts - p.t), tl: Math.round(document.timeline.currentTime), ts: Math.round(ts) }); }
        const T = S.turn[k] || (S.turn[k] = { deg: 0, ms: 0 });  // how far it really turned (signed: a ring restarted on every event sits frozen near 12 o'clock)
        T.deg += 360 * (ts - p.t) / 1000 + dev; T.ms += ts - p.t;
      }
      S.prev[k] = { ang: a, t: ts, el: r };
    }
    for (const k of Object.keys(S.prev)) if (!seen.has(k)) delete S.prev[k];
    if (angs.length > 1) {                                         // phase spread = the smallest arc that holds every ring's angle
      angs.sort((x, y) => x - y); let gap = 360 - (angs[angs.length - 1] - angs[0]);
      for (let i = 1; i < angs.length; i++) gap = Math.max(gap, angs[i] - angs[i - 1]);
      S.spread = Math.max(S.spread, 360 - gap);
    }
    S.frames++; requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
})();
"""
circ=lambda a: min(a%360, 360-(a%360))

def scenario(b, name, url, row, mode, player=False):
    print(f'\n--- {name}: {mode} size{", player bar redrawn 4x" if player else ""} ---')
    ctx=b.new_context(viewport={'width':1366,'height':900}, service_workers='block'); ctx.add_init_script(INIT)
    ctx.request.post(API+'/auth/login',data={'login':'admin@aurelune.local','password':'aurelune-admin'})
    pg=ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(BASE+url); pg.wait_for_selector(row+' [data-dl]'); pg.wait_for_timeout(1500)
    ck('downloads are available in this browser', pg.evaluate('import("/js/downloads.js").then(m=>!!m.downloads.ready)'))
    pg.evaluate(f'window.__dlMode={mode!r}')
    if player:
        pg.query_selector_all('.trow')[0].dblclick(); pg.wait_for_selector('#player-bar [data-dl]'); pg.wait_for_timeout(800)
    rows=pg.query_selector_all(row)[:N]; n=len(rows)
    ck(f'{n} rows to download from', n>=3, n)
    for r in rows: r.hover(); r.query_selector('[data-dl]').click(); pg.wait_for_timeout(120)
    if player:
        for _ in range(4): pg.click('#p-toggle'); pg.wait_for_timeout(600)
    for _ in range(120):
        if pg.evaluate('import("/js/downloads.js").then(m=>m.downloads.active.size)')==0: break
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(300)
    done=pg.evaluate('import("/js/downloads.js").then(m=>m.downloads.index.size)'); m=pg.evaluate('window.__m')
    row_c={k:v for k,v in m['creates'].items() if k.endswith('@row')}; bar_c={k:v for k,v in m['creates'].items() if k.endswith('@bar')}
    rps={k:t['deg']/360/(t['ms']/1000) for k,t in m['turn'].items() if t['ms']>=500}
    print(f'  frames={m["frames"]}  ring creations: rows={row_c and sorted(set(row_c.values()))} bar={bar_c}  jumps={len(m["jumps"])} {m["jumps"][:2]}  twins={m.get("twins",0)}  max phase spread={m["spread"]:.0f}°  turns/s={[round(v,2) for v in sorted(rps.values())]}  stop angles={m["settle"]}')
    ck(f'all {n} downloads finished and were saved', done==n, done)
    ck('each row got exactly ONE ring (never rebuilt)', len(row_c)==n and all(v==1 for v in row_c.values()), row_c)
    ck('every ring keeps turning at about one turn per second (not frozen by constant restarts)', len(rps)>=n and all(0.7<v<1.3 for v in rps.values()), {k[-12:]:round(v,2) for k,v in rps.items()})
    ck('no ring ever jumped (a restart or rebuild at another angle)', not m['jumps'], m['jumps'][:5])
    ck('rings that run together turn in step (phase spread < 40°)', m['spread']<40, round(m['spread']))
    if mode=='known': ck('size known: every ring stopped at 12 o\'clock (finished its turn), not at a random angle', len(m['settle'])==n and all(circ(a)<30 for a in m['settle']), m['settle'])
    if player: ck('the player bar ring really was rebuilt (so this test is not vacuous)', any(v>=3 for v in bar_c.values()), bar_c)
    ck('no page errors', not errs, errs)
    ctx.close()

def phone_full_player(b):
    """The phone's full-screen player is redrawn on every play/pause too (its own download button lives there)."""
    print('\n--- phone full-screen player: unknown size, redrawn 4x ---')
    ctx=b.new_context(viewport={'width':390,'height':780}, has_touch=True, is_mobile=True, service_workers='block'); ctx.add_init_script(INIT)
    ctx.request.post(API+'/auth/login',data={'login':'admin@aurelune.local','password':'aurelune-admin'})
    pg=ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(BASE+'/'); pg.wait_for_selector('[data-play-card]',timeout=20000)
    pg.locator('[data-play-card]').first.scroll_into_view_if_needed(); pg.locator('[data-play-card] button.play-overlay').first.click(force=True)
    pg.wait_for_selector('#p-toggle-m',timeout=10000); pg.wait_for_timeout(1200)
    pg.tap('.pnow-text'); pg.wait_for_selector('#full-player [data-dl]',timeout=5000); pg.wait_for_timeout(500)
    ck('downloads are available in this browser', pg.evaluate('import("/js/downloads.js").then(m=>!!m.downloads.ready)'))
    pg.tap('#full-player [data-dl]'); pg.wait_for_timeout(800)
    for _ in range(4): pg.tap('#fp-toggle'); pg.wait_for_timeout(600)
    for _ in range(120):
        if pg.evaluate('import("/js/downloads.js").then(m=>m.downloads.active.size)')==0: break
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(300)
    done=pg.evaluate('import("/js/downloads.js").then(m=>m.downloads.index.size)'); m=pg.evaluate('window.__m')
    full_c={k:v for k,v in m['creates'].items() if k.endswith('@full')}
    rps={k:t['deg']/360/(t['ms']/1000) for k,t in m['turn'].items() if t['ms']>=500 and k.endswith('@full')}
    print(f'  frames={m["frames"]}  full-player ring creations={full_c}  jumps={len(m["jumps"])} {m["jumps"][:3]}  turns/s={[round(v,2) for v in rps.values()]}')
    ck('the download finished and was saved', done==1, done)
    ck('the full player ring really was rebuilt (so this test is not vacuous)', any(v>=3 for v in full_c.values()), full_c)
    ck('it kept turning at about one turn per second across the rebuilds', len(rps)==1 and all(0.7<v<1.3 for v in rps.values()), rps)
    ck('and never jumped', not m['jumps'], m['jumps'][:5])
    ck('no page errors', not errs, errs)
    ctx.close()

with sync_playwright() as p:
    b=p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    if want('search'): scenario(b,'search results','/#/search?q=a','.trow','unknown')
    if want('player'): scenario(b,'player bar','/#/search?q=a','.trow','unknown',player=True)
    ctx=b.new_context(service_workers='block'); ctx.request.post(API+'/auth/login',data={'login':'admin@aurelune.local','password':'aurelune-admin'})
    home=ctx.request.get(API+'/home').json(); srch=ctx.request.get(API+'/search?q=a').json()
    albums=sorted(srch.get('albums',[]), key=lambda a: -len(ctx.request.get(API+f'/albums/{a["id"]}').json().get('tracks',[])))
    shows=sorted((home.get('shows') or [])+(srch.get('shows') or []), key=lambda s: -len(ctx.request.get(API+f'/shows/{s["id"]}').json().get('episodes',[])))
    nep=len(ctx.request.get(API+f'/shows/{shows[0]["id"]}').json().get('episodes',[])) if shows else 0
    ctx.close()
    if not want('album'): pass
    elif albums: scenario(b,'album page','/#/album/'+str(albums[0]['id']),'.trow','known')
    else: print('SKIP album page (demo seed has no album)')
    if not want('episodes'): pass
    elif nep>=3: scenario(b,'podcast episodes','/#/show/'+str(shows[0]['id']),'.erow','unknown')
    else: print(f'SKIP podcast episodes (best show in the seed has {nep} episodes)')
    if want('phone'): phone_full_player(b)
    b.close()
print(f'\n{ok} passed, {bad} failed'); raise SystemExit(1 if bad else 0)
