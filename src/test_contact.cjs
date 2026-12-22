const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {messageButton,avatar,openChat}=require('./contact.cjs');
const {list}=require('./vk.cjs');
(async()=>{
 const b=await chromium.launch({...(process.env.TEST_CHROME?{executablePath:process.env.TEST_CHROME}:{channel:'msedge'}),headless:true});
 try{
  const p=await b.newPage();
  await p.route('**/*',r=>r.fulfill({contentType:'text/html; charset=utf-8',body:'<main></main>'}));
  await p.goto('https://vk.ru/wall-999_1');
  await p.setContent('<button aria-label="Оценили 3 человека"></button><section role="dialog">Оценили<div role="tablist"><button role="tab" aria-selected="true">Все 3</button><button role="tab" onclick="window.bad=true">Лайк</button><button role="tab">Огонь</button></div><a href="/id12">Анна</a><a href="/id13">Ольга</a></section>');
  assert.equal((await list(p,'-999_1',2)).length,2);
  assert.equal(await p.evaluate(()=>window.bad),undefined);
  await p.goto('https://vk.ru/id12');
  await p.setContent('<button disabled>Написать</button><article><button>Сообщение</button></article>');
  assert.equal(await messageButton(p),null);
  await p.setContent('<button onclick="document.querySelector(\'section\').hidden=false">Написать сообщение</button><section hidden role="dialog">Вы не можете отправить сообщение</section>');
  assert.equal(await openChat(p),false);
  await p.setContent('<div class="ProfileAvatar"><img></div><button onclick="document.querySelector(\'section\').hidden=false">Сообщение</button><section hidden role="dialog"><textarea placeholder="Напишите сообщение"></textarea><button onclick="window.sent=true">Отправить</button></section>');
  await p.evaluate(async()=>{const img=document.querySelector('img');const c=document.createElement('canvas');c.width=c.height=160;img.src=c.toDataURL();await img.decode()});
  assert.ok((await avatar(p)).startsWith('iVBOR'));
  assert.ok(await openChat(p));
  assert.equal(await p.locator('textarea').inputValue(),'');
  assert.equal(await p.evaluate(()=>window.sent),undefined);
  console.log('contact OK');
 } finally {await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
