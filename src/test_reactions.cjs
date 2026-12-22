const assert=require('node:assert/strict');
const {list}=require('./vk.cjs');
const delay=global.setTimeout;
global.setTimeout=(fn,ms)=>delay(fn,0);
const messages=[];
const write=process.stdout.write.bind(process.stdout);
process.stdout.write=x=>{messages.push(JSON.parse(x).log);return true};
let i=0;
const page={locator(){return this},count:async()=>1,getByRole(){return this},first(){return this},click:async()=>{},getAttribute:async()=>null,url:()=> 'https://vk.ru/wall-11_3',
 evaluate:async()=>({out:Array.from({length:106},(_,j)=>({slug:'id'+(100+j),label:'Анна'})),total:6000,moved:i++<3,busy:false})};
(async()=>{
 assert.equal((await list(page,'-11_3',110)).length,106);
 assert.ok(messages.some(x=>x.includes('106 / 6000')));
 assert.ok(messages.some(x=>x.includes('список неполный')));
 i=0;
 page.evaluate=async()=>({out:[{slug:'id'+(i++ + 1),label:'Анна'}],total:6000,moved:true});
 assert.equal((await list(page,'-11_3',115)).length,115);
 write('Dynamic list tests OK\n');
})().catch(err=>{console.error(err);process.exitCode=1});
