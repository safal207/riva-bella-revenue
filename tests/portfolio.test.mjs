import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

function makeHarness(priceOverride, seed={}) {
  class Element {
    constructor(id='') { this.id=id; this.value=''; this.dataset={}; this.attrs={}; this.events={}; this.textContent=''; this.innerHTML=''; this.hidden=false; this.disabled=false; this.classList={toggle(){},add(){},remove(){}}; }
    addEventListener(name,fn){ this.events[name]=fn; }
    setAttribute(name,value){ this.attrs[name]=String(value); }
    querySelector(){ return null; }
    focus(){ this.focused=true; }
    scrollIntoView(options){ this.scrolled=options; }
    showModal(){ this.open=true; }
    close(){ this.open=false; }
    fire(name,target=this){ this.events[name]?.({target}); }
  }
  const els=new Map();
  const get=id=>{if(!els.has(id))els.set(id,new Element(id));return els.get(id)};
  const quick=['breakfast','pizza','fish','desserts','coffee'].map(id=>{
    const b=new Element();b.dataset.quickCategory=id; b.label=new Element();
    b.querySelector=s=>s==='[data-quick-label]'?b.label:null;
    b.closest=s=>s==='[data-quick-category]'?b:null;
    return b;
  });
  const labels=['language','navigationLabel','categoriesLabel','viewLabel'].map(key=>{const e=new Element();e.dataset.i18nLabel=key;return e});
  const translated=['helpChoose','chooseTitle','chooseHint','priceNotice'].map(key=>{const e=new Element();e.dataset.i18n=key;return e});
  const features=['breakfast-1','pasta-1','fish-5'].map(id=>{
    const button=new Element();button.dataset.id=id;
    const children=Object.fromEntries(['h3','.feature-original','.feature-image > img','.feature-price'].map(k=>[k,new Element()]));
    button.closest=()=>({querySelector:s=>children[s]});button.children=children;return button;
  });
  const document={documentElement:{},body:{},querySelector:s=>s.startsWith('#')?get(s.slice(1)):s.startsWith('[data-category=')?get(s):null,
    querySelectorAll:s=>s==='[data-quick-category]'?quick:s==='.feature-add'?features:s==='[data-i18n]'?translated:s==='[data-i18n-label]'?labels:[]};
  const storage=new Map(Object.entries(seed).map(([k,v])=>[k,JSON.stringify(v)]));
  const localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};
  const context={window:{matchMedia:()=>({matches:true})},document,navigator:{languages:['tr']},localStorage,Intl,Set,Map,JSON,Number,String,Object,Math,Array,console,setTimeout,clearTimeout};
  vm.createContext(context);
  for(const path of ['menu-data.js','menu-translations.js','menu-images.js'])vm.runInContext(fs.readFileSync('portfolio-demo/'+path,'utf8'),context,{filename:path});
  if(priceOverride!==undefined)context.window.RIVA_MENU[0].items[1].price=priceOverride;
  vm.runInContext(fs.readFileSync('portfolio-demo/app.js','utf8'),context,{filename:'app.js'});
  return {get,quick,translated,labels,features,context,storage};
}

test('quick category clears search and favorites, presents matching results, and moves focus',()=>{
  const h=makeHarness();h.get('search').value='not-a-dish';h.get('search').fire('input');
  h.get('favorite-filter').fire('click');assert.equal(h.get('favorite-filter').attrs['aria-pressed'],'true');
  const button=h.quick.find(b=>b.dataset.quickCategory==='pizza');h.get('quick-choice').fire('click',button);
  assert.equal(h.get('search').value,'');assert.equal(h.get('favorite-filter').attrs['aria-pressed'],'false');
  assert.equal(button.attrs['aria-pressed'],'true');assert.match(h.get('items').innerHTML,/Margarita Pizza/);
  assert.equal(h.get('result-count').focused,true);assert.equal(h.get('result-count').scrolled.behavior,'auto');
});

test('quick choices, date warning, and featured prices follow language and menu data',()=>{
  const h=makeHarness(999);assert.match(h.features[0].children['.feature-price'].textContent,/999/);
  for(const [language,expected,notice] of [['ru','Завтраки','ноября'],['en','Breakfast','November'],['tr','Kahvaltı','Kasım']]){
    h.get('language').value=language;h.get('language').fire('change');
    assert.equal(h.quick[0].label.textContent,expected);
    assert.ok(h.translated.find(e=>e.dataset.i18n==='priceNotice').textContent.includes(notice));
  }
});

test('unknown featured price is not shown as a purchasable item',()=>{
  const h=makeHarness(0);assert.equal(h.features[0].hidden,true);assert.equal(h.features[0].children['.feature-price'].textContent,'Fiyat kaydı yok');
});

test('persisted cart excludes unknown, missing-price and bad-quantity entries',()=>{
  const h=makeHarness(undefined,{'riva-portfolio-cart':{'breakfast-0':2,'breakfast-1':1,'made-up':3,'pizza-0':100}});
  assert.equal(h.get('cart-count').textContent,1);
  assert.deepEqual(JSON.parse(h.storage.get('riva-portfolio-cart')),{'breakfast-1':1});
  assert.match(h.get('cart-total').textContent,/450/);
  assert.doesNotMatch(h.get('cart-items').innerHTML,/data-qty="breakfast-0"/);
});

test('cart quantity and status remain correct when selection changes',()=>{
  const h=makeHarness(undefined,{'riva-portfolio-cart':{'breakfast-1':1}});
  h.get('copy-status').textContent='stale';
  const btn={dataset:{qty:'breakfast-1',change:'1'},closest(){return this}};
  h.get('cart-items').fire('click',btn);
  assert.equal(h.get('copy-status').textContent,'');
  assert.equal(JSON.parse(h.storage.get('riva-portfolio-cart'))['breakfast-1'],2);
  assert.match(h.get('cart-total').textContent,/900/);
  btn.dataset.change='-1';h.get('cart-items').fire('click',btn);h.get('cart-items').fire('click',btn);
  assert.deepEqual(JSON.parse(h.storage.get('riva-portfolio-cart')),{});
  assert.equal(h.get('copy-cart').disabled,true);
});

test('language switch updates accessibility labels and named dialog',()=>{
  const h=makeHarness();
  for(const [lang,expected,cat] of [['ru','Язык','Категории меню'],['en','Language','Menu categories'],['tr','Dil','Menü kategorileri']]){
    h.get('language').value=lang;h.get('language').fire('change');
    assert.equal(h.labels[0].attrs['aria-label'],expected);
    assert.equal(h.labels[2].attrs['aria-label'],cat);
  }
  assert.match(fs.readFileSync('portfolio-demo/index.html','utf8'), /id="cart-dialog"[^>]+aria-labelledby="cart-title"/);
  assert.match(fs.readFileSync('portfolio-demo/index.html','utf8'), /id="cart-title"/);
});

test('category keyboard focus survives rerender',()=>{
  const h=makeHarness();const b={dataset:{category:'pizza'},closest(){return this}};
  h.get('categories').fire('click',b);
  assert.equal(h.get('[data-category="pizza"]').focused,true);
});


test('public portfolio catalog preserved, every category uses original SVG art',()=>{
  const h=makeHarness();const {RIVA_MENU:m,RIVA_TRANSLATIONS:t,RIVA_IMAGES:i}=h.context.window;
  assert.equal(m.length,16);assert.equal(m.flatMap(g=>g.items).length,176);
  for(const g of m){assert.equal(t[g.id].length,g.items.length);assert.equal(i[g.id].length,g.items.length);assert.ok(fs.existsSync('portfolio-demo/assets/menu/'+g.id+'.svg'));}
  assert.equal(fs.readdirSync('portfolio-demo/assets/menu').length,16);
});

test('public portfolio is independent, isolated and has no actual contact, images or backend calls',()=>{
  const html=fs.readFileSync('portfolio-demo/index.html','utf8');const js=fs.readFileSync('portfolio-demo/app.js','utf8');const css=fs.readFileSync('portfolio-demo/style.css','utf8');
  assert.match(html,/PORTFOLYO KONSEPTİ/);assert.match(js,/PORTFOLIO CONCEPT · NOT THE OFFICIAL WEBSITE · NO ORDERS/);assert.match(js,/Historical prices are not current or verified/);
  assert.doesNotMatch(html+js+css,/https?:\/\/|tel:|riva-original|\.webp|\.jpg|\+90|Kemal Ak|0533|qrmn/i);
  assert.doesNotMatch(js,/\b(fetch|XMLHttpRequest|sendBeacon|WebSocket)\b/);
  assert.ok(fs.existsSync('portfolio-demo/assets/coast-concept.svg'));
});
