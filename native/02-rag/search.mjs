// AutoRAG Lite with its published in-process BM25 implementation.
// Whitelist only the synthetic catalog. No remote models or daemon.
import fs from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import net from 'node:net'
net.Socket.prototype.connect=function(){throw Error('offline only')}
globalThis.fetch=async()=>{throw Error('offline only')}
const {createAutoRAGLite}=await import(pathToFileURL(process.argv[2]))
const {bm25Scores}=await import(pathToFileURL(path.join(path.dirname(process.argv[2]),'index.js')))
const lite=createAutoRAGLite({cwd:process.cwd(),flags:{'embedder-id':'none','sparse-id':'none','search-paths':path.resolve('docs'),workspace:path.resolve('index')}})
if(!path.resolve(lite.config.workspacePath).startsWith(process.cwd()+path.sep))throw Error('workspace')
const start=performance.now()
const documents=fs.readdirSync('docs').sort().map(name=>({
  id:name.split('.')[0],source:name,content:fs.readFileSync(path.join('docs',name),'utf8'),
  metadata:{method:'lab-bm25'}
}))
fs.mkdirSync('index',{recursive:true})
fs.writeFileSync('index/catalog.json',JSON.stringify(documents))
const corpus=JSON.parse(fs.readFileSync('index/catalog.json','utf8'))
const windows=JSON.parse(fs.readFileSync('windows.json','utf8'))
const engine=lite.getRetrievalEngine()
engine.register({
  describe:()=>({name:'lab-bm25',type:'bm25',description:'scoped catalog',status:'active',capabilities:['search']}),
  async retrieve(q,opts){
    const active=windows.enabled?corpus.filter(d=>{
      const [lo,hi]=windows.ranges[d.id]
      return lo<=windows.dates[q] && windows.dates[q]<hi
    }):corpus
    const scores=bm25Scores(q,active.map(d=>d.content))
    return active.map((d,i)=>({...d,score:scores[i]})).filter(d=>d.score>0)
      .sort((a,b)=>b.score-a.score).slice(0,opts.topK)
  }
})
const indexMs=performance.now()-start
const ranks={}
for(const q of JSON.parse(fs.readFileSync('queries.json','utf8'))){
  const t=performance.now()
  const result=await engine.retrieveSelected(q,{methods:['lab-bm25']},{topK:5,rerank:false})
  if(!result.results.length)throw Error(JSON.stringify(result.diagnostics))
  ranks[q]={ms:performance.now()-t,results:result.results.map(r=>[r.source,r.content,r.score,r.metadata.method])}
}
fs.writeFileSync('rank.json',JSON.stringify({indexMs,ranks,documents:corpus.length,peakKiB:process.resourceUsage().maxRSS}))
process.exit(0)
