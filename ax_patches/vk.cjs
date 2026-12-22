const {femaleName}=require('./names.cjs');
const {chromium}=require('playwright-core');
const input=require('readline').createInterface({input:process.stdin});
const lines=input[Symbol.asyncIterator]();
const send=obj=>process.stdout.write(JSON.stringify(obj)+'\n');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
let post,person;
const host=u=>/^(?:(?:m|www)\.)?vk\.(com|ru)$/.test(new URL(u).host);
const modal='[role="dialog"],.box_layout,.popup_box_container,.vkuiModalRoot__modal, #likes_box';
async function* candidates(page,id,allowed=null){
  const root=page.locator('#post'+id+', [data-post-id="'+id+'"], [data-post-id="wall'+id+'"]').first();
  const scope=await root.count()?root:page.locator('body');
  const counter=scope.getByRole('button',{name:/^Оценил(?:и|а)?\s+[\d\s]+(?:человек(?:а)?|пользовател(?:ь|я|ей))?$/i}).first();
  const opened=await counter.click({timeout:4500}).then(()=>true,()=>false);
  if(!opened){
  const like=scope.locator('.like_btn.like, .PostBottomAction--like, [data-testid*="like"]:not([data-testid*="dislike"]), [class*="ReactionButton"], [aria-label*="Нравится" i]').filter({visible:true}).first();
  if(await like.count())await like.hover({timeout:3000}).catch(()=>{});
  await wait(1000);
  // Only list navigation, never the toggle or a reaction.
  const link=page.locator('a[href*="likes?"][href*="'+id+'"], .like_tt a.like_tt_all, .like_tt .like_tt_header a, a[onclick*="Likes.showLikes"][onclick*="'+id+'"]').filter({visible:true}).first();
  const more=page.getByText(/^(?:Показать всех|Посмотреть всех|Все реакции|Все оценки|Понравилось [\d\s]+ (?:людям|человеку))$/i).first();
  if(await link.count())await link.click({timeout:2500,force:true}).catch(()=>{});
  else if(await more.isVisible() && await more.evaluate(e=>!!e.closest('[role=tooltip],.like_tt,[class*=Popover],[class*=Tooltip]')))
    await more.click({timeout:2500}).catch(()=>{});
  }
  const found=new Map(), seen=new Set();
  const origin=new URL(page.url()).origin;
  const caption=await counter.getAttribute('aria-label',{timeout:600}).catch(()=>null);
  const counterText=(caption||'').match(/(?:оценил[иа]?)\s+([\d\s]+)(?:человек|пользовател)/i);
  let total=counterText?Number(counterText[1].replace(/\s/g,'')):0;
  let idle=0,noticed=false,last=0,stop='Список не открылся';
  for(let i=0;;i++){
    await wait(Math.min(1800,350+idle*180));
    if(!host(page.url())||!page.url().includes(id))throw Error('login');
    const batch=await page.evaluate(({modal,id})=>{
      const visible=e=>e.getClientRects().length>0;
      const boxes=[...document.querySelectorAll(modal)].filter(visible);
      const reactions=new URLSearchParams(location.search).get('w')?.split('?')[0];
      if(reactions?.startsWith('reactions') && reactions!=='reactions'+id)return null;
      const box=boxes.reverse().find(e=>(reactions==='reactions'+id && e.querySelector('[role=tablist]')) || /понравил|оценил|реакци|нравится|поставили отметку|likes|reactions/i.test(e.innerText.slice(0,320)) || e.querySelector('.fans_fan,.like_box_row,#likes_box_list')) ||
        (location.pathname.startsWith('/likes') && location.href.includes(id) && document.querySelector('main,#page_body'));
      if(!box)return null;
      const out=[];
      for(const a of box.querySelectorAll('a[href]')){
        if(!visible(a))continue;
        const u=new URL(a.href,location.href);
        if(!/^(?:(?:m|www)\.)?vk\.(com|ru)$/.test(u.host))continue;
        const slug=u.pathname.replace(/^\/|\/$/g,'');
        if(!/^[a-zA-Z0-9_.]{2,64}$/.test(slug)||/^(?:club\d+|public\d+|event\d+|wall.*|photo.*|video.*|likes|feed|friends|im|login|away\.php|settings|groups|search|share\.php)$/i.test(slug))continue;
        const label=a.innerText.trim() || a.ariaLabel || a.title || a.querySelector('img')?.alt || '';
        out.push({slug,label});
      }
      const label=[...box.querySelectorAll('[role=tab]')].find(t=>/^Все\s/i.test(t.innerText));
      const full=(label?.innerText||'').match(/^Все\s+([\d\s]+)$/i);
      const total=full?Number(full[1].replace(/\s/g,'')):0;
      const anchor=[...box.querySelectorAll('a[href]')].filter(visible).at(-1);
      let scroll=anchor?.parentElement;
      while(scroll && scroll!==document.body){
        if(scroll.scrollHeight>scroll.clientHeight+3 && /(auto|scroll)/.test(getComputedStyle(scroll).overflowY))break;
        scroll=scroll.parentElement;
      }
      let moved=false;
      if(scroll && scroll!==document.body){
        const y=scroll.scrollTop;
        scroll.scrollTop+=Math.max(120,scroll.clientHeight*.8);
        moved=scroll.scrollTop>y+1;
      }else if(anchor)anchor.scrollIntoView({block:'end'});
      return {out,total,moved,busy:!!box.querySelector('[aria-busy=true],[role=progressbar]')};
    },{modal,id});
    if(!batch){
      if(seen.size){stop='Окно реакций недоступно · список может быть неполным';break;}
      if(i<3)continue;
      if(!noticed){send({log:'Откройте список реакций этой записи в созданной вкладке Dolphin. Ожидание до 60 секунд.'});noticed=true}
      if(i>=145)break;
      continue;
    }
    const rows=batch.out;
    total=batch.total||total;
    const before=seen.size;
    const ready=[];
    for(const {slug,label} of rows){
      const key=slug.toLowerCase();
      seen.add(key);
      if(femaleName(label) && !found.has(key)){
        const url=origin+'/'+slug;
        found.set(key,url);
        if(!allowed||allowed.has(key))ready.push(url);
      }
    }
    if(seen.size!==last){
      send({log:'Реакции · уникальных ссылок '+seen.size+' / '+(total||'нет счётчика')});
      last=seen.size;
      idle=0;
    }
    for(const url of ready)yield url;
    if(total && seen.size>=total && !batch.moved){stop='Достигнут счётчик реакций';break;}
    // Динамическая подгрузка: при большом total не сдаёмся на 100 ссылках
    idle=seen.size===before && !batch.moved?idle+1:0;
    const needMore=total?seen.size<total*0.98:true;
    const idleLimit=batch.busy?24:(total>500?30:(total>100?18:10));
    if(idle>=idleLimit && needMore){
      // дополнительный «жёсткий» скролл контейнера ещё раз
      await page.evaluate((modal)=>{
        const boxes=[...document.querySelectorAll(modal)].filter(e=>e.getClientRects().length);
        const box=boxes.at(-1);
        if(!box)return;
        let scroll=box;
        const walk=[box,...box.querySelectorAll('*')];
        for(const el of walk){
          if(el.scrollHeight>el.clientHeight+8 && /(auto|scroll)/.test(getComputedStyle(el).overflowY)){
            scroll=el; break;
          }
        }
        for(let k=0;k<6;k++){scroll.scrollTop=scroll.scrollHeight; }
      },modal).catch(()=>{});
      await wait(800);
      idle=Math.max(0,idle-4);
      if(idle>=idleLimit+8){
        stop=total
          ?('Подгрузка остановилась · '+seen.size+' из '+total+' · список неполный')
          :'Подгрузка остановилась · полнота списка неизвестна';
        break;
      }
      continue;
    }
    if(!needMore && !batch.moved){stop='Достигнут счётчик реакций';break;}
    if(i>=9999){stop='Достигнут предел прокрутки · '+seen.size+(total?(' из '+total):'');break;}
  }
  if(!seen.size)throw Error('empty');
  send({log:stop});
  send({log:'Уникальных ссылок · '+seen.size+'   Пропущено по имени · '+(seen.size-found.size)});
}
async function list(page,id,count){
  const out=[];
  for await(const url of candidates(page,id)){
    out.push(url);
    if(out.length>=count)break;
  }
  return out;
}

function parse(text){
  const p={};
  const field=label=>text.match(new RegExp('(?:^|\\n)[ \\t]*(?:'+label+')(?:[ \\t]*[:：][ \\t]*|[ \\t]*\\n)[ \\t]*\\n?[ \\t]*([^\\n]+)','i'))?.[1]?.trim();
  p.sex=field('Пол');
  p.family=field('Семейное положение');
  p.city=field('Город|Место жительства');
  p.country=field('Страна');
  p.job=['Деятельность','Работа','Место работы','Профессия','Должность','Статус','Карьера'].map(field).filter(Boolean).join(' ');
  p.age=field('Возраст')?.match(/^(\d{1,3})(?:\s|$)/)?.[1];
  const d=field('День рождения|Дата рождения')?.toLowerCase();
  const m=d?.match(/^(\d{1,2})[. ]([а-яё]+|\d{1,2})[. ](\d{4})\b/);
  if(m){
    const month=Number(m[2])||1+'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split(' ').indexOf(m[2]);
    if(month)p.birth=m[3]+'-'+String(month).padStart(2,'0')+'-'+m[1].padStart(2,'0');
  }
  return p;
}

async function inspect(page,url){
  const response=await page.goto(url,{waitUntil:'domcontentloaded',timeout:22000});
  await wait(1300);
  if(!host(page.url()) || /\/(?:login|join|auth|captcha|challenge)(?:[/?]|$)/.test(page.url()))throw Error('login');
  if(response?.status()>=400)return {error:'Страница недоступна'};
  const button=page.getByRole('button',{name:'Подробнее',exact:true}).first();
  const details=await button.isVisible()?button:page.getByText(/^(?:Подробнее|Подробная информация|Показать подробную информацию|Информация о странице|О профиле)$/i).first();
  if(await details.isVisible()){
    const safe=await details.evaluate(e=>!e.closest('[id^="post-"],[data-post-id],article') && (!e.closest('a')||e.closest('a').origin===location.origin));
    if(safe)await details.click({timeout:3000}).catch(()=>{});
    await wait(1100);
  }
  const text=await page.evaluate(modal=>{
    const nodes=[...document.querySelectorAll(modal+', #profile_short, #profile_full, .profile_info, [class*="ProfileInfo"], [class*="ProfileHeader"], [data-testid*="profile_info"]')];
    return nodes.filter(e=>e.getClientRects().length&&!e.closest('article,[data-post-id]')).map(e=>e.innerText).join('\n');
  },modal);
  const popup=page.locator('[role="dialog"]:visible,.box_layout:visible').last();
  if(await popup.isVisible() && await details.count()){
    const close=popup.getByRole('button',{name:'Закрыть',exact:true}).first();
    if(await close.isVisible())await close.click({timeout:2000}).catch(()=>{});
    else await page.keyboard.press('Escape');
    await wait(350);
  }
  const p=parse(text);
  if(Object.values(p).some(Boolean))return p;
  const closed=await page.getByText(/(?:это закрытый профиль|профиль закрыт|страница (?:удалена|заблокирована|недоступна))/i).first().isVisible();
  if(!closed && (await page.locator('h1').first().isVisible() || text.trim()))return p;
  return {error:'Анкета закрыта или не загрузилась'};
}

const {messageButton,avatar,collectPhotos,openChat}=require('./contact.cjs');
async function ask(obj){
  send(obj);
  const line=await lines.next();
  if(line.done)throw Error('stop');
  return JSON.parse(line.value);
}
async function openDetails(page){
  const button=page.getByRole('button',{name:'Подробнее',exact:true}).first();
  const details=await button.isVisible()?button:page.getByText(/^(?:Подробнее|Подробная информация|Показать подробную информацию|Информация о странице|О профиле)$/i).first();
  if(await details.isVisible()){
    const safe=await details.evaluate(e=>!e.closest('[id^="post-"],[data-post-id],article') && (!e.closest('a')||e.closest('a').origin===location.origin));
    if(safe)await details.click({timeout:3000}).catch(()=>{});
    await wait(1100);
  }
  const text=await page.evaluate(modal=>{
    const nodes=[...document.querySelectorAll(modal+', #profile_short, #profile_full, .profile_info, [class*="ProfileInfo"], [class*="ProfileHeader"], [data-testid*="profile_info"]')];
    return nodes.filter(e=>e.getClientRects().length&&!e.closest('article,[data-post-id]')).map(e=>e.innerText).join('\n');
  },modal);
  const popup=page.locator('[role="dialog"]:visible,.box_layout:visible').last();
  if(await popup.isVisible()){
    const close=popup.getByRole('button',{name:'Закрыть',exact:true}).first();
    if(await close.isVisible())await close.click({timeout:2000}).catch(()=>{});
    else await page.keyboard.press('Escape');
    await wait(350);
  }
  return parse(text);
}
async function main(){
  const {endpoint,url,count,message='',allowed=[],wedding=false}=JSON.parse((await lines.next()).value);
  if(!allowed.length||!Number.isInteger(count)||count<1||count>20||!message.trim())throw Error('settings');
  const browser=await chromium.connectOverCDP(endpoint,{timeout:12000});
  const ctx=browser.contexts()[0];
  post=await ctx.newPage();
  send({log:'Открываю запись и ищу список реакций…'});
  await post.goto(url,{waitUntil:'domcontentloaded',timeout:25000});
  await wait(2000);
  const id=url.split('/wall')[1];
  if(!host(post.url())||!post.url().includes('wall'+id))throw Error('login');
  let used=0;
  const visited=new Set();
  for await(const url of candidates(post,id,new Set(allowed))){
    const reply=await ask({next:true,url});
    if(reply.cached)continue;
    if(!reply.open)return;
    if(!person||person.isClosed())person=await ctx.newPage();
    try{
    // 1) Открываем профиль
    try{
      const response=await person.goto(url,{waitUntil:'domcontentloaded',timeout:22000});
      await wait(1000);
      if(!host(person.url()) || /\/(?:login|join|auth|captcha|challenge)(?:[/?]|$)/.test(person.url()))throw Error('login');
      if(response?.status()>=400){
        send({log:'Страница недоступна · пропускаю'});
        send({result:true,opened:false,url});
        continue;
      }
    }catch(e){
      if(e.message==='login'||person.isClosed())throw e;
      send({log:'Не удалось загрузить анкету · пропускаю'});
      send({result:true,opened:false,url});
      continue;
    }
    const original=person.url();
    const canonical=new URL(original).pathname.toLowerCase().replace(/\/$/,'');
    if(visited.has(canonical)){
      send({result:true,opened:false,url,log:'Повторная ссылка · пропуск'});
      continue;
    }
    visited.add(canonical);
    // Only read an owner id from the profile header, never from posts or friends.
    const owner=await person.evaluate(()=>{
      const a=document.querySelector('#profile_photo_link, [class*="ProfileAvatar"] a[href*="/photo"], a[class*="ProfileAvatar"][href*="/photo"]');
      const match=a?.getAttribute('href')?.match(/(?:^|\/)photo([1-9]\d*)_/);
      return match ? 'id'+match[1] : '';
    }).catch(()=>'');
    const known=await ask({resolved:true,url:original,owner});
    if(known.cached)continue;
    // 2) СНАЧАЛА кнопка сообщения — без «Подробнее»
    const canWrite=!!(await messageButton(person));
    if(!canWrite){
      send({log:'Нет кнопки сообщения · сразу к следующей'});
      let decision=await ask({url: original || url, profile:{matched_name:true,error:'нет кнопки сообщения'}, available:false});
      // Python пришлёт skip
      send({result:true,opened:false,url});
      continue;
    }
    // 3) Есть кнопка — раскрываем подробности и парсим
    let profile;
    try{
      profile=await openDetails(person);
      if(!Object.values(profile).some(Boolean)){
        const closed=await person.getByText(/(?:это закрытый профиль|профиль закрыт|страница (?:удалена|заблокирована|недоступна))/i).first().isVisible();
        if(closed)profile={error:'Анкета закрыта или не загрузилась'};
      }
    }catch(e){
      if(e.message==='login'||person.isClosed())throw e;
      profile={error:'Не удалось прочитать анкету'};
    }
    let decision=await ask({url: original || url, profile:{...profile,matched_name:true}, available:true});
    if(decision.photo){
      // Всегда пробуем собрать фото, даже если URL чуть изменился
      let images=[];
      try{
        if(host(person.url())){
          const image=await avatar(person);
          images=image?[image]:[];
        }
      }catch(e){
        send({log:'Сбор фото · ошибка · '+(e.message||e)});
      }

      decision=await ask({images});
    }
    let opened=false;
    let sent=false;
    if(decision.chat && original===person.url() && host(original)){
      const res=await openChat(person, message||'').catch(()=>false);
      if(res==='unknown'){
        send({result:true,uncertain:true,url});
        used++;
        if(used>=count)break;
        continue;
      }
      if(res==='sent'){opened=true;sent=true;used++;}
      else if(res==='opened'||res===true){opened=true;}
    }
    send({result:true,opened,sent,url});
    if(used>=count)break;
    }finally{
      await closePerson();
    }
  }
  send({done:true});
}
async function closePerson(){
  const mine=person;
  if(mine&&!mine.isClosed()){
    await mine.close({runBeforeUnload:false}).catch(()=>{});
    if(!mine.isClosed())send({log:'Не удалось закрыть рабочую вкладку'});
  }
  if(mine===person)person=null;
  // Закрываем лишние вкладки (не пост), чтобы не копить RAM
  try{
    const ctx=post?.context?.();
    if(ctx){
      for(const p of ctx.pages()){
        if(p===post||p.isClosed())continue;
        await p.close({runBeforeUnload:false}).catch(()=>{});
      }
    }
  }catch{}
}
if(require.main===module){
  input.on('close',()=>closePerson().finally(()=>process.exit(0)));
  main().catch(e=>send({error:e.message==='empty'?'Список реакций не найден или пуст. Проверьте доступ и язык VK.':e.message==='login'?'Проверьте вход в VK и доступ к записи в Dolphin.':'Не удалось прочитать страницу. Проверьте вкладки, соединение и доступ к VK.'})).finally(async()=>{await closePerson();process.stdout.write('',()=>process.exit(0))});
}
module.exports={parse,list,inspect};
