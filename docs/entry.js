// 엔벨로프·반토막 타점 공통 규칙 (스크리너 index.html · 차트 모아보기 charts.html 이 같이 씀)
// 자료: data/entry.json ← screener/entry_watch.py · 역사적 신고가 뒤 첫 이탈만 · 주문 연결 없음
const EN={
  LINES:[['e206','20-6','20일선 -6%','#12a150'],['e1010','10-10','10일선 -10%','#1f6fe0'],['e2020','20-20','20일선 -20%','#d6271c'],['m50','반토막 -50%','고점 -50%','#e64980'],['m55','반토막 -55%','고점 -55%','#7048e8']],
  KEYS:[['A','1년 상승률',2],['B','시가총액',3],['C','거래대금',4]],   // 숫자 = th 항목 [테마, 종목수, 상승률 등수, 시총 등수, 거래대금 등수] 의 자리
  S:{line:'e206',keys:'A',old:false,tf:'d',wl:'w1010'},   // tf = 엔벨 탭의 일봉(d)·주봉(w), wl = 주봉 선
  WLINES:[['w1010','10-10','10주선 -10%'],['w2020','20-20','20주선 -20%']],
  load(){ try{ Object.assign(this.S,JSON.parse(localStorage.getItem('entryS')||'{}')); }catch(e){}
    if(!this.LINES.some(l=>l[0]===this.S.line)) this.S.line='e206'; return this.S; },
  save(){ try{ localStorage.setItem('entryS',JSON.stringify(this.S)); }catch(e){} },
  toggle(k){ const a=new Set(this.S.keys); a.has(k)?a.delete(k):a.add(k); this.S.keys=this.KEYS.map(x=>x[0]).filter(x=>a.has(x)).join(''); this.save(); },
  half:k=>k==='m50'||k==='m55',
  // 켠 기준이 '같은 테마 안에서' 모두 1~3등인 테마들
  lead(r){ const at=this.KEYS.filter(k=>this.S.keys.includes(k[0])).map(k=>k[2]);
    return at.length?(r.th||[]).filter(t=>at.every(i=>t[i])):[]; },
  leadTxt(t){ return t[0]+' '+this.KEYS.filter(k=>this.S.keys.includes(k[0])&&t[k[2]]).map(k=>(this.S.keys.length>1?k[1].replace('1년 ','')+' ':'')+t[k[2]]+'등').join('·'); },
  state(r,k,c){ const x=(r.ln||{})[k]; if(!x) return null;
    if(x.st==='near') return x.dist<=(c.near??0.05)?'near':null;
    return this.S.old||x.ago<=(c.broke_days??20)?'broke':null; },
  // 네 칸: 대장주 근접 · 대장주 이탈 · 나머지 근접 · 나머지 이탈 (각각 시가총액 큰 순)
  split(rows,k,c){ const o={ln:[],lb:[],rn:[],rb:[]};
    for(const r of rows){ const s=this.state(r,k,c); if(s) o[(this.lead(r).length?'l':'r')+(s==='near'?'n':'b')].push(r); }
    for(const a of Object.values(o)) a.sort((x,y)=>(y.cap||0)-(x.cap||0)); return o; },
  count(rows,k,c){ let n=0,b=0; for(const r of rows){ const s=this.state(r,k,c); if(s==='near') n++; else if(s) b++; } return [n,b]; },
  blocks(o){ return this.S.keys?[['ln','대장주 1~3등 · 근접'],['lb','대장주 1~3등 · 이탈'],['rn','나머지 · 근접'],['rb','나머지 · 이탈']].map(([k,t])=>[k,t,o[k]]):[['rn','근접',o.rn],['rb','이탈',o.rb]]; },
  // 단추 줄 (data-enl 선 · data-enk 대장주 기준 · data-eno 오래된 이탈)
  // kind: 'en' 엔벨만 · 'hf' 반토막만 · 없으면 전부
  of(kind){ return this.LINES.filter(l=>!kind||this.half(l[0])===(kind==='hf')); },
  pick(kind){ const a=this.of(kind); if(!a.some(l=>l[0]===this.S.line)) this.S.line=a.some(l=>l[0]===this.S['l_'+kind])?this.S['l_'+kind]:a[0][0]; this.S['l_'+kind]=this.S.line; this.save(); },
  bar(rows,c,btn,kind){ return this.of(kind).map(([k,t])=>{ const [n,b]=this.count(rows,k,c); return btn(`data-enl="${k}"`,this.S.line===k,`${t} <span style="opacity:.75;font-size:11px">근접 ${n} · 이탈 ${b}</span>`); }).join(''); },
  keyBar(btn){ return this.KEYS.map(([k,t])=>btn(`data-enk="${k}"`,this.S.keys.includes(k),`${this.S.keys.includes(k)?'✓ ':''}${t}`)).join(''); },
  bind(root,redraw){ root.querySelectorAll('[data-enl]').forEach(b=>b.onclick=()=>{ this.S.line=b.dataset.enl; this.save(); redraw(); });
    root.querySelectorAll('[data-enk]').forEach(b=>b.onclick=()=>{ this.toggle(b.dataset.enk); redraw(); });
    root.querySelectorAll('[data-eno]').forEach(b=>b.onclick=()=>{ this.S.old=!this.S.old; this.save(); redraw(); }); },
};
EN.load();
