const fs=require('fs'),path=require('path');
const {chromium}=require('playwright-core');
const root=process.argv[2];
(async()=>{
 let browser;
 for(const channel of ['msedge','chrome']){
   try{browser=await chromium.launch({channel,headless:true,timeout:12000});break}catch{}
 }
 if(!browser)throw Error('browser');
 try{
   const ctx=await browser.newContext({serviceWorkers:'block',offline:true});
   const origin='https://local.invalid';
   await ctx.route('**/*',async r=>{
     const u=new URL(r.request().url());
     if(u.origin!==origin)return r.abort();
     if(u.pathname==='/')return r.fulfill({contentType:'text/html',body:'<!doctype html><body></body>'});
     if(!/^\/weights\/[a-z_0-9.-]+$/.test(u.pathname))return r.abort();
     return r.fulfill({path:path.join(root,u.pathname.slice(1)),contentType:u.pathname.endsWith('.json')?'application/json':'application/octet-stream'});
   });
   const page=await ctx.newPage();
   await page.goto(origin);
   await page.addScriptTag({path:path.join(root,'dist','face-api.min.js')});
   const data=fs.readFileSync(0);
   const mime=data[0]===137?'png':data[0]===82?'webp':'jpeg';
   const answer=await page.evaluate(async url=>{
     const image=new Image();
     image.src=url;
     await image.decode();
     if(image.width*image.height>48000000)throw Error('size');
     const canvas=document.createElement('canvas');
     const scale=Math.min(1,1280/Math.max(image.width,image.height));
     canvas.width=Math.max(1,Math.round(image.width*scale));
     canvas.height=Math.max(1,Math.round(image.height*scale));
     canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
     await faceapi.tf.setBackend('cpu');
     await Promise.all([faceapi.nets.tinyFaceDetector.loadFromUri('/weights'),faceapi.nets.ageGenderNet.loadFromUri('/weights')]);
     const faces=await faceapi.detectAllFaces(canvas,new faceapi.TinyFaceDetectorOptions({inputSize:512,scoreThreshold:0.5})).withAgeAndGender();
     if(faces.length===2){
       const [a,b]=faces.map(f=>f.detection.box);
       const ctx=canvas.getContext('2d');
       function clothes(box){
         const x=Math.round(box.x+.1*box.width),y=Math.round(box.y+1.23*box.height);
         const w=Math.min(canvas.width-x,Math.round(box.width*.8)),h=Math.min(canvas.height-y,Math.round(box.height*.7));
         if(w<10||h<12)return '';
         const pixels=ctx.getImageData(x,y,w,h).data;
         let light=0,dark=0;
         for(let i=0;i<pixels.length;i+=4){
           const r=pixels[i],g=pixels[i+1],b=pixels[i+2];
           if(Math.min(r,g,b)>185&&Math.max(r,g,b)-Math.min(r,g,b)<40)light++;
           if(Math.max(r,g,b)<90)dark++;
         }
         return light>w*h*.55?'light':dark>w*h*.55?'dark':'';
       }
       const close=Math.abs(a.y-b.y)<Math.max(a.height,b.height)*.95 &&
         Math.abs(a.x-b.x)<Math.max(a.width,b.width)*3.2;
       return {faces:2,wedding:close&&[clothes(a),clothes(b)].sort().join('/')==='dark/light'};
     }
     if(faces.length!==1)return {faces:faces.length};
     if(!Number.isFinite(faces[0].age))throw Error('age');
     return {faces:1,age:faces[0].age};
   },'data:image/'+mime+';base64,'+data.toString('base64'));
   process.stdout.write(JSON.stringify(answer));
 }finally{await browser.close()}
})().catch(()=>process.exitCode=1);
