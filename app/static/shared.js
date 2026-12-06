// Barra de navegação comum: lista os módulos a partir de /api/modules
(function(){
  const cur=location.pathname.split('/')[1]||'';
  const nav=document.createElement('nav');nav.className='topnav';nav.setAttribute('aria-label','Módulos');
  const inn=document.createElement('div');inn.className='in';nav.appendChild(inn);
  const link=(href,txt,on,cls)=>{const a=document.createElement('a');a.href=href;a.textContent=txt;if(cls)a.className=cls;if(on)a.setAttribute('aria-current','page');inn.appendChild(a)};
  link('/','RS3 Utilitários',cur==='','brand');
  document.body.prepend(nav);
  fetch('/api/modules').then(r=>r.json()).then(ms=>{
    ms.sort((a,b)=>a.ordem-b.ordem||a.nome.localeCompare(b.nome));
    for(const m of ms)link('/'+m.id+'/',m.nome,m.id===cur);
  }).catch(()=>{});
})();
