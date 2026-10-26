import fs from 'node:fs';
import {fileURLToPath, pathToFileURL} from 'node:url';
import path from 'node:path';
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../..');
const S=process.env.DMW_DEMO_ROOT || 'C:/Users/Johannes/Documents/DMW/.local/demo/ready';
const {createServer}=await import(pathToFileURL(path.join(R,'frontend/node_modules/vite/dist/node/index.js')).href);
const stopFile=S+'/web-'+process.pid+'.stop';
fs.rmSync(stopFile,{force:true});
// The demo advertises Vite as its public origin, including hosted Git remotes.
const server=await createServer({root:path.join(R,'frontend'),configFile:path.join(R,'frontend/vite.config.ts'),server:{host:'localhost',port:5173,strictPort:true,proxy:{'/git':{target:process.env.DMW_DEV_SERVER_URL,changeOrigin:true}}}});
await server.listen();
fs.writeFileSync(S+'/web.pid',String(process.pid));
const timer=setInterval(async()=>{
 if(!fs.existsSync(stopFile))return;
 clearInterval(timer);fs.rmSync(stopFile);await server.close();
},200);
