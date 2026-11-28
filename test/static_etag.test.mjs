// The app shell is served so a deploy reaches browsers at once (server/static.js): code revalidates, and its validator is made from the
// file's BYTES, so an edit that keeps the size (and, on serverless hosts, the mtime) still changes it.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
const { bytesEtag, REVALIDATE } = await import('../server/static.js');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'static-'));
const put = (name, text, mtime) => { const f = path.join(dir, name); fs.writeFileSync(f, text); if (mtime) fs.utimesSync(f, mtime, mtime); return f; };

test('same size and same mtime but different bytes -> different validator (sw.js v14 -> v15)', () => {
  const T = new Date('2020-01-01T00:00:00Z');
  const a = put('a-sw.js', "const VERSION = 'aur-shell-v14';", T), b = put('b-sw.js', "const VERSION = 'aur-shell-v15';", T);
  assert.equal(fs.statSync(a).size, fs.statSync(b).size); assert.equal(fs.statSync(a).mtimeMs, fs.statSync(b).mtimeMs);
  assert.notEqual(bytesEtag(a), bytesEtag(b));
});
test('same bytes -> same validator, and it is a strong one (no W/ prefix)', () => {
  const a = put('c.js', 'export const x = 1;'), b = put('d.js', 'export const x = 1;');
  assert.equal(bytesEtag(a), bytesEtag(b)); assert.match(bytesEtag(a), /^"[A-Za-z0-9_-]+"$/);
});
test('editing a file changes its validator (the remembered hash follows size/mtime)', () => {
  const f = put('e.js', 'one', new Date('2021-01-01T00:00:00Z')); const before = bytesEtag(f);
  put('e.js', 'two', new Date('2021-01-01T00:00:05Z'));
  assert.notEqual(bytesEtag(f), before);
});
test('only the app code revalidates; fonts, icons and pictures keep a normal cache', () => {
  for (const f of ['/js/app.js', '/css/styles.css', '/index.html', '/sw.js', '/manifest.webmanifest', '/x/data.json']) assert.ok(REVALIDATE.test(f), f);
  for (const f of ['/fonts/a.woff2', '/icon.png', '/icon.svg', '/hero.jpg', '/a.mp3']) assert.ok(!REVALIDATE.test(f), f);
});
