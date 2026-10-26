const fs=require('node:fs');
const S=process.env.DMW_DEMO_ROOT || 'C:/Users/Johannes/Documents/DMW/.local/demo/ready';
const start=Date.now();
if(fs.existsSync(S+'/browser.result'))fs.unlinkSync(S+'/browser.result');
fs.copyFileSync(process.argv[2],S+'/browser.command.tmp');
fs.renameSync(S+'/browser.command.tmp',S+'/browser.command');
const timer=setInterval(()=>{
 if(fs.existsSync(S+'/browser.result')){console.log(fs.readFileSync(S+'/browser.result','utf8'));clearInterval(timer);}
 else if(Date.now()-start>120000){console.log('browser action still pending after 120 seconds');clearInterval(timer);}
},200);
