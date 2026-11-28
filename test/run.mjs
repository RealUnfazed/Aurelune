// `npm test` — checks that need no database or network: the player's element/EQ-graph switching logic,
// and the Studio upload UI (real views.js + uploader.js under jsdom, with a mocked API) in five hosting scenarios.
import { spawnSync } from 'node:child_process';
const jobs = [['player.test.mjs'], ['desktop-mode.test.mjs'], ['eq_presets_sync.test.mjs'], ['imgopt.test.mjs'], ['static_etag.test.mjs'], ...['selfhosted', 'vercel-chunked', 'vercel-parts', 'vercel-nochunk', 'no-storage'].map((s) => ['ui.test.mjs', s])];
let failed = 0;
for (const [file, ...args] of jobs) {
  const r = spawnSync(process.execPath, [new URL(file, import.meta.url).pathname, ...args], { stdio: 'inherit' });
  if (r.status !== 0) failed++;
}
console.log(failed ? `\n${failed} test file(s) FAILED` : '\nAll test files passed');
process.exit(failed ? 1 : 0);
