// Fixed five-action regression for later art edits. Every run writes a new evidence directory.
import { chromium } from '../frontend/node_modules/playwright-core/index.mjs'
import fs from 'node:fs/promises'
import crypto from 'node:crypto'
import assert from 'node:assert/strict'

const [candidate, output, url = 'http://127.0.0.1:18771/'] = process.argv.slice(2)
if (!/^motion-v\d+$/.test(candidate || '') || !output) throw Error('candidate and new output directory required')
await fs.mkdir(output)
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex')
const model = await fs.readFile(`/data/Users/zyyh/runtime/blender-avatar/runs/${candidate}/character-web.vrm`)
const browser = await chromium.launch({ headless: true, args: ['--no-sandbox', '--enable-unsafe-swiftshader'] })
const report = { candidate, modelSHA: hash(model), dt: 1 / 60, viewport: { width: 1000, height: 1000 }, modes: {}, errors: [] }
try {
  for (const mode of ['rest', 'book', 'fist', 'lean', 'leg']) {
    const page = await browser.newPage({ viewport: report.viewport })
    page.on('pageerror', e => report.errors.push(String(e)))
    await page.goto(url)
    await page.waitForFunction(() => window.study?.metrics.loaded && window.study.probe().chatStatus === 'ready', null, { timeout: 120000 })
    assert.equal(hash(await (await page.request.get(new URL('/character.vrm', url).href)).body()), report.modelSHA)
    const bundleSHA = hash(await (await page.request.get(new URL('/app.js', url).href)).body())
    if (report.bundleSHA) assert.equal(bundleSHA, report.bundleSHA); else report.bundleSHA = bundleSHA
    await page.evaluate(() => { const s = window.study; s.manual(true); s.setStage('model'); s.motion().play('rest'); for (let i = 0; i < 60; i++) s.step(1 / 60) })
    if (mode === 'rest') await fs.writeFile(`${output}/clips.json`, JSON.stringify(await page.evaluate(() => window.study.motion().snapshotClips()), null, 2))
    // ResizeObserver must see the now visible canvas before we freeze camera dimensions.
    await page.waitForTimeout(80)
    await page.evaluate(mode => window.study.motion().play(mode), mode)
    const phases = {}
    for (const [phase, frames] of [['intermediate', 10], ['maximum', 80], ['return', 90]]) {
      if (phase === 'return') await page.evaluate(() => window.study.motion().play('rest'))
      await page.evaluate(frames => { for (let i = 0; i < frames; i++) window.study.step(1 / 60) }, frames)
      phases[phase] = await page.evaluate(() => {
        const s = window.study, vrm = s.vrm, hands = { left: { stretchedEdges: 0, collapsedTriangles: 0, minAreaRatio: 1, triangles: 0 }, right: { stretchedEdges: 0, collapsedTriangles: 0, minAreaRatio: 1, triangles: 0 } }
        vrm.scene.traverse(mesh => {
          if (!mesh.isSkinnedMesh || !mesh.name.startsWith('Body')) return
          const g = mesh.geometry, pos = g.getAttribute('position'), ids = g.getAttribute('skinIndex'), weights = g.getAttribute('skinWeight'), points = [], rest = [], owners = []
          for (let i = 0; i < pos.count; i++) {
            const r = mesh.position.clone().fromBufferAttribute(pos, i); rest.push(r.clone()); points.push(mesh.localToWorld(mesh.applyBoneTransform(i, r)))
            let owner = '', largest = 0
            for (let k = 0; k < 4; k++) if (weights.getComponent(i, k) > largest) { largest = weights.getComponent(i, k); owner = mesh.skeleton.bones[ids.getComponent(i, k)]?.name || '' }
            owners.push(/J_Bip_([LR])_(Hand|Thumb|Index|Middle|Ring|Little)/.exec(owner)?.[1])
          }
          const edges = new Set(), count = g.index?.count ?? pos.count
          for (let i = 0; i < count; i += 3) {
            const t = [0, 1, 2].map(k => g.index ? g.index.getX(i + k) : i + k), side = owners[t[0]]
            if (!side || !t.every(v => owners[v] === side)) continue
            const row = hands[side === 'L' ? 'left' : 'right']; row.triangles++
            const area = points[t[1]].clone().sub(points[t[0]]).cross(points[t[2]].clone().sub(points[t[0]])).length()
            const base = rest[t[1]].clone().sub(rest[t[0]]).cross(rest[t[2]].clone().sub(rest[t[0]])).length()
            if (base > 2e-8) { row.minAreaRatio = Math.min(row.minAreaRatio, area / base); if (area / base < .05) row.collapsedTriangles++ }
            for (let k = 0; k < 3; k++) {
              const a = Math.min(t[k], t[(k + 1) % 3]), b = Math.max(t[k], t[(k + 1) % 3]), key = `${a}:${b}`
              if (edges.has(key)) continue; edges.add(key)
              const length = points[a].distanceTo(points[b]), before = rest[a].distanceTo(rest[b])
              if (length > before * 1.5 && length - before > .003) row.stretchedEdges++
            }
          }
        })
        return { hands, deformation: s.deformation(true), motion: s.motion().report(), camera: s.reviewCamera('full', 'front') }
      })
      await page.locator('#model canvas').screenshot({ path: `${output}/${mode}-${phase}.png` })
      if (phase === 'maximum') {
        for (const [role, view] of [['leftHand', 'back'], ['rightHand', 'back'], ['leftHand', 'palm'], ['leftHand', 'thumb'], ['full', 'side']]) {
          await page.evaluate(([role, view]) => window.study.reviewCamera(role, view), [role, view])
          await page.locator('#model canvas').screenshot({ path: `${output}/${mode}-${role}-${view}.png` })
        }
      }
    }
    report.modes[mode] = phases
    await page.close()
  }
  await fs.writeFile(`${output}/report.json`, JSON.stringify(report, null, 2))
  assert.equal(report.errors.length, 0)
  for (const phases of Object.values(report.modes)) for (const state of Object.values(phases)) {
    assert(Number.isFinite(state.motion.wristAngleDeg) && state.motion.wristAngleDeg <= 55.001, 'wrist limit exceeded')
    assert.equal(state.deformation.handIntegrity.escapedVertices, 0)
    for (const row of Object.values(state.hands)) { assert.equal(row.stretchedEdges, 0, 'visible hand edge stretched'); assert.equal(row.collapsedTriangles, 0, 'visible hand triangle collapsed') }
    for (const row of Object.values(state.deformation.garments)) assert.equal(row.stretchedEdges, 0)
  }
  console.log(JSON.stringify({ candidate, modes: Object.keys(report.modes), phaseSamples: 15, screenshots: 40, errors: report.errors }))
} finally { await browser.close() }
