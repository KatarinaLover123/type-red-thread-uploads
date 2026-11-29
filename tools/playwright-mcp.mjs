// Starts Microsoft's Playwright MCP server (https://github.com/microsoft/playwright-mcp).
// In Claude Code cloud sessions the browser is pre-installed under /opt/pw-browsers,
// but the MCP server expects a newer build, so we point it at the installed Chromium.
// On a normal computer it runs as-is and uses Playwright's own browser.
import { spawn } from 'node:child_process';
import { existsSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const args = ['-y', '@playwright/mcp@latest', '--isolated'];
const root = '/opt/pw-browsers';
if (existsSync(root)) {
  const dir = readdirSync(root).filter((d) => /^chromium-\d+$/.test(d)).sort().pop();
  const exe = dir && join(root, dir, 'chrome-linux64', 'chrome');
  if (exe && existsSync(exe)) args.push('--headless', '--no-sandbox', '--executable-path', exe);
}
const child = spawn('npx', args, { stdio: 'inherit', shell: process.platform === 'win32' });
child.on('exit', (code) => process.exit(code ?? 0));
