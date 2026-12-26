import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs'
const {chromium}=createRequire(import.meta.url)(process.argv[2])
const {extractSimplifiedDOM}=await import(pathToFileURL(process.argv[3]))
const browser=await chromium.launch({executablePath:process.argv[4],headless:true,args:['--disable-background-networking','--disable-component-update']})
const root=process.argv[5]
const seen=[]
try{
  const pg=await browser.newPage()
  await pg.route('**/*',rt=>rt.request().url().startsWith(root+'/') && rt.request().method()==='GET'?rt.continue():rt.abort())
  const logs=[]
  pg.on('console',m=>logs.push(m.text()))
  for(const [i,p] of JSON.parse(fs.readFileSync('cases.json','utf8')).entries()){
    await pg.setViewportSize({width:p.width,height:740})
    const start=performance.now()
    const res=await pg.goto(root+'/'+i)
    if(i%12===0){await pg.reload();await pg.goto(root+'/blank');await pg.goBack()}
    await pg.waitForSelector('button')
    const tree=JSON.parse(await extractSimplifiedDOM(pg))
    const text=tree.find(x=>x.tagName.toLowerCase()==='button')?.text
    const api=await pg.locator('output').innerText()
    if(!text || !api || !res.ok())throw Error('no observation')
    seen.push({text,api,tree,status:res.status(),logs:logs.splice(0),ms:performance.now()-start})
  }
  fs.writeFileSync('browser.json',JSON.stringify({version:browser.version(),seen}))
}finally{await browser.close()}
