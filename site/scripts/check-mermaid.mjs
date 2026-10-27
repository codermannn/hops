/**
 * Render every Mermaid block in the course Markdown with mermaid-cli and fail on the first diagram
 * that does not parse or lay out. The site build only draws diagrams in the browser, so a bad block
 * otherwise shows up as a red error box on a page nobody has reopened.
 *
 *   node scripts/check-mermaid.mjs          # needs Chrome/Chromium; mmdc is fetched with npx
 *
 * This checks that diagrams *render*, not how they look: the site restyles them with CSS afterwards.
 */
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const DIRS = ['course', 'docs', 'reference'].map((d) => join(ROOT, d));
const MERMAID_CLI = '@mermaid-js/mermaid-cli@11';

function* markdownFiles(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) yield* markdownFiles(path);
    else if (entry.name.endsWith('.md')) yield path;
  }
}

const files = DIRS.flatMap((d) => [...markdownFiles(d)]).filter((f) =>
  readFileSync(f, 'utf8').includes('```mermaid'),
);

const work = mkdtempSync(join(tmpdir(), 'hops-mermaid-'));

// mermaid-cli drives a browser. Prefer one that is already installed (CI runners and most laptops
// have Chrome); otherwise let mermaid-cli's own Puppeteer download the exact build it wants.
const BROWSERS = [
  process.env.PUPPETEER_EXECUTABLE_PATH,
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/usr/bin/google-chrome',
  '/usr/bin/google-chrome-stable',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
].filter(Boolean);
const executablePath = BROWSERS.find((b) => existsSync(b));
if (!executablePath) {
  console.log('No installed Chrome found; fetching the browser mermaid-cli needs (once)…');
  execFileSync(
    'npx',
    ['--yes', '-p', MERMAID_CLI, 'puppeteer', 'browsers', 'install', 'chrome-headless-shell'],
    { stdio: 'inherit' },
  );
}

// Containers and CI runners usually need Chrome's sandbox off.
const puppeteerConfig = join(work, 'puppeteer.json');
writeFileSync(
  puppeteerConfig,
  JSON.stringify({ args: ['--no-sandbox'], ...(executablePath && { executablePath }) }),
);

/** A browser that will not start is the environment's fault, not the diagram's. */
const BROWSER_PROBLEM = /Could not find|Failed to launch|Browser was not found|ENOENT/;

const failures = [];
for (const file of files) {
  const rel = relative(ROOT, file);
  try {
    execFileSync(
      'npx',
      ['--yes', MERMAID_CLI, '-q', '-p', puppeteerConfig, '-i', file, '-o', join(work, 'out.md')],
      { stdio: 'pipe', encoding: 'utf8' },
    );
    console.log(`  ✓ ${rel}`);
  } catch (err) {
    const detail = String(err.stderr || err.message);
    if (BROWSER_PROBLEM.test(detail)) {
      console.error(
        `\nCould not start a browser, so no diagram was checked:\n${detail.split('\n').slice(0, 4).join('\n')}`,
      );
      process.exit(2);
    }
    console.log(`  ✗ ${rel}`);
    failures.push(
      `${rel}\n${String(err.stderr || err.message)
        .trim()
        .split('\n')
        .slice(0, 6)
        .join('\n')}`,
    );
  }
}
rmSync(work, { recursive: true, force: true });

if (failures.length) {
  console.error(
    `\n${failures.length} file(s) with a diagram that does not render:\n\n${failures.join('\n\n')}`,
  );
  process.exit(1);
}
console.log(`\n${files.length} file(s), every Mermaid diagram renders.`);
