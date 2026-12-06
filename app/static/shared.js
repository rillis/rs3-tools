// Barra de navegação comum: lista os módulos a partir de /api/modules.
// Em páginas com <body data-store="chave">, também exporta/importa a configuração salva no navegador.
// wikiLink(página, texto?): link para a página da wiki do RS3 (a busca da wiki resolve nomes aproximados).
window.wikiUrl=page=>'https://runescape.wiki/w/'+encodeURIComponent(String(page).replace(/ /g,'_'));
window.wikiLink=(page,text)=>{const e=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  return '<a class="wl" href="'+wikiUrl(page)+'" target="_blank" rel="noopener" title="Abrir na wiki">'+e(text==null?page:text)+'</a>'};
(function(){
  const cur=location.pathname.split('/')[1]||'';
  const nav=document.createElement('nav');nav.className='topnav';nav.setAttribute('aria-label','Módulos');
  const inn=document.createElement('div');inn.className='in';nav.appendChild(inn);
  const links=document.createElement('div');links.className='links';inn.appendChild(links);
  const link=(href,txt,on,cls)=>{const a=document.createElement('a');a.href=href;a.textContent=txt;if(cls)a.className=cls;if(on)a.setAttribute('aria-current','page');links.appendChild(a)};
  link('/','RS3 Utilitários',cur==='','brand');
  document.body.prepend(nav);
  fetch('/api/modules').then(r=>r.json()).then(ms=>{
    ms.sort((a,b)=>a.ordem-b.ordem||a.nome.localeCompare(b.nome));
    for(const m of ms)link('/'+m.id+'/',m.nome,m.id===cur);
  }).catch(()=>{});

  const key=document.body.dataset.store,req=document.body.dataset.storeReq;
  if(!key)return;
  const box=document.createElement('div');box.className='store';inn.appendChild(box);
  const btn=(txt,title,fn)=>{const b=document.createElement('button');b.type='button';b.textContent=txt;b.title=title;b.addEventListener('click',fn);box.appendChild(b);return b};
  const flash=(b,txt)=>{const old=b.dataset.txt||(b.dataset.txt=b.textContent);b.textContent=txt;setTimeout(()=>{b.textContent=old},2500)};
  btn('Exportar','Baixar a configuração deste módulo (fica salva só neste navegador)',()=>{
    const data=localStorage.getItem(key)||'{}';
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type:'application/json'}));
    a.download=(cur||'rs3')+'-'+new Date().toLocaleDateString('sv-SE')+'.json';document.body.appendChild(a);a.click();
    setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1000);
  });
  const file=document.createElement('input');file.type='file';file.accept='application/json,.json';file.hidden=true;box.appendChild(file);
  const imp=btn('Importar','Carregar uma configuração exportada (substitui a atual deste navegador)',()=>file.click());
  file.addEventListener('change',()=>{const f=file.files[0];file.value='';if(!f)return;
    if(f.size>2*1024*1024){flash(imp,'Arquivo grande demais');return}
    f.text().then(t=>{let d;try{d=JSON.parse(t)}catch(e){d=null}
      if(!d||typeof d!=='object'||Array.isArray(d)||(req&&!Array.isArray(d[req]))){flash(imp,'Arquivo inválido');return}
      if(!confirm('Substituir a configuração atual deste módulo pela do arquivo?'))return;
      localStorage.setItem(key,JSON.stringify(d));location.reload();
    });
  });
})();
