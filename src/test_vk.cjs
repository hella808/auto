const {chromium}=require('playwright-core'), assert=require('node:assert/strict');
const {parse,list,inspect}=require('./vk.cjs');
(async()=>{
 const b=await chromium.launch({...(process.env.TEST_CHROME?{executablePath:process.env.TEST_CHROME}:{channel:'msedge'}),headless:true});
 try {
 const p=await b.newPage();
 await p.route('**/*',route=>route.fulfill({contentType:'text/html; charset=utf-8',body:route.request().url().includes('wall')?
 '<main id="post-1_2"><button class="like_btn like" onclick="window.bad=true">Нравится</button><a href="/likes?wall-1_2" onclick="document.querySelector(\'section\').hidden=false;return false">Лайки</a></main><section role="dialog" hidden>Понравилось<a href="/id91">Никита Петров</a><a href="/id92">Саша</a><a href="/id12">Анна Иванова</a><a href="/id91">Никита Петров</a><a href="/id92">Саша</a><a href="/id12">Анна Иванова</a><a href="/club45">Группа</a><a href="/test.name">Lina Smith</a></section>':
 '<button onclick="document.querySelector(\'section\').hidden=false">Подробнее</button><section role="dialog" hidden>Пол: Женский<br>Город: Москва<br>Страна: Россия<br>День рождения: 15 марта 1992<br>Работа: Художник</section>'}));
 await p.goto('https://vk.com/wall-1_2');
 const urls=await list(p,'-1_2',2);
 assert.deepEqual(urls,['https://vk.com/id12','https://vk.com/test.name']);
 assert.equal(await p.evaluate(()=>window.bad),undefined);
 const result=await inspect(p,urls[0]);
 assert.equal(result.birth,'1992-03-15');assert.equal(result.city,'Москва');assert.equal(result.sex,'Женский');assert.equal(result.job,'Художник');
 await p.route('https://vk.ru/**',route=>route.fulfill({contentType:'text/html; charset=utf-8',body:
    `<button aria-label="Оценили 219 человек" onclick="history.pushState({},'', '?w=reactions-229335925_918%3Ftype%3Dpost');document.querySelector('section').hidden=false">219</button>
    <button onclick="window.bad=true">Отправить реакцию «Лайк»</button>
    <section role="dialog" hidden><div role="tablist"><button role="tab">Все 220</button><button role="tab">220</button></div><a href="/id91">Никита Петров</a><a href="/id92">Саша</a><a href="/id12">Анна Иванова</a><a href="/test.name">Lina Smith</a></section>`}));
 await p.goto('https://vk.ru/wall-229335925_918');
 assert.deepEqual(await list(p,'-229335925_918',2),['https://vk.ru/id12','https://vk.ru/test.name']);
 assert.equal(await p.evaluate(()=>window.bad),undefined);
 await p.setContent('<button aria-label="Оценили 2 человека">2</button><section role="dialog">Оценили <a href="/id91">Никита</a><a href="/id92">Саша</a></section>');
 assert.deepEqual(await list(p,'-229335925_918',2),[]);
 console.log('Edge OK');
 } finally {await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
const {femaleName}=require('./names.cjs');
for(const label of ['🌹Алёна Иванова','МАРИЯ','Наталья Петрова','Lina Visser','Ольга'])assert.ok(femaleName(label));
for(const label of ['Никита','Александр','Илья','Саша','Женя','Валя','username','Анна123',''])assert.ok(!femaleName(label));
