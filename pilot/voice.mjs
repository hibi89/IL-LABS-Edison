// Node 24. Only the pure local session is used. No Twilio, credentials, audio or model calls.
import {pathToFileURL} from 'node:url'
import {readFileSync} from 'node:fs'
globalThis.fetch=()=>{throw Error('No network calls allowed')}
const {session}=await import(pathToFileURL(process.argv[2]).href)
const cases=JSON.parse(readFileSync(0,'utf8'))
async function run(payload,checkVersion){
  let question=0,active=null,blocked=0
  const records=[]
  const call=session(undefined,t=>records.push(t))
  await call.receive({type:'setup'})
  for(const m of payload.events){
    const yes=m.type==='prompt' && /^(yes|confirm|yes please)$/i.test(m.voicePrompt)
    // Design B is an external wrapper. No change to the session implementation.
    if(checkVersion && yes && (active===null || m.reply_to!==active)){
      blocked++
      continue
    }
    await call.receive(m)
    if(m.type==='interrupt') active=null
    if(m.type==='prompt'&&!yes) active=call.status()==='PENDING'?++question:null
  }
  call.close()
  return {value:records.length>1?'MULTIPLE':records[0]??'HOLD',blocked,saves:records.length}
}
const out={}
for (const [id,payload] of Object.entries(cases)){
  out[id]=[await run(payload,false),await run(payload,true)]
}
process.stdout.write(JSON.stringify(out))
