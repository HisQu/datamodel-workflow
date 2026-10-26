import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const S=process.env.DMW_DEMO_ROOT || 'C:/Users/Johannes/Documents/DMW/.local/demo/ready';
const R='C:/Users/Johannes/Documents/DMW/.local/wt/demo-rehearsal/connector/dist/';
const pc=process.argv[2],action=process.argv[3];
process.env.DMW_CONNECTOR_DATA_DIRECTORY=S+'/'+pc;
const load=p=>import(pathToFileURL(R+p).href);
const {createCommandContext}=await load('cli/commandContext.js');
if(action==='pair'){
 const context=createCommandContext({config:S+'/connector.toml'});
 const {DeviceAuthorizationClient}=await load('pairing/deviceAuthorizationClient.js');
 const {pairDevice}=await load('pairing/pairDevice.js');
 const {serverDataDirectory}=await load('config/paths.js');
 const {connectorVersion}=await load('config/connectorVersion.js');
 const origin='http://localhost:5173';
 const outcome=await pairDevice({origin,client:new DeviceAuthorizationClient(origin,30000),deviceKeys:context.deviceKeys,serverDirectory:serverDataDirectory(context.paths.dataDirectory,origin),connectorVersion,label:'Clickpath '+pc,interaction:{showUserCode:(a,key)=>{fs.writeFileSync(S+'/'+pc+'-pair.json',JSON.stringify({code:a.user_code,url:a.verification_uri_complete,fingerprint:key}));console.log('Pairing code ready for UI approval');}}});
 console.log(outcome.kind);
}else{
 fs.writeFileSync(S+'/'+pc+'.pid',String(process.pid));
 const stopFile=S+'/'+pc+'-'+process.pid+'.stop';
 fs.rmSync(stopFile,{force:true});
 const started=Date.now();
 let hubStarted=false;
 const timer=setInterval(()=>{
  // runConnector registers cancellation after discovery and hub.start. Keep the
  // stop request until that point, so an early abort cannot be lost in discovery.
  if(!hubStarted)try {hubStarted=fs.readFileSync(S+'/'+pc+'/logs/connector.jsonl','utf8').split('\n').some(line=>{
   try {const row=JSON.parse(line);return row.event==='hub_state'&&Date.parse(row.at)>=started;}catch{return false;}
  });}catch{}
  if(hubStarted&&fs.existsSync(stopFile)){fs.rmSync(stopFile);process.emit('SIGINT');}
 },200);
 const {runCommand}=await load('cli/commands/runCommand.js');
 try {await runCommand({config:S+'/connector.toml',server:'http://localhost:5173'});}
 finally {clearInterval(timer);}
}
