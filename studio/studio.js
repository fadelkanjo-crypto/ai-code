'use strict';
const specs=[
  {key:'title',name:'شاشة',def:'طلبات تجريبية',shape:'screen'},
  {key:'field',name:'حقل',def:'عنوان الطلب',shape:'field'},
  {key:'applicant',name:'مقدّم الطلب',def:'مقدّم الطلب',shape:'person'},
  {key:'reviewer',name:'المراجع',def:'المراجع',shape:'star'}
];
const ids=id=>document.getElementById(id);
const dataKey='aicode:studio:v1';
const state=new Map();
let storageHealthy=true;
const iconShapes={
  screen:'M4 5h16v13H4z M4 8h16',
  field:'M4 8h16v8H4z M8 10v4',
  person:'M12 12a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M6 19a6 6 0 0 1 12 0',
  star:'M12 4l2.4 4.9 5.4.8-3.9 3.8.9 5.4-4.8-2.5-4.8 2.5.9-5.4-3.9-3.8 5.4-.8z'
};
const node=(tag,text='',klass='')=>{
  const el=document.createElement(tag);
  el.textContent=text;
  if(klass)el.className=klass;
  return el;
};
const svg=(shape)=>{
  const ns='http://www.w3.org/2000/svg';
  const el=document.createElementNS(ns,'svg');
  el.setAttribute('viewBox','0 0 24 24');
  el.setAttribute('aria-hidden','true');
  const path=document.createElementNS(ns,'path');
  path.setAttribute('d',iconShapes[shape]);
  el.append(path);
  return el;
};
function validLabel(value){
  return typeof value==='string' && [...value].length<=80 &&
    value.length>0 && [...value].some(c=>!(/\s/u).test(c)) &&
    ![...value].some(c=>{const n=c.codePointAt(0);return n<32 || (n>=127&&n<160) || (n>=55296&&n<=57343);});
}
function draftRead(){
  try{
    const raw=localStorage.getItem(dataKey);
    if(raw===null)return;
    if(raw.length>2200)throw new Error('limit');
    const doc=JSON.parse(raw);
    if(!doc || doc.version!==1 || !Array.isArray(doc.blocks) || doc.blocks.length>4)throw new Error('shape');
    const entries=new Map();
    for(const pair of doc.blocks){
      if(!Array.isArray(pair)||pair.length!==2||!specs.some(s=>s.key===pair[0])||entries.has(pair[0])||typeof pair[1]!=='string'||pair[1].length>160)throw new Error('invalid');
      entries.set(pair[0],pair[1]);
    }
    entries.forEach((v,k)=>state.set(k,v));
  }catch(_){storageHealthy=false;}
}
function persist(){
  if(storageHealthy){
    try{
      localStorage.setItem(dataKey,JSON.stringify({version:1,blocks:[...state]}));
    }catch(_){storageHealthy=false;}
  }
  ids('store').textContent=storageHealthy?'المسودة محفوظة بهالمتصفح.':'الحفظ المحلي غير متاح. تعديلاتك بهالجلسة فقط.';
}
function source(){
  if(!specs.every(s=>state.has(s.key) && validLabel(state.get(s.key))))return '';
  const q=k=>JSON.stringify(state.get(k));
  return 'service '+q('title')+' {\n  field '+q('field')+';\n  applicant '+q('applicant')+';\n  reviewer '+q('reviewer')+';\n}\n';
}
function update(){
  const out=source();
  ids('source').textContent=out||'// أضف البطاقات الأربع واملأ التسميات لتوليد المصدر.';
  ids('download').disabled=!out;
  ids('amount').textContent=state.size+' / 4';
  ids('empty').hidden=state.size>0;
  ids('preview-title').textContent=(state.get('title')||'عنوان الشاشة').slice(0,160);
  ids('preview-field').textContent=(state.get('field')||'عنوان الحقل').slice(0,160);
  ids('preview-roles').textContent=(state.get('applicant')||'مقدّم الطلب')+' · '+(state.get('reviewer')||'المراجع');
  for(const s of specs){
    const b=ids('palette-'+s.key);
    if(b)b.disabled=state.has(s.key);
    const i=ids('label-'+s.key);
    if(i)i.setAttribute('aria-invalid',String(!validLabel(i.value)));
  }
}
function render(){
  ids('cards').replaceChildren();
  for(const s of specs){
    if(!state.has(s.key))continue;
    const box=node('article','','card');
    const top=node('div','','card-head'); top.append(svg(s.shape),node('strong',s.name));
    const remove=node('button','إزالة','remove');
    remove.type='button';remove.setAttribute('aria-label','إزالة بطاقة '+s.name);
    remove.onclick=()=>{state.delete(s.key);render();persist();ids('palette-'+s.key).focus()};
    top.append(remove);
    const label=node('label','تسمية '+s.name);
    const input=node('input');input.id='label-'+s.key;input.type='text';input.maxLength=160;input.value=state.get(s.key);
    label.htmlFor=input.id;
    input.addEventListener('input',()=>{state.set(s.key,input.value);update();persist()});
    box.append(top,label,input);ids('cards').append(box);
  }
  update();
}
function add(key, focus){
  const spec=specs.find(s=>s.key===key);
  if(!spec||state.has(key))return;
  state.set(key,spec.def);
  render();persist();
  if(focus)ids('label-'+key).focus();
}
function setup(){
  draftRead();
  for(const s of specs){
    const b=node('button','','palette'); b.id='palette-'+s.key;b.type='button';b.draggable=true;
    b.append(svg(s.shape),node('span','أضف '+s.name));
    b.onclick=()=>add(s.key,true);
    b.addEventListener('dragstart',e=>{
      if(state.has(s.key)){e.preventDefault();return;}
      e.dataTransfer.effectAllowed='copy';
      e.dataTransfer.setData('text/x-aicode-block',s.key);
    });
    ids('palette').append(b);
  }
  const drop=ids('drop');
  drop.addEventListener('dragover',e=>{
    if(!Array.from(e.dataTransfer.types).includes('text/x-aicode-block'))return;
    e.preventDefault();e.dataTransfer.dropEffect='copy';drop.classList.add('over');
  });
  drop.addEventListener('dragleave',e=>{if(!drop.contains(e.relatedTarget))drop.classList.remove('over')});
  drop.addEventListener('drop',e=>{
    e.preventDefault();drop.classList.remove('over');
    add(e.dataTransfer.getData('text/x-aicode-block'),true);
  });
  ids('example').addEventListener('click',()=>{
    for(const s of specs)if(!state.has(s.key))state.set(s.key,s.def);
    render();persist();ids('label-title').focus();
  });
  ids('download').addEventListener('click',()=>{
    const out=source();if(!out)return;
    const address=URL.createObjectURL(new Blob([out],{type:'text/plain;charset=utf-8'}));
    const a=node('a');a.href=address;a.download='service.aic';document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(address),500);
  });
  render();
  ids('store').textContent=storageHealthy?'التعديلات بتنحفظ محلياً بهالمتصفح.':'مسودة سابقة غير قابلة للقراءة. ما رح نستبدلها تلقائياً.';
}
setup();
