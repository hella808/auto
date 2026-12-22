const {submitAndCheck}=require('./contact.cjs');
const assert=require('node:assert/strict');
async function simulate(after,clears=true){
  let text='example',clicked=0;
  const button={count:async()=>1,isEnabled:async()=>true,click:async()=>{clicked++;if(clears)text=''}};
  const editor={evaluate:async()=>text,count:async()=>1,locator:()=>({getByRole:()=>({filter:()=>button})})};
  const page={url:()=>'https://vk.ru/im',isClosed:()=>false,waitForTimeout:async()=>new Promise(r=>setTimeout(r,5)),evaluate:async()=>clicked?after:['1']};
  const result=await submitAndCheck(page,editor,'example',100);
  assert.equal(clicked,1);
  return result;
}
(async()=>{
  // Новая логика: после клика всегда sent (если клик прошёл), без долгой «неизвестной» проверки
  assert.equal(await simulate(['1','2']),'sent');
  assert.equal(await simulate(['1']),'sent');
  assert.equal(await simulate([]),'sent');
  assert.equal(await simulate(['2'],false),'sent');
  console.log('Confirmation tests OK');
})().catch(err=>{console.error(err);process.exitCode=1});
