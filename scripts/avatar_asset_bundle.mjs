import { build } from '../frontend/node_modules/esbuild/lib/main.js';
import fs from 'node:fs/promises';
import path from 'node:path';
const directory=path.resolve(process.argv[2]??'');
if(!directory.startsWith('/data/Users/zyyh/runtime/avatar-assets/'))throw Error('explicit avatar asset directory required');
const filename=process.argv[3]??'app.js';
if(!/^app(?:-r[0-9]+)?\.js$/.test(filename))throw Error('invalid preview bundle name');
const outfile=path.join(directory,filename);
try{await fs.access(outfile);throw Error('bundle exists; use a new preview revision')}catch(e){if(e.code!=='ENOENT')throw e;}
await build({entryPoints:['frontend/scripts/character-study.ts'],bundle:true,format:'esm',outfile,
 plugins:[{name:'preview-model-url',setup(b){b.onResolve({filter:/\.vrm\?url$/},()=>({path:'model-url',namespace:'preview'}));b.onLoad({filter:/.*/,namespace:'preview'},()=>({contents:'export default "/character.vrm"',loader:'js'}));}}]});
console.log('Built isolated external-asset preview',outfile);
