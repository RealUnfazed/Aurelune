"""Download button ring: with several downloads running, the ring must keep turning smoothly instead of restarting on every event.
   (python3 test/integration/dl_ring.py against a server on :3000 with the demo seed)"""
from playwright.sync_api import sync_playwright
BASE='http://127.0.0.1:3000'; API=BASE+'/api/v1'
ok=bad=0
def ck(n,c,x=''):
    global ok,bad
    ok+=bool(c); bad+=not c; print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))

with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':1280,'height':900}, service_workers='block')
    ctx.request.post(API+'/auth/login',data={'login':'admin@aurelune.local','password':'aurelune-admin'})
    tr=ctx.request.get(API+'/home').json()['trending'][:5]
    pg=ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(BASE+'/#/search?q=a'); pg.wait_for_selector('.trow'); pg.wait_for_timeout(800)
    ck('rows have download buttons', pg.query_selector_all('.trow [data-dl]').__len__()>=3)
    keys=pg.eval_on_selector_all('.trow [data-dl]','e=>e.slice(0,4).map(x=>x.dataset.dl)')
    # Pretend 4 downloads are running whose size is unknown yet (indeterminate ring) and fire the events a real
    # multi-download session fires: one per progress tick of ANY item.
    pg.evaluate('''async (keys)=>{ const m=await import("/js/downloads.js"); const d=m.downloads||m.default;
      window.__d=d; for(const k of keys) d.active.set(k,{progress:-1,loaded:0,total:0,ac:new AbortController()}); d._emit(keys[0]); }''', keys)
    pg.wait_for_timeout(300)
    pg.evaluate('window.__rings=[...document.querySelectorAll(".trow [data-dl] .dl-ring")]; window.__keys=%r'%keys)
    ck('4 rings are spinning', pg.evaluate('__rings.length')==4 and pg.evaluate('__rings.every(r=>r.classList.contains("spin"))'), pg.evaluate('__rings.length'))
    # hammer: 25 events over ~1.2 s, as simultaneous downloads do
    for i in range(25):
        pg.evaluate('(i)=>__d._emit(__keys[i%4])', i); pg.wait_for_timeout(50)
    same=pg.evaluate('(()=>{const now=[...document.querySelectorAll(".trow [data-dl] .dl-ring")];return now.length===__rings.length&&now.every((r,i)=>r===__rings[i])})()')
    ck('after 25 events the rings are the SAME elements (not rebuilt)', same)
    t=pg.evaluate('__rings.map(r=>r.getAnimations()[0]?.currentTime)')
    ck('and each animation has been running continuously (>1 s, not restarted)', all((x or 0)>1000 for x in t), t)
    # determinate progress: the arc grows without the ring being rebuilt
    pg.evaluate('(k)=>{const s=__d.active.get(k); s.progress=0.5; __d._emit(k)}', keys[0]); pg.wait_for_timeout(150)
    dash=pg.evaluate('(k)=>{const r=document.querySelector(`[data-dl="${k}"] .dl-ring`);return {spin:r.classList.contains("spin"),same:r===__rings[0],d:r.querySelectorAll("circle")[1].getAttribute("stroke-dasharray")}}', keys[0])
    c=2*3.14159265*8.5
    ck('known progress: shows the ~50% arc at once, on the same element', dash['same'] and abs(float(dash['d'].split()[0])-c*0.5)<1, dash)
    pg.wait_for_timeout(1200)   # the ring finishes the turn it is on, THEN stops (at 12 o'clock) instead of snapping back from a random angle
    ck('and then stops spinning (after finishing its turn)', pg.evaluate('(k)=>!document.querySelector(`[data-dl="${k}"] .dl-ring`).classList.contains("spin")', keys[0]))
    for i in range(10): pg.evaluate('(k)=>{const s=__d.active.get(k); s.progress=Math.min(1,s.progress+0.04); __d._emit(k)}', keys[0]); pg.wait_for_timeout(30)
    d2=pg.evaluate('(k)=>document.querySelector(`[data-dl="${k}"] .dl-ring`)===__rings[0]', keys[0])
    ck('rising progress still never rebuilds the ring', d2)
    # finishing swaps to the check icon; the others are untouched
    pg.evaluate('(k)=>{__d.active.delete(k); __d._emit(k)}', keys[1]); pg.wait_for_timeout(200)
    ck('a finished/cancelled item leaves the downloading state; the other rings keep spinning', pg.evaluate('(k)=>!document.querySelector(`[data-dl="${k}"] .dl-ring`)', keys[1]) and pg.evaluate('document.querySelector(`[data-dl="${__keys[2]}"] .dl-ring`)===__rings[2]'))
    ck('no page errors', not errs, errs)
    b.close()
print(f'\n{ok} passed, {bad} failed'); raise SystemExit(1 if bad else 0)
