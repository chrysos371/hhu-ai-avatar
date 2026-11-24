// Verify that authoring work does not change the main application's selected avatar.
import { chromium } from '../frontend/node_modules/playwright-core/index.mjs'
import fs from 'node:fs/promises'
import assert from 'node:assert/strict'

const output = process.argv[2]
if (!output) throw new Error('unique report path required')
await fs.writeFile(output, '', { flag: 'wx' })
const token = (await fs.readFile('/data/Users/zyyh/runtime/avatar-preview-2.0/console-token', 'utf8')).trim()
const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] })
try {
  const page = await browser.newPage()
  const errors = []
  // Never include the authenticated URL or token in an error report.
  page.on('pageerror', error => errors.push(String(error).split(token).join('[redacted]')))
  await page.goto(`http://127.0.0.1:18768/chat#${token}`)
  await page.waitForFunction(() => [...document.querySelectorAll('canvas')].some(c => Number(c.dataset.renderCount) > 3), null, { timeout: 120000 })
  const canvases = await page.evaluate(() => [...document.querySelectorAll('canvas')].map(c => ({ model: c.dataset.model, frames: c.dataset.renderCount, profile: c.dataset.renderProfile })))
  const report = { errors, canvases }
  await fs.writeFile(output, JSON.stringify(report, null, 2))
  assert.equal(errors.length, 0)
  assert(canvases.some(c => c.model === 'AvatarSample_B' && Number(c.frames) > 3))
  console.log(JSON.stringify(report))
} finally {
  await browser.close()
}
