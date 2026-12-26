import fs from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import net from 'node:net'
net.Socket.prototype.connect=function(){throw Error('offline only')}
globalThis.fetch=async()=>{throw Error('offline only')}
const {createAutoRAGLite}=await import(pathToFileURL(process.argv[2]))
const lite=createAutoRAGLite({cwd:process.cwd(),flags:{'search-paths':path.resolve('docs'),workspace:path.resolve('index')}})
if (!path.resolve(lite.config.workspacePath).startsWith(process.cwd()+path.sep)) throw Error('workspace')
const start=performance.now()
const status=await lite.refresh(true)
fs.writeFileSync('refresh.json',JSON.stringify(status))
const indexMs=performance.now()-start
const ranks={}
for(const q of JSON.parse(fs.readFileSync('queries.json','utf8'))){
  const t=performance.now()
  const result=await lite.retrieve(q,{topK:5})
  ranks[q]={ms:performance.now()-t,results:result.results.map(r=>[r.source,r.content,r.score,r.metadata.method])}
}
fs.writeFileSync('rank.json',JSON.stringify({indexMs,ranks}))
process.exit(0)
