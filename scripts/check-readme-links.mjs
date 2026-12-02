// Fails when a README in profile/ points at a local file that does not exist,
// so a broken image or link is caught before it reaches the profile page.
//
//   node scripts/check-readme-links.mjs
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const profile = join(root, 'profile');
const readmes = readdirSync(profile).filter((f) => /^README(\.[\w-]+)?\.md$/.test(f));

// src="…", href="…", and markdown (…) targets; remote URLs and in-page anchors are skipped.
const patterns = [/\b(?:src|href)="([^"]+)"/g, /\]\(([^)\s]+)\)/g];
let missing = 0;
let checked = 0;

for (const file of readmes) {
  const text = readFileSync(join(profile, file), 'utf8');
  const seen = new Set();
  for (const re of patterns) {
    for (const [, raw] of text.matchAll(re)) {
      const target = raw.split(/[?#]/)[0];
      if (!target || /^(?:[a-z]+:|\/\/|#)/i.test(raw) || seen.has(target)) continue;
      seen.add(target);
      checked++;
      if (!existsSync(resolve(profile, decodeURI(target)))) {
        console.error(`${file}: missing ${raw}`);
        missing++;
      }
    }
  }
}

console.log(`${readmes.length} READMEs, ${checked} local links checked, ${missing} missing`);
if (readmes.length === 0 || missing > 0) process.exit(1);
