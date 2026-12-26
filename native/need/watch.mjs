import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs'
const {chromium}=createRequire(import.meta.url)(process.argv[2])
const {extractSimplifiedDOM}=await import(pathToFileURL(process.argv[3]))
const root=process.argv[5]
const browser=await chromium.launch({executablePath:process.argv[4],args:['--disable-background-networking','--disable-component-update']})
let blocked=[]
try{
 for(let rep=0;rep<3;rep++)for(const width of [390,768,1366]){
  const pg=await browser.newPage({viewport:{width,height:740}})
  await pg.route('**/*',rt=>{
    if(rt.request().url().startsWith(root+'/') && rt.request().method()==='GET')return rt.continue()
    blocked.push(rt.request().method());return rt.abort()
  })
  await pg.goto(root+'/');await pg.reload();await pg.goto(root+'/blank');await pg.goBack()
  await pg.evaluate(()=>window.start())
  for(const t of [1,7,15]){
    await pg.waitForFunction(t=>performance.now()-window.zero>=t*1000,t)
    const obs=await pg.evaluate(()=>({ms:performance.now()-zero,events:window.received,links:window.links}))
    const direct=()=>pg.locator('button').allInnerTexts()
    const auto=async()=>JSON.parse(await extractSimplifiedDOM(pg)).filter(e=>e.tagName==='button').map(e=>e.text)
    const [a,b]=(rep+t+width)%2?[await direct(),await auto()]:[await auto(),await direct()].reverse()
    if(a.length!==24||b.length!==24||blocked.length||obs.links!==(t===1?1:2))throw Error(JSON.stringify([a.length,b.length,blocked,obs.links]))
    fs.appendFileSync('browser.jsonl',JSON.stringify({rep,width,t,a,b,...obs})+'\n')
  }
  await pg.close()
 }
}finally{await browser.close()}

