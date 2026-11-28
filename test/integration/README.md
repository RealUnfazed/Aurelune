# Integration scripts

End-to-end checks that talk to a running server over HTTP. They are not part of `npm test` (which is jsdom only).

- `fakepf.mjs` – a fake multi-key PostFile (API + CDN) on port 4010. Control endpoint `/_ctl` makes a key fail with
  quota/auth/rate-limit/etc., `/_stats` reports uploads per key and CDN hits.
- `pf.mjs` – key rotation, failover, multi-part upload and stitched streaming (ranges across seams), part-by-part
  session upload, cleanup on delete.
- `collab.mjs` – collaborator invites, accept/decline, visibility on artist pages.
- `private.mjs` – private tracks / private creator pages.
- `runpf.sh` – starts MongoDB-compatible DB, the fake PostFile and the server with 3 keys and 6 MB parts, then runs a script:
  `bash test/integration/runpf.sh test/integration/pf.mjs`. Adjust the database start-up lines for your machine.
- `keys_selection.py` – Playwright: Space in a text box types a space (doesn't pause), Space elsewhere toggles playback,
  Ctrl/Cmd+Arrow only skips tracks in the desktop app and never inside a text box, and non-input text can't be selected.
  Run with `bash test/integration/runpf.sh test/integration/keys_selection.py` (Python `playwright` required).
- `show_privacy.mjs` / `show_privacy_ui.py` – private podcasts, empty podcasts not being advertised, legacy shows without the field, and
  removing an API token in the UI. Run with `bash test/integration/runpf.sh test/integration/show_privacy.mjs`.
- `desktop_modes.py` – launches the real Electron app (xvfb on Linux) in **client** mode (address from env, typed on the connect screen, saved,
  server down) and **full** mode (starts its own server). Needs the app server running on :3000 and MongoDB on :27017.
- `player_ui.py` – Playwright: animations on by default even with OS reduced-motion, the Appearance switch (per browser: saved in localStorage, survives reload, a second browser on the same account is unaffected),
  the seek-bar hover time box, seeking never jumping to 0, `Range` edge cases on `/stream/track/:id`, and the phone full-screen player
  (390 px wide, touch). Run with `bash /path/to/runner test/integration/player_ui.py` against a server with the demo catalog.
- `desktop_modes.py` also covers the **locked** client build (written `build-config.json` with a server): overrides ignored, error
  screen without an address box, connect call refused.
- `seek_proxy.mjs` – the `?proxy=1` route against a file host that honours Range and one that ignores it: exact 206 windows, open-ended
  and suffix ranges, 416, clamping, ETag/304, cache headers, errors never cached, anonymous never gets a 304. `bash runpf.sh test/integration/seek_proxy.mjs`.
- `seek_ui.py` – Playwright against a slow, Range-ignoring file host: seeking forward/back/click never lands at 0 (direct-CDN and proxy
  modes), repeat one/all make no new requests to the file host, replays come from cache, and the server survives aborted streams.
  The stand-in host (`fakepf.mjs`) now has `noLength` (whole-file answers without Content-Length, like the real CDN: the server must use the stored size), `slowKBps` and answers 416 for a start past the end.
- `player_bar.py` – the bar at 721–1366 px (tablet widths included): no overlap between cover/title/controls/time, title keeps room, episodes get shuffle, repeat and ±15 s (bar and phone full player, incl. a 360×620 phone).
- `player_bar_links.py` – artist/collaborator names and the title in the bar are links; long ones glide (desktop, tablets, phone, full-screen player), short ones don't, animations off = ellipsis.
- `dragdrop.py` – dragging audio/images onto the studio's upload areas: highlight, accepted/refused files, whole-dialog drop target, drop on the Tracks tab opens the dialog with the file, a stray drop never navigates away, and the dropped file uploads.
- `seek_fuzz.py` (`FUZZ_MP3=1` for real MP3s: CBR with/without Xing header, VBR) – randomised seeking (bar clicks, `seekTo`, lyric clicks, ±5 s steps, pause/play/toggle at random moments, while the song downloads or plays, blob and stream modes, with/without CORS and Range): the song must end where the last seek asked, never at the start. Prints its seed.
- `downloads.py` – offline downloads in a real browser: the licence API (401 without sign-in, 30 days, per device/account keys), `?dl=1` refused when the creator switched downloads off, stored bytes are ciphertext (no audio header, non-extractable key), offline playback + seeking of a song and of a 16-minute episode from the decrypted copy, offline app start (service worker) onto the Downloads page, licence expiry (key deleted, refuses to play, renews when online), cancel/remove leave nothing behind, a host without Content-Length, password change revoking old copies, sign-out wiping everything.
- `scale.py` – Settings → Appearance → Interface scale at 75-200 % on a desktop and a tablet-sized window: no overflow, the app fills the window, the player/tab bar sit at the bottom edge, the layout switches like browser zoom, icons scale, menus / seek tooltip / sidebar drag land under the pointer, the choice persists across a reload and Reset removes it.
- `liked_tiles.py` – the Liked Songs / Liked Episodes / Downloads tiles: the glyph is centred and not oversized everywhere they appear (sidebar expanded and collapsed, library, the Liked pages, the icon picker) for all eight icon choices.
- `tile_ink.py` – measures the drawn pixels of those tiles (not the svg box): every icon is centred at interface scales 75 to 200 % and pixel ratios 1 and 2, in the 36 px, 44 px and big sizes.
- `icon_centre.py` – every icon-only button in the app (sidebar collapse chevron expanded/collapsed at several scales, top bar, player bar for songs and episodes, right panel, phone and tablet widths): the icon is inside its button and centred, measured on the box and on the drawn pixels.
- `audio_path.py` – no Web Audio while the equalizer is flat, the EQ taking over live, and an offline render proving no preset (nor all-bands +12 dB) exceeds full scale on a loud sweep.
- `nav_race.py` – a slow page finishing after you opened another one does not replace it (fetch delayed in the page); covers back/forward, three-in-a-row and the play list.
- `playback_load.py` – while a song or episode plays: no running animation touches a layout property, layouts and style recalcs per second stay low.
- `sound_offline_songlink.py` – Settings → Sound opens and works with no connection (in-page and a real offline start), saving still reaches the server online, "Copy song link"/"Copy episode link" copy a link to a page that names that song/episode (also for a song with no album), menus close after copying and on navigation.
- `img_loading.py` – uploaded covers are downscaled; the player bar / right panel / phone full player keep the same picture element when they re-render (no blink); pictures show only when fully loaded (throttled download), failed ones fall back.
- `search_shimmer.py` – shimmer is visible on cards and really sweeps; the search placeholder matches the results; old results stay (dimmed) while typing; no flash on fast answers; stale answers ignored; failures show a message.
- `dl_ring.py` – with several downloads running, the download-button rings keep turning (not rebuilt/restarted per event) and known progress updates the same element; a ring whose size becomes known finishes its turn before stopping.
- `dl_ring_real.py` – REAL concurrent downloads (the real `downloads.js`: streaming, AES-GCM chunks, IndexedDB) from a CDN-like stream (dribbled, no `Content-Length`, 700 ms to the first byte; plus a known-size run) on search results, an album, the player bar (redrawn 4x) and podcast episodes. Measured on every animation frame: one ring per button, ~1 turn/s, no jumps, rings in step, known size stops at 12 o'clock. Fails on the older builds (A/B-checked). `bash <runner> test/integration/dl_ring_real.py` (demo seed).
- `static_cache.py` – a deploy reaches the browser: app code is `no-cache` with a content-based ETag (304/200), icons keep a normal cache, an edit that keeps the file size changes the ETag, and in a real browser (service worker on and off) a script changed on the server shows after a normal reload. It writes and removes `public/__cache_probe.js`; `PUB=/path/to/public` if the server runs from another checkout.
- `speed_sleep.py` – podcast speed (0.5x to 3.5x, really applied to the audio and faster in media time), the sleep timer (fade, pause, end of track, survives track changes) and every place they can be opened (bar, right panel, right-click menu, profile menu, phone full player), plus the M mute key.
