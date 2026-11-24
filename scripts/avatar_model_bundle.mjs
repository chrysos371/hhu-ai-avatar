import { build } from '../frontend/node_modules/esbuild/lib/main.js'
import fs from 'node:fs/promises'
const candidate = process.argv[2]
if (!/^motion-v\d+$/.test(candidate || '')) throw Error('explicit candidate required')
const outfile = `/data/Users/zyyh/runtime/blender-avatar/runs/${candidate}/app.js`
try { await fs.access(outfile); throw Error('bundle exists; create a new candidate') } catch (e) { if (e.code !== 'ENOENT') throw e }
await build({ entryPoints: ['frontend/scripts/character-study.ts'], bundle: true, format: 'esm', outfile,
  plugins: [{ name: 'preview-model-url', setup(builder) {
    builder.onResolve({ filter: /\.vrm\?url$/ }, () => ({ path: 'model-url', namespace: 'preview' }))
    builder.onLoad({ filter: /.*/, namespace: 'preview' }, () => ({ contents: 'export default "/character.vrm"', loader: 'js' }))
  } }] })
