"""Bounded regression of original/fixed static demo through local HTTP in Chromium.
Derived from the existing browser-smoke.py. Full photo-rich concept; no external actions. Image fetch is separately verified in public browser."""
import functools, html, http.server, re, shutil, subprocess, tempfile, threading, json, sys
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
ROOT=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent.parent/'full-demo'
SEED='<script>localStorage.setItem("riva-full-demo-lang",JSON.stringify("tr"));localStorage.setItem("riva-full-demo-cart",JSON.stringify({"breakfast-0":2,"breakfast-1":1,"bad-id":1,"pizza-0":100}));localStorage.setItem("riva-full-demo-favorites",JSON.stringify(["not-found"]))</script>'
CHECK=r'''<pre id="qa-result">PENDING</pre><script type="module">
const out=[]; const test=(name,ok,detail='')=>out.push({name,ok:!!ok,detail}); const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const change=(v)=>{$('#language').value=v;$('#language').dispatchEvent(new Event('change',{bubbles:true}))};
const search=v=>{$('#search').value=v;$('#search').dispatchEvent(new Event('input',{bubbles:true}))};
const count=()=>Number($('#result-count').textContent.split(' ')[0]);
const clickSel=s=>{$(s).focus();$(s).click()};
const parsePrice=s=>+s.replace(/\D/g,''); // catalog prices are integers
try {
  test('catalog 176 entries, 16 categories',window.RIVA_MENU.length===16&&window.RIVA_MENU.flatMap(g=>g.items).length===176);
  test('invalid/unpriced persisted cart excluded', $('#cart-count').textContent==='1'&&JSON.parse(localStorage.getItem('riva-full-demo-cart'))['breakfast-0']===undefined, $('#cart-count').textContent);
  test('pagination initially 12 rows, count 176',$$('.menu-item').length===12&&count()===176);
  clickSel('#more');test('show more 24 rows',$$('.menu-item').length===24);
  clickSel('[data-category="pizza"]');test('category exact count 7',count()===7&&$$('.menu-item').length===7);
  test('category rerender preserves keyboard focus',document.activeElement?.dataset.category==='pizza',document.activeElement?.outerHTML?.slice(0,100));
  clickSel('[data-category="all"]');change('ru');search('ПИЦЦА');test('Russian case-insensitive search',count()>0&&$$('.item-name').some(e=>e.textContent.toLowerCase().includes('пицц')));
  search('zz-no-match-zz');test('empty search state',count()===0&&!$('#empty').hidden&&$('#more').hidden);
  search('');test('clear returns full count',count()===176);
  test('RU localized controls and language',document.documentElement.lang==='ru'&&$('#language').getAttribute('aria-label')==='Язык'&&$('#categories').getAttribute('aria-label')==='Категории меню'&&$('.view-toggle').getAttribute('aria-label')==='Вид', [$('#language').getAttribute('aria-label'),$('#categories').getAttribute('aria-label'),$('.view-toggle').getAttribute('aria-label')].join('|'));
  clickSel('#list-view');test('list toggles and indicates state',$('#items').classList.contains('list')&&$('#list-view').getAttribute('aria-pressed')==='true');
  clickSel('#grid-view');test('grid toggles back',!$('#items').classList.contains('list'));
  clickSel('[data-favorite="breakfast-1"]');clickSel('#favorite-filter');test('favorite only one item',count()===1&&JSON.parse(localStorage.getItem('riva-full-demo-favorites')).includes('breakfast-1'));
  clickSel('[data-favorite="breakfast-1"]');test('removing saved item empties list',count()===0&&document.activeElement.id==='favorite-filter',document.activeElement?.id);
  clickSel('#favorite-filter');clickSel('[data-category="pizza"]');
  const p=window.RIVA_MENU.find(g=>g.id==='pizza').items.find(x=>x.price);
  const oldTotal=parsePrice($('#cart-total').textContent);
  clickSel('[data-add="'+p.id+'"]');test('add updates total exactly',parsePrice($('#cart-total').textContent)===oldTotal+p.price);
  clickSel('#open-cart');test('dialog opens, has accessible name',$('#cart-dialog').open&&$('#cart-dialog').getAttribute('aria-labelledby')==='cart-title'&&!!$('#cart-title'));
  clickSel('[data-qty="'+p.id+'"][data-change="1"]');test('quantity increments exactly',parsePrice($('#cart-total').textContent)===oldTotal+2*p.price);
  $('#copy-status').textContent='stale';
  clickSel('[data-qty="'+p.id+'"][data-change="-1"]');test('copy feedback reset on cart change',$('#copy-status').textContent==='', $('#copy-status').textContent);
  clickSel('[data-qty="'+p.id+'"][data-change="-1"]');test('quantity removes and total restored',parsePrice($('#cart-total').textContent)===oldTotal&&!$('[data-qty="'+p.id+'"]'));
  clickSel('#close-cart');test('dialog closes',!$('#cart-dialog').open);
  change('en');test('English switch',document.documentElement.lang==='en'&&$('#list-view').textContent==='List');
  change('tr');test('Turkish switch',document.documentElement.lang==='tr'&&$('#list-view').textContent==='Liste');
  const noPrice=window.RIVA_MENU.flatMap(g=>g.items).filter(x=>!x.price);clickSel('[data-category="'+noPrice[0].category+'"]');
  test('no-price product cannot add',!$('[data-add="'+noPrice[0].id+'"]'));
  if($('#quick-choice')){
    search('invalid-no-dish');clickSel('#favorite-filter');clickSel('[data-quick-category="pizza"]');
    test('quick choice resets search and favorites',count()===7&&$('#search').value===''&&$('#favorite-filter').getAttribute('aria-pressed')==='false');
    test('quick choice restores result focus',document.activeElement.id==='result-count');
  } else test('quick choice present',false,'original lacks feature');
  test('no-order/no-payment disclaimer', $('[data-i18n="cartNote"]').textContent.includes('sipariş gönderilmez')&&$('.concept-strip').textContent.includes('RESMÎ SİTE DEĞİLDİR'));
  test('horizontal reflow',document.documentElement.scrollWidth<=window.innerWidth+1,document.documentElement.scrollWidth+'/'+window.innerWidth);
  const norm=s=>{const m=s.match(/\d+(?:\.\d+)?/g);return m?.slice(0,3).map(Number)};
  const luma=x=>x.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
  const cta=$('.button.primary'), css=getComputedStyle(cta), fg=norm(css.color),bg=norm(css.backgroundColor);const cr=(Math.max(luma(fg),luma(bg))+.05)/(Math.min(luma(fg),luma(bg))+.05);
  test('primary CTA contrast >=4.5:1',cr>=4.5,cr.toFixed(2));
} catch(e){test('unexpected error',false,String(e))}
$('#qa-result').textContent=JSON.stringify(out);document.title=out.every(x=>x.ok)?'PASS':'FAIL';parent.postMessage({source:'riva-demo-regression',results:out},location.origin);
</script>'''
class Handler(http.server.SimpleHTTPRequestHandler):
 def do_GET(self):
  p=urlsplit(self.path)
  if p.path=='/qa-harness':
   w=parse_qs(p.query).get('width',['390'])[0]
   if w not in ('320','390','1280'):self.send_error(400);return
   markup='<!doctype html><meta charset="utf-8"><title>PENDING</title><style>body{margin:0}iframe{border:0;display:block}</style><pre id="qa-result">PENDING</pre><script>addEventListener("message",e=>{if(e.origin===location.origin&&e.data?.source==="riva-demo-regression"){document.querySelector("#qa-result").textContent=JSON.stringify(e.data.results);document.title="DONE"}})</script><iframe src="/qa-site" title="Riva Bella demo" style="width:'+w+'px;height:850px"></iframe>'
  elif p.path=='/qa-site':
   markup=(ROOT/'index.html').read_text(encoding='utf-8').replace('</body>',SEED+CHECK+'</body>')
  else:super().do_GET();return
  data=markup.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def log_message(self,*a):pass
chrome=next((shutil.which(x) for x in ('google-chrome','google-chrome-stable','chromium','chromium-browser') if shutil.which(x)),None)
assert chrome,'Chromium not found'
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)));threading.Thread(target=server.serve_forever,daemon=True).start()
all_ok=True
try:
 for width in (320,390,1280):
  with tempfile.TemporaryDirectory(prefix='riva-regression-') as profile:
   cmd=[chrome,'--headless=new','--disable-gpu','--no-sandbox','--disable-dev-shm-usage','--no-first-run','--disable-background-networking','--blink-settings=imagesEnabled=false',f'--user-data-dir={profile}','--window-size=1280,900','--virtual-time-budget=3000','--dump-dom',f'http://127.0.0.1:{server.server_port}/qa-harness?width={width}']
   p=subprocess.run(cmd,capture_output=True,timeout=45);s=p.stdout.decode(errors='replace');m=re.search(r'<pre id="qa-result">(.*?)</pre>',s,re.S);raw=html.unescape(m.group(1)) if m else 'PENDING'
   if raw=='PENDING':print('FAIL',width,'no test result',p.stderr.decode(errors='replace')[-1000:]);all_ok=False;continue
   rows=json.loads(raw); ok=sum(r['ok'] for r in rows);print(f'{width}px: {ok}/{len(rows)} passed'); print(json.dumps([r for r in rows if not r['ok']],ensure_ascii=False));print('contrast',next((r['detail'] for r in rows if r['name'].startswith('primary CTA')),'n/a'));all_ok &= ok==len(rows)
finally:server.shutdown()
if not all_ok: raise SystemExit(1)
