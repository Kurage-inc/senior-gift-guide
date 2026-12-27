/* 確認表の共通部品（2026-12-27〜）。設定は _data/checklists/<名前>.json、表の HTML は build.py が作る。
   回答はこの端末の localStorage だけに置く。GA4 には回数のイベントだけ送り、回答の中身は送らない。
   条件の書き方: {"q2":["yes"]} … q2 が yes／{"q5":["hp","opt"]} … どれかが選ばれている／""＝未回答／"!x"＝x ではない
   "any":[{…},{…}] … どれか1つを満たせばよい（"if" と併用すると両方）
   "go":["商品ID","#見出しid"] … 方向の下に商品（build.py が名前と URL に変換して cfg.goods に入れる）やページ内の見出しへのリンクを出す。
   まとめの文（コピー・LINE）には商品名だけを入れ、広告リンクは入れない。 */
(function(){
  function init(sec){
    var cfg=JSON.parse(sec.querySelector("script[type='application/json']").textContent);
    var f=sec.querySelector("form"), KEY="sgg_check_"+cfg.name, sent={};
    function ev(n,once){ if(once&&sent[n]) return; sent[n]=1; if(window.gtag) gtag("event",n,{checklist:cfg.name}); }
    function read(){ var a={}; cfg.questions.forEach(function(q){
      if(q.type==="text") a[q.id]=(f.elements[q.id].value||"").trim();
      else if(q.type==="check") a[q.id]=[].slice.call(f.querySelectorAll("input[name="+q.id+"]:checked")).map(function(x){return x.value;});
      else { var x=f.querySelector("input[name="+q.id+"]:checked"); a[q.id]=x?x.value:""; } }); return a; }
    function write(a){ cfg.questions.forEach(function(q){ var v=a[q.id]; if(v===undefined) return;
      if(q.type==="text"){ f.elements[q.id].value=v; return; }
      [].slice.call(f.querySelectorAll("input[name="+q.id+"]")).forEach(function(x){ x.checked=Array.isArray(v)?v.indexOf(x.value)>=0:v===x.value; }); }); }
    function hit(a,cond){ return Object.keys(cond).every(function(k){ var want=cond[k], v=a[k];
      var vals=Array.isArray(v)?(v.length?v:[""]):[v||""];
      var neg=want.filter(function(w){return w.charAt(0)==="!";}).map(function(w){return w.slice(1);}), pos=want.filter(function(w){return w.charAt(0)!=="!";});
      if(neg.length&&vals.some(function(x){return neg.indexOf(x)>=0;})) return false;
      return !pos.length||vals.some(function(x){return pos.indexOf(x)>=0;}); }); }
    function ok(a,r){ return hit(a,r["if"]||{})&&(!r.any||r.any.some(function(c){return hit(a,c);})); }
    function plan(a){ var dr=cfg.directions.filter(function(r){return ok(a,r);}), d=dr.map(function(r){return r.text;});
      var t=cfg.todo.filter(function(r){return ok(a,r);}).map(function(r){return r.text;});
      var uq=function(x,i,arr){return arr.indexOf(x)===i;}; d=d.filter(uq); t=t.filter(uq);
      var need=cfg.questions.filter(function(q){return q.type!=="text";});
      if(!d.length&&need.every(function(q){var v=a[q.id];return Array.isArray(v)?v.length:v;})) d.push(cfg.empty_direction);
      var go={}; dr.forEach(function(r){ go[r.text]=r.go||[]; });
      return {d:d,t:t,go:go}; }
    function gname(g){ var x=(cfg.goods||{})[g]; return x?x.name:""; }
    function label(q,v){ if(q.type==="text") return v; var m={}; q.options.forEach(function(o){m[o[0]]=o[1];});
      return Array.isArray(v)?v.map(function(x){return m[x];}).join("・"):(m[v]||""); }
    function text(a,p){ var s="【"+cfg.title+"】"+new Date().toLocaleDateString("ja-JP")+"\n";
      cfg.questions.forEach(function(q){ s+="・"+q.short+"："+(label(q,a[q.id])||"未回答")+"\n"; });
      s+="\n▼考えられる方向\n"+(p.d.length?p.d.map(function(x){ var n=(p.go[x]||[]).map(gname).filter(Boolean);
        return "・"+x+(n.length?"（候補："+n.join("／")+"）":""); }).join("\n"):"・（まだ答えが足りません）");
      s+="\n\n▼まだ確かめていないこと\n"+(p.t.length?p.t.map(function(x){return "・"+x;}).join("\n"):"・なし");
      return s+"\n\n"+location.origin+location.pathname; }
    function li(ul,arr,empty){ ul.innerHTML=""; (arr.length?arr:[empty]).forEach(function(x){var e=document.createElement("li");e.textContent=x;ul.appendChild(e);}); }
    function update(save){ var a=read(), p=plan(a);
      li(sec.querySelector(".tvc-dir"),p.d,"上の質問に答えると、ここにまとまります。");
      [].slice.call(sec.querySelectorAll(".tvc-dir li")).forEach(function(el){ (p.go[el.textContent]||[]).forEach(function(g){
        var a2=document.createElement("a"), x=(cfg.goods||{})[g];
        if(g.charAt(0)==="#"){ a2.href=g; a2.textContent="→ このページの説明を読む"; }
        else if(x){ a2.href=x.url; a2.textContent="→ "+x.name+"を見る"+(x.pr?"（PR）":""); a2.rel="nofollow sponsored noopener"; a2.target="_blank"; }
        else return;
        a2.className="tvc-go"; a2.addEventListener("click",function(){ if(window.gtag) gtag("event","checklist_go",{checklist:cfg.name,item:g}); });
        el.appendChild(a2); }); });
      li(sec.querySelector(".tvc-todo"),p.t,"ありません。この内容で候補を比べられます。");
      if(save){ try{localStorage.setItem(KEY,JSON.stringify(a));}catch(e){} ev("checklist_start",1);
        if(cfg.questions.every(function(q){var v=a[q.id];return q.type==="text"||(Array.isArray(v)?v.length:v);})) ev("checklist_complete",1); }
      return {a:a,p:p}; }
    function msg(s){ var m=sec.querySelector(".tvc-msg"); m.textContent=s; setTimeout(function(){m.textContent="";},4000); }
    try{ var sv=JSON.parse(localStorage.getItem(KEY)||"null"); if(sv) write(sv); }catch(e){}
    update(false);
    f.addEventListener("change",function(){update(true);});
    f.addEventListener("input",function(e){ if(e.target.type==="text") update(true); });
    sec.querySelector(".tvc-btns").addEventListener("click",function(e){
      var b=e.target.closest("button"); if(!b) return; var r=update(false), s=text(r.a,r.p), act=b.getAttribute("data-act");
      if(act==="copy"){ ev("checklist_copy"); (navigator.clipboard?navigator.clipboard.writeText(s):Promise.reject()).then(function(){msg("コピーしました。メールやメモに貼り付けられます。");},function(){window.prompt("この文をコピーしてください",s);}); }
      if(act==="line"){ ev("checklist_line"); window.open("https://line.me/R/share?text="+encodeURIComponent(s),"_blank","noopener"); }
      if(act==="print"){ ev("checklist_print"); sec.classList.add("tvc-printing"); document.body.classList.add("print-tvc"); window.print();
        setTimeout(function(){document.body.classList.remove("print-tvc");sec.classList.remove("tvc-printing");},500); }
      if(act==="reset"&&confirm("回答を消して、最初からやり直しますか？")){ f.reset(); try{localStorage.removeItem(KEY);}catch(e){} update(false); }
    });
  }
  [].slice.call(document.querySelectorAll("section.tvc[data-checklist]")).forEach(init);
})();
