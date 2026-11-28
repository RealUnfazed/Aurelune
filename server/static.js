// Serving the app itself (scripts, styles, the page) so that a deploy reaches browsers at once.
//
// The app's own code changes with every deploy, so the browser may keep a copy but must ask "has this changed?" before using it
// (`Cache-Control: no-cache` = revalidate; an unchanged file is answered with a tiny 304). A blanket `max-age=1h` meant a fix could stay
// invisible for an hour after a deploy, and a page could run half new, half old modules.
import express from 'express';
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';

/** Files that are the app's own code: always revalidated. Fonts, icons and pictures only ever change by being renamed, so they keep an ordinary cache. */
export const REVALIDATE = /\.(?:js|mjs|css|html|json|webmanifest|map)$/i;

const tags = new Map();
/**
 * The validator (ETag) is a hash of the file's BYTES, not size + mtime: serverless hosts can stamp every file with the same fixed mtime,
 * so an edit that keeps the length (sw.js: v14 -> v15) would keep the same validator and browsers would go on treating the old file as
 * "unchanged". The hash is remembered per file for as long as its size and mtime stay the same (a normal edit changes the mtime).
 */
export function bytesEtag(file, st = fs.statSync(file)) {
  const hit = tags.get(file);
  if (hit && hit.size === st.size && hit.mtime === st.mtimeMs) return hit.tag;
  const tag = `"${createHash('sha1').update(fs.readFileSync(file)).digest('base64url')}"`;
  tags.set(file, { size: st.size, mtime: st.mtimeMs, tag });
  return tag;
}

/** express.static for the app shell: code revalidates (bytes ETag), everything else is cached for an hour. */
export function shellStatic(dir) {
  return express.static(dir, {
    maxAge: '1h',
    index: false,
    setHeaders(res, file, st) {
      if (!REVALIDATE.test(file)) return;
      res.setHeader('Cache-Control', 'no-cache');
      res.setHeader('ETag', bytesEtag(file, st));
    },
  });
}

/** The single-page app's entry for every client-side route. */
export function sendIndex(dir) {
  const file = path.join(dir, 'index.html');
  return (_req, res) => res.sendFile(file, { headers: { 'Cache-Control': 'no-cache', ETag: bytesEtag(file) } });
}
