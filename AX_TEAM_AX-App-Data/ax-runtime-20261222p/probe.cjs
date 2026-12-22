const {chromium}=require('playwright-core');
(async()=>{
 const browser=await chromium.connectOverCDP(process.argv[2],{timeout:10000});
 process.exit(browser.contexts().length?0:1);
})().catch(()=>process.exit(1));
