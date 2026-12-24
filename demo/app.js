const $ = id => document.getElementById(id);
const offline = window.veliooOffline;
const [report, features] = offline ? [offline.report, offline.features] : await Promise.all(['report','features'].map(async file => {
  const response=await fetch('/demo/'+file+'.json');
  if (!response.ok) throw Error('Не удалось загрузить '+file);
  return response.json();
}));
const el=(tag,txt,cls)=>{const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;return e};
const presets={
  'Интерфейс':['PDF готов — счёт № 104 на 1 290 ₽\nСкачать файл   Открыть папку   Ещё',14,1.45],
  'Абзац':['К вечеру ветер стих. Лодки вышли из бухты, и вода стала тихой. На воде ещё дрожали отражения жёлтых окон. За узкой полосой берега начинался лес.',16,1.55],
  'Заголовок':['Тихая гавань',84,1.08],
  'Русский + латиница':['Велио / Velioo\nPDF готов — счёт № 104 на 1 290 ₽',32,1.3],
  'Диакритика':['Ёлка / Ёлка · май / май\nА́ Е́ Ё́ И́ О́ У́ Ы́ Э́ Ю́ Я́\nа́ е́ ё́ и́ о́ у́ ы́ э́ ю́ я́',38,1.55]
};
const defaults={family:'full',style:'Velioo-Regular.woff2',wght:400,opsz:14,ROND:50,size:84,leading:1.08,tracking:0,auto:true,preset:'Заголовок',flags:{}};
let state=structuredClone(defaults), page='type', token=0, checkedFile='';
const controls={};
const files=report.files.filter(f=>f.file.endsWith('.woff2'));
const statics=files.filter(f=>!f.axes.length).sort((a,b)=>a.weight-b.weight||a.italic-b.italic);
function file(){return files.find(f=>f.file===(state.family==='static'?state.style:
  state.family==='full'?'VeliooVariable.woff2':'VeliooVariableFriendly.woff2'))}
const familyName=(f,ref=false)=>(ref?'Reference':'Velioo')+(f.axes.length===3?'':f.axes.length===2?' Friendly':' Static');
const dir=ref=>ref?'/demo/reference/':'/fonts/webfonts/';
const refName=f=>f.file.replace('Velioo','Allo');
for(const f of statics){const o=el('option',f.style+' · '+f.weight);o.value=f.file;$('style').append(o)}
for(const f of files){
  const face=new FontFace(familyName(f,true),'url("'+(offline?.urls[refName(f)]||dir(true)+refName(f))+'")',{
    style:f.italic?'italic':'normal',weight:f.axes.length?'100 900':String(f.weight)});
  document.fonts.add(face);
}
const config=[
 ['wght','Насыщенность',100,900,1,[100,400,600,900],''],
 ['opsz','Оптический размер',9,32,.1,[9,14,20,32],''],
 ['ROND','Скругление',0,100,1,[0,10,30,50,100],''],
 ['size','Кегль',12,120,1,[12,16,48,96],' px'],
 ['leading','Интерлиньяж',.85,2.2,.01,[],''],
 ['tracking','Трекинг',-.06,.15,.001,[],' em']
];
for(const [key,label,min,max,step,stops,unit] of config){
  const box=el('div',null,'ctrl'),head=el('div',null,'ctrl-head'),l=el('label',label),out=el('output');
  const input=el('input');Object.assign(input,{id:key,type:'range',min,max,step});l.htmlFor=key;out.htmlFor=key;
  const number=el('input');Object.assign(number,{id:key+'-number',type:'number',min,max,step,inputMode:'decimal'});
  number.setAttribute('aria-label',label+(unit?' ('+unit.trim()+')':'')+' — точное значение');
  const readout=el('div',null,'numeric');readout.append(number,out);
  head.append(l,readout);box.append(head,input);
  const apply=v=>{
    const parsed=Number(v);
    if(v!==''&&Number.isFinite(parsed))state[key]=Number(Math.min(max,Math.max(min,Math.round((parsed-min)/step)*step+min)).toFixed(3));
    update();
  };
  input.oninput=()=>apply(input.value);
  number.onchange=()=>apply(number.value);
  if(stops.length){
    const strip=el('div',null,'stops');
    for(const v of stops){
      const b=el('button',v);b.setAttribute('aria-label',label+' '+v);b.onclick=()=>apply(v);
      strip.append(b);
    }box.append(strip);
  }
  if(key==='opsz'){
    const a=el('label',null,'auto'),c=el('input');c.type='checkbox';c.id='auto';c.onchange=()=>{state.auto=c.checked;update()};
    a.append(c,'Авто по кеглю');box.append(a);
  }
  controls[key]={box,input,number,out,unit};$(key==='size'||key==='leading'||key==='tracking'?'type-controls':'axes').append(box);
}
for(const [key,[txt,size,leading]] of Object.entries(presets)){
  const b=el('button',key);b.onclick=()=>{Object.assign(state,{preset:key,size,leading,tracking:0});$('sample').value=txt;update()};$('presets').append(b);
}
function variation(f){
  const settings=[];
  if(f.axes.some(a=>a.tag==='opsz')&&!state.auto)settings.push('"opsz" '+state.opsz);
  if(f.axes.some(a=>a.tag==='ROND'))settings.push('"ROND" '+state.ROND);
  return settings.join(', ')||'normal';
}
function flags(values){return Object.entries(values).map(([k,v])=>'"'+k+'" '+Number(v)).join(', ')||'normal'}
function styleSample(node,f,ref=false){
  Object.assign(node.style,{fontFamily:'"'+familyName(f,ref)+'"',fontWeight:f.axes.length?state.wght:f.weight,
    fontStyle:f.italic?'italic':'normal',fontVariationSettings:variation(f),
    fontOpticalSizing:f.axes.length&&state.auto?'auto':'none',fontFeatureSettings:flags(state.flags),
    fontSize:state.size+'px',lineHeight:state.leading,letterSpacing:state.tracking+'em'});
}
function css(f){
  return '@font-face {\n  font-family: "'+familyName(f)+'";\n  src: url("'+dir(false)+f.file+'") format("woff2");\n  font-weight: '+(f.axes.length?'100 900':f.weight)+';\n  font-style: '+(f.italic?'italic':'normal')+';\n  font-display: swap;\n}\n\n.sample {\n  font-family: "'+familyName(f)+'", sans-serif;\n  font-synthesis: none;\n  font-weight: '+(f.axes.length?state.wght:f.weight)+';\n  font-style: '+(f.italic?'italic':'normal')+';\n  font-size: '+state.size+'px;\n  line-height: '+state.leading+';\n  letter-spacing: '+state.tracking+'em;\n  font-optical-sizing: '+(f.axes.length&&state.auto?'auto':'none')+';\n  font-variation-settings: '+variation(f)+';\n  font-feature-settings: '+flags(state.flags)+';\n}';
}
function activeSample(){
  const f=file(),nodes=[$('sample'),...document.querySelectorAll('.selected, .coverage b')];
  for(const n of nodes)styleSample(n,f);
  for(const n of document.querySelectorAll('.coverage b'))n.style.fontSize='26px';
  styleSample($('original'),f,true);styleSample($('latin'),f);
  for(const n of document.querySelectorAll('.effect')){
    styleSample(n,f);
    const baseline=n.dataset.tag==='case'?{calt:0}:{};
    n.style.fontFeatureSettings=flags({...baseline,[n.dataset.tag]:Number(n.dataset.on)});
  }
}
function update(){
  const f=file(),axis=f.axes.map(a=>a.tag);
  document.body.dataset.mode=page;
  $('family').value=state.family;$('style').value=state.style;$('style-wrap').hidden=state.family!=='static';
  for(const [key,{box,input,number,out,unit}] of Object.entries(controls)){
    box.hidden=['opsz','wght','ROND'].includes(key)&&!axis.includes(key);
    const automatic=key==='opsz'&&state.auto;
    input.value=number.value=state[key];input.disabled=number.disabled=automatic;out.textContent=automatic?'авто':unit.trim();
    for(const b of box.querySelectorAll('.stops button'))b.disabled=automatic;
  }
  $('auto').checked=state.auto;
  $('sheet-name').textContent=f.family+' · '+f.style;$('sheet-size').textContent=state.size+' px';
  $('sheet-location').textContent=f.axes.length?'wght '+state.wght+' · opsz '+(state.auto?'авто':state.opsz)+' · ROND '+(axis.includes('ROND')?state.ROND:50):f.weight+' · opsz 14 · ROND 50';
  for(const b of $('presets').children)b.setAttribute('aria-pressed',b.textContent===state.preset);
  $('css').textContent=css(f);$('file').textContent=f.file;
  for(const c of document.querySelectorAll('[data-feature]'))c.checked=state.flags[c.dataset.feature]??defaultOn.has(c.dataset.feature);
  activeSample();fitEditor();
  if(checkedFile===f.file)return;
  checkedFile=f.file;
  const id=++token;
  $('load').textContent='Загрузка…';
  document.fonts.load((f.italic?'italic ':'')+(f.axes.length?state.wght:f.weight)+' 16px "'+familyName(f)+'"','ЖёЯ').then(list=>{
    if(id===token){$('load').textContent=list.length&&list.every(x=>x.status==='loaded')?'Загружен':'Файл недоступен';fitEditor()}
  }).catch(()=>{if(id===token){checkedFile='';$('load').textContent='Ошибка загрузки'}});
}
function fitEditor(){if(page==='type'){const t=$('sample');t.style.height='auto';t.style.height=Math.max(160,t.scrollHeight+2)+'px'}}
$('sample').oninput=()=>{state.preset='';for(const b of $('presets').children)b.setAttribute('aria-pressed','false');fitEditor()};
window.addEventListener('resize',fitEditor);
$('latin-input').oninput=()=>{$('original').textContent=$('latin').textContent=$('latin-input').value};$('latin-input').oninput();
$('family').onchange=e=>{state.family=e.target.value;update()};$('style').onchange=e=>{state.style=e.target.value;update()};
$('reset').onclick=()=>{state=structuredClone(defaults);$('sample').value=presets[state.preset][0];update()};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('css').textContent);$('copy').textContent='Скопировано'}catch{$('copy').textContent='Выделите CSS ниже'}setTimeout(()=>{$('copy').textContent='Скопировать CSS'},1600)};
for(const b of document.querySelectorAll('[data-page]'))b.onclick=()=>{
  page=b.dataset.page;
  foldSettings(page!=='type');
  for(const p of ['type','compare','features','products'])$(p).hidden=p!==page;
  for(const item of document.querySelectorAll('[data-page]'))item.setAttribute('aria-pressed',item===b);
  $('page-title').textContent={type:'Проба шрифта',compare:'Сравнение',features:'Фичи и покрытие',products:'Сценарии'}[page];update();
};
function foldSettings(fold){
  document.querySelector('aside').classList.toggle('folded',fold);
  $('settings-toggle').setAttribute('aria-expanded',!fold);
  $('settings-toggle').textContent=fold?'Развернуть':'Свернуть';
}
$('settings-toggle').onclick=()=>foldSettings(!document.querySelector('aside').classList.contains('folded'));
for(const w of [100,550,900]){
  const row=el('div',null,'matrix-row');
  for(const o of [9,20,32]){
    const cell=el('div',null,'cell');cell.append(el('small','wght '+w+' · opsz '+o));
    for(const r of [0,50,100]){
      const sample=el('span','Дж Фя');sample.title='ROND '+r;Object.assign(sample.style,{fontWeight:w,fontVariationSettings:'"opsz" '+o+', "ROND" '+r});cell.append(sample)
    }row.append(cell)
  }$('matrix').append(row)
}
const defaultOn=new Set(['ccmp','calt','liga','kern','mark','mkmk']);
for(const f of statics.filter(f=>f.italic)){
  const row=el('div'),label=el('small',f.weight+' · '+f.file),sample=el('div','Фьорд, Щука / Fjord — Дд Лл Жж');
  Object.assign(sample.style,{fontFamily:'"Velioo Static"',fontStyle:'italic',fontWeight:f.weight,fontSize:'36px',lineHeight:'1.3',overflowWrap:'anywhere'});
  row.append(label,sample);$('oblique-proof').append(row);
}
for(const [size,w,r,o,italic] of [[12,400,50,9,false],[14,500,50,14,false],[16,400,50,14,false],
  [48,550,72,21,false],[96,900,100,32,false],[52,700,50,14,true]]){
  const label=el('small',[size+' px',w,'ROND '+r,'opsz '+o,italic?'Bold Oblique':'Variable'].join(' / '));
  const sample=el('div',size<20?'PDF готов — счёт № 104 на 1 290 ₽. Ёлка и Ёлка. Дядя Фёдор живёт у озера. Зима́, щу́ка, подъём.':
    size===96?'Жёлтый лёд / Ice':italic?'Фьорд, Щука / Fjord':'Джаз и фьорды / Jazz');
  Object.assign(sample.style,{fontFamily:italic?'"Velioo Static"':'"Velioo"',fontSize:size+'px',fontWeight:w,
    fontStyle:italic?'italic':'normal',fontVariationSettings:italic?'normal':'"ROND" '+r+', "opsz" '+o,
    lineHeight:'1.35',padding:'4px 0 14px',overflowWrap:'anywhere'});
  $('review-sheet').append(label,sample);
}
for(const [tag,[title,sample,desc]] of Object.entries(features)){
  const card=el('div',null,'feature'),head=el('div',null,'feature-head'),label=el('label',title),check=el('input');
  check.type='checkbox';check.id='f-'+tag;check.dataset.feature=tag;label.htmlFor=check.id;
  check.onchange=()=>{state.flags[tag]=check.checked;update()};head.append(check,el('code',tag),label);
  const pair=el('div',null,'feature-pair');
  for(const on of [0,1]){const col=el('div'),s=el('div',sample,'effect');s.dataset.tag=tag;s.dataset.on=on;col.append(el('small',on?'Включено':'Выключено'),s);pair.append(col)}
  card.append(head,el('p',desc,'sub'),pair);$('feature-grid').append(card)
}
for(const cp of report.coverage){
  const ch=String.fromCodePoint(cp),cell=el('div');
  cell.append(el('b',({32:'SP',160:'NB',8239:'NNB'})[cp]||(/\p{Mark}/u.test(ch)?'◌'+ch:ch)),el('small','U+'+cp.toString(16).toUpperCase().padStart(4,'0')));$('coverage').append(cell)
}
for(const line of report.summary)$('results').append(el('p',line));
if(report.spacing){
  const details=el('details');details.append(el('summary','Минимальные просветы · VeliooVariable.ttf'));
  for(const p of report.spacing)details.append(el('p','wght '+p.wght+' · opsz '+p.opsz+' · ROND '+p.ROND+' — «'+p.pair+'», '+p.minGap+' ед. из 2048 на em. Проверено пар: '+p.pairs+'.'));
  $('results').append(details);
}
for(const f of report.files){
  const d=el('details');d.append(el('summary',f.file),el('p',f.cmap+' кодовых точек · '+f.glyphs+' глифов · '+f.tests.join(' · ')),el('code','SHA-256 '+f.sha256));
  if(f.refSha256)d.append(el('p','Эталон '+refName(f)),el('code','SHA-256 '+f.refSha256));$('results').append(d)
}
if(report.ui){
  const details=el('details');
  details.append(el('summary',report.ui.file),el('p',report.ui.bytes+' байт · '+report.ui.coverage+' кодовых точек · wght 400–700'),
    el('code','SHA-256 '+report.ui.sha256));
  $('results').append(details);
}
for(const f of report.office||[]){
  const d=el('details');d.append(el('summary',f.file),el('p','Статический TrueType для документов'),el('code','SHA-256 '+f.sha256));
  $('results').append(d);
}
(offline ? Promise.resolve(offline.browser) : fetch('/demo/browser.json').then(r=>r.ok?r.json():null)).then(r=>{
  if(r){const details=el('details');details.append(el('summary','Проверка в браузере · '+r.browser));
    for(const s of r.summary)details.append(el('p',s));
    for(const [file,ps,count] of r.files)details.append(el('p',file+' → '+ps+' · '+count+' глифов в контрольной строке'));
    $('results').prepend(details)}
});
$('simulate-fallback').onchange=e=>$('first-screen').classList.toggle('simulate-fallback',e.target.checked);
update();
