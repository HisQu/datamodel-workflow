import {chromium} from 'file:///C:/Users/Johannes/Documents/DMW/.local/demo/node_modules/playwright/index.mjs';
import fs from 'node:fs/promises';
const S=process.env.DMW_DEMO_ROOT || 'C:/Users/Johannes/Documents/DMW/.local/demo/ready';
const browser=await chromium.launch({headless:true,executablePath:process.env.LOCALAPPDATA+'/ms-playwright/chromium-1243/chrome-win64/chrome.exe'});
const curator=await browser.newContext({viewport:{width:1200,height:820},locale:'en-US'});
const historian=await browser.newContext({viewport:{width:1200,height:820},locale:'en-US'});
const c=await curator.newPage(),h=await historian.newPage();
c.setDefaultTimeout(7000);h.setDefaultTimeout(7000);
await fs.writeFile(S+'/browser.pid',String(process.pid));
const wait=ms=>new Promise(r=>setTimeout(r,ms));
while(true){
 let code;try {code=await fs.readFile(S+'/browser.command','utf8');}catch{await wait(200);continue;}
 await fs.unlink(S+'/browser.command');
 if(code.trim()==='STOP'){break;}
 const start=Date.now();
 try {
  const result=await new (Object.getPrototypeOf(async function(){}).constructor)('c','h','browser','S','fs',code)(c,h,browser,S,fs);
  await fs.writeFile(S+'/browser.result',JSON.stringify({ok:true,seconds:(Date.now()-start)/1000,result},null,2));
 }catch(e){await fs.writeFile(S+'/browser.result',JSON.stringify({ok:false,seconds:(Date.now()-start)/1000,error:String(e.stack).replace(/dmws_[A-Za-z0-9_-]+/g,'[session redacted]')},null,2));}
}
await browser.close();
