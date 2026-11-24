import { chromium } from '../frontend/node_modules/playwright-core/index.mjs'
import fs from 'node:fs/promises'
const output = process.argv[2]; await fs.writeFile(output, '', { flag: 'wx' })
const b = await chromium.launch({ headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] })
try {
  const p = await b.newPage(); await p.goto('http://127.0.0.1:18771/')
  await p.waitForFunction(() => window.study?.metrics.loaded && window.study.probe().chatStatus === 'ready')
  const report = await p.evaluate(() => {
    const s = window.study; s.manual(true); s.setStage('model'); s.motion().play('rest'); for (let i = 0; i < 60; i++) s.step(1 / 60)
    s.motion().play('book'); for (let i = 0; i < 90; i++) s.step(1 / 60)
    return { source: 'actual IK book pose, raw glTF wrist rotation relative forearm', left: s.vrm.humanoid.getRawBoneNode('leftHand').quaternion.toArray(), right: s.vrm.humanoid.getRawBoneNode('rightHand').quaternion.toArray() }
  })
  await fs.writeFile(output, JSON.stringify(report, null, 2)); console.log(JSON.stringify(report))
} finally { await b.close() }
