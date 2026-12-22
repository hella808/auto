const vk=url=>/^https:\/\/(?:(?:m|www)\.)?vk\.(com|ru)\//i.test(url);
async function messageButton(page){
  if(!vk(page.url()))return null;
  const name=/^(?:Написать(?: сообщение)?|Сообщение|Отправить сообщение|Message|Send message)$/i;
  const actions=page.getByRole('button',{name}).or(page.getByRole('link',{name}));
  const candidates=[];
  for(const item of await actions.all()){
    if(!await item.isVisible()||!await item.isEnabled())continue;
    const safe=await item.evaluate(e=>{
      if(e.closest('form,nav,article,[role=dialog],[data-post-id],[aria-disabled=true],[disabled],aside,[class*=Reply],[class*=Comment]'))return false;
      const link=e.closest('a');
      if(link && link.target==='_blank')return false;
      if(link && link.hasAttribute('href') && !link.getAttribute('href').startsWith('#')){
        if(link.origin!==location.origin || !/^\/(?:im|mail|write|messenger)(?:\/|$|\d)/.test(link.pathname))return false;
      }
      return true;
    });
    if(safe)candidates.push(item);
  }
  return candidates.length===1?candidates[0]:null;
}

async function collectPhotos(page, max=8){
  await page.waitForTimeout(800);
  // Прокрутка вверх — аватар обычно в шапке
  await page.evaluate(()=>window.scrollTo(0,0)).catch(()=>{});
  await page.waitForTimeout(400);

  // 1) Собираем URL картинок из DOM (включая lazy src/srcset)
  const urls=await page.evaluate(()=>{
    const bad=/(?:emoji|icon|logo|sticker|svg|captcha|ads|pixel)/i;
    const out=[];
    const seen=new Set();
    const push=(u,score)=>{
      if(!u||typeof u!=='string')return;
      let abs=u;
      try{abs=new URL(u,location.href).href}catch{return}
      if(!/^https?:/i.test(abs))return;
      if(bad.test(abs))return;
      if(seen.has(abs))return;
      seen.add(abs);
      out.push({url:abs,score:score||0});
    };
    for(const img of document.querySelectorAll('img')){
      if(img.closest('article,[data-post-id],.post,.wall_item,nav,aside,[role=dialog]'))continue;
      const src=img.currentSrc||img.src||img.getAttribute('data-src')||'';
      const srcset=img.getAttribute('srcset')||'';
      const rect=img.getBoundingClientRect();
      const area=Math.max(0,rect.width)*Math.max(0,rect.height);
      const nat=(img.naturalWidth||0)*(img.naturalHeight||0);
      const score=Math.max(area,nat/4);
      if(score<30*30 && nat<80*80)continue;
      push(src,score+10000);
      for(const part of srcset.split(',')){
        const u=part.trim().split(/\s+/)[0];
        push(u,score);
      }
    }
    // background-image в шапке профиля
    for(const el of document.querySelectorAll('[class*="Avatar"],[class*="avatar"],[class*="ProfileHeader"],[class*="OwnerPage"],#profile_photo_link,a[href*="/photo"]')){
      const bg=getComputedStyle(el).backgroundImage||'';
      const m=bg.match(/url\(["']?(https?:[^"')]+)["']?\)/i);
      if(m)push(m[1],5000);
    }
    out.sort((a,b)=>b.score-a.score);
    return out.slice(0,12).map(x=>x.url);
  });

  const images=[];
  for(const url of urls){
    if(images.length>=max)break;
    try{
      const b64=await page.evaluate(async (u)=>{
        const res=await fetch(u,{credentials:'include',mode:'cors'}).catch(()=>null);
        if(!res||!res.ok)return null;
        const buf=await res.arrayBuffer();
        const bytes=new Uint8Array(buf);
        if(bytes.length<2000||bytes.length>8*1024*1024)return null;
        let s='';
        for(let i=0;i<bytes.length;i++)s+=String.fromCharCode(bytes[i]);
        return btoa(s);
      },url);
      if(b64)images.push(b64);
    }catch{}
  }

  // 2) Fallback — screenshot видимых img
  if(!images.length){
    const selectors=[
      '#profile_photo_link img','#profile_avatar img','img.page_avatar_img',
      '[class*="ProfileAvatar"] img','[class*="OwnerPageAvatar"] img',
      '[class*="ProfileHeader"] img','[class*="PageAvatar"] img',
      '[data-testid*="profile_avatar"] img','[data-testid*="profile_photo"] img',
      'a[href*="/photo"] img','img[src*="userapi"]','img[src*="vkuserphoto"]',
      'img[src*="sun"][src*="userapi"]'
    ].join(', ');
    const imgs=page.locator(selectors);
    const scored=[];
    for(const img of await imgs.all()){
      const size=await img.evaluate(e=>{
        if(e.closest('article,nav,aside,[data-post-id],[role=dialog],.post,.wall_item'))return 0;
        const {width:w,height:h}=e.getBoundingClientRect();
        if(Math.min(w,h)<40)return 0;
        return w*h;
      }).catch(()=>0);
      if(size>0)scored.push({img,size});
    }
    scored.sort((a,b)=>b.size-a.size);
    for(const {img} of scored.slice(0,max)){
      try{
        const data=await img.screenshot({type:'png',timeout:4000});
        images.push(data.toString('base64'));
      }catch{}
    }
  }
  return images;
}

async function avatar(page){
  const photos=await collectPhotos(page,1);
  return photos[0]||null;
}

function rand(a,b){return a+Math.random()*(b-a)}

/** Умный набор: по символам, с паузами, поддержка эмодзи (не одним Ctrl+V). */
async function smartType(page, editor, text){
  await editor.click({timeout:3000});
  await page.waitForTimeout(rand(200,500));
  // фокус
  await editor.focus().catch(()=>{});
  const chars=[...String(text||'')];
  for(let i=0;i<chars.length;i++){
    const ch=chars[i];
    // эмодзи и не-BMP — через insertText, обычные — type
    const code=ch.codePointAt(0);
    if(code>0xFFFF || (code>=0x1F300 && code<=0x1FAFF) || (code>=0x2600 && code<=0x27BF)){
      await page.keyboard.insertText(ch);
    }else if(ch==='\n'){
      await page.keyboard.press('Shift+Enter');
    }else{
      await page.keyboard.type(ch,{delay:0});
    }
    let pause=rand(45,130);
    if(/[.,!?;:]/.test(ch))pause+=rand(120,280);
    if(ch===' ')pause+=rand(20,80);
    if(i>0 && i%18===0)pause+=rand(200,450); // короткая «задумчивость»
    await page.waitForTimeout(pause);
  }
}

async function findComposer(page){
  const selectors='[contenteditable="true"],textarea,[role=textbox]';
  const visibleEditors=page.locator(selectors).filter({visible:true});
  for(const editor of await visibleEditors.all()){
    if(!await editor.isEditable().catch(()=>false))continue;
    const ok=await editor.evaluate(e=>{
      if(e.closest('article,[data-post-id],[aria-disabled=true],nav,aside,[class*=Comment]'))return false;
      const hint=['placeholder','aria-label','data-placeholder','aria-placeholder'].map(a=>e.getAttribute(a)||'').join(' ');
      if(/комментар|поиск|search|публикаци/i.test(hint))return false;
      const dialog=e.closest('[role=dialog],.box_layout,[class*=WriteBox],[class*=ChatInput],[class*=Messenger],[class*=ConvoComposer],.im-chat-input');
      const im=/^\/(?:im|mail|messenger|write)(?:\/|$|\d)/.test(location.pathname);
      return !!(dialog||im)&&(/сообщени|message/i.test(hint)||!!e.closest('[class*=ChatInput],[class*=ConvoComposer],.im-chat-input')||/новое сообщение|написать сообщение/i.test(dialog?.innerText||''));
    }).catch(()=>false);
    if(ok)return editor;
  }
  return null;
}

async function composerText(editor){
  return editor.evaluate(e=>(e.value??e.innerText??'').replace(/\r/g,'').trim());
}

// Only a new outgoing message with the same text and a stable positive id counts.
async function matchingMessages(page,text){
  return page.evaluate(text=>{
    const clean=x=>x.normalize('NFC').replace(/[\u200B\uFEFF\uFE0F]/g,'').replace(/\s+/g,' ').trim();
    const ids=[];
    const rows=document.querySelectorAll('[data-message-id],[data-msgid],[data-msg-id],[data-cmid],.im-mess[data-id]');
    for(const row of rows){
      if(!row.getClientRects().length||!row.closest('[data-out="1"],[data-outgoing="true"],.im-mess_out,.im-mess--out,[class*="--outgoing"],[class*="--out"],[class*="MessageOut"]'))continue;
      const id=row.dataset.messageId||row.dataset.msgid||row.dataset.msgId||row.dataset.cmid||row.dataset.id;
      if(!/^[1-9]\d*$/.test(id||''))continue;
      const bad='[data-status="failed"],[data-status="pending"],[data-status="sending"],[class*="--error"],[class*="--pending"],[aria-label*="ошибка" i],[aria-label*="не отправлено" i]';
      if(row.closest(bad)||row.querySelector(bad))continue;
      const nodes=[row,...row.querySelectorAll('.im-mess--text,[class*="MessageText"],[class*="messageText"],[data-testid*="message_text"]')];
      if(nodes.some(node=>clean(node.innerText||'')===clean(text)))ids.push(id);
    }
    return ids;
  },text);
}
async function submitAndCheck(page,editor,text,timeout=15000){
  if(await composerText(editor)!==text.trim())return false;
  const before=new Set(await matchingMessages(page,text));
  const scope=editor.locator('xpath=ancestor::*[@role="dialog" or contains(@class,"ChatInput") or contains(@class,"WriteBox") or contains(@class,"ConvoComposer") or contains(@class,"im-chat-input") or self::form][1]');
  const button=scope.getByRole('button',{name:/^(?:Отправить(?: сообщение)?|Send(?: message)?)$/i}).filter({visible:true});
  try{
    if(await button.count()===1){
      if(!await button.isEnabled())return false;
      await button.click({timeout:3000});
    }else{
      await editor.press('Enter',{timeout:3000});
    }
    const until=Date.now()+timeout;
    let last=null;
    while(Date.now()<until){
      await page.waitForTimeout(300);
      if(!vk(page.url()))break;
      try{
      const ids=await matchingMessages(page,text);
      const current=ids.find(id=>!before.has(id));
      if(current && current===last && (await editor.count()===0 || await composerText(editor)===''))return 'sent';
      last=current;
      }catch{
        // A re-render can briefly remove the composer. Only observe, never resend.
        if(page.isClosed())break;
        last=null;
      }
    }
  }catch{}
  return 'unknown';
}

/**
 * Открыть чат и (если message не пустой) набрать текст «от руки» и отправить.
 * @returns {'opened'|'sent'|false}
 */
async function openChat(page, message=''){
  const action=await messageButton(page);
  if(!action)return false;
  const initial=page.url();
  const selectors='[contenteditable="true"],textarea,[role=textbox]';
  const visibleEditors=page.locator(selectors).filter({visible:true});
  const old=await visibleEditors.elementHandles();
  try{
    await action.click({timeout:4000});
    let editor=null;
    for(let i=0;i<24;i++){
      await page.waitForTimeout(300);
      if(!vk(page.url()))return false;
      if(await page.getByText(/(?:не можете (?:написать|отправить)|нельзя отправить сообщение|отправка сообщений ограничена|ограничил[аи]? (?:круг лиц|возможность)|сообщения только для друзей)/i).first().isVisible())return false;
      editor=await findComposer(page);
      if(editor)break;
    }
    if(!editor)return false;
    const text=String(message||'').trim();
    if(!text)return 'opened';
    await page.waitForTimeout(rand(300,700));
    if(await composerText(editor))return false;
    await smartType(page, editor, text);
    await page.waitForTimeout(rand(400,900));
    return await submitAndCheck(page,editor,text);
  }finally{await Promise.all(old.map(h=>h.dispose().catch(()=>{})))}
}
module.exports={submitAndCheck,messageButton,avatar,collectPhotos,openChat,smartType};
