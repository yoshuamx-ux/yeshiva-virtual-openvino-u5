'use strict';
const $=id=>document.getElementById(id);
let tema=null;
const el=(tag,txt)=>{const x=document.createElement(tag);if(txt)x.textContent=txt;return x;};
async function api(path,op){const r=await fetch(path,op);if(!r.ok)throw Error('Servicio local no disponible');return r.json();}
function source(f) {
  const a=el('article');a.append(el('p',f.tipo+' · '+f.id),el('h3',f.titulo),el('p',f.resumen),el('p','Localizador: '+f.localizador));
  const u=new URL(f.url);if (u.protocol==='https:' && ['comunidad-noajida-breslev.blogspot.com','www.youtube.com'].includes(u.hostname)) {
    const link=el('a','Abrir fuente');link.href=u.href;link.target='_blank';link.rel='noopener noreferrer';a.append(link);
  } return a;
}
$('example').onclick=()=>{$('pregunta').value='¿Cómo puedo empezar a estudiar Emuná?';$('pregunta').focus();};
$('clear').onclick=()=>{tema=null;$('form').reset();$('respuesta').replaceChildren();$('pregunta').focus();};
$('form').onsubmit=async ev=>{
  ev.preventDefault();const b=$('respuesta');b.replaceChildren(el('p','Buscando en el catálogo…'));
  try {
    const r=await api('/api/consulta',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pregunta:$('pregunta').value,tema_previo:tema})});
    if(r.tema)tema=r.tema;
    const p=el('div');p.className='panel';p.append(el('h3',r.ruta?.titulo||'Orientación'),el('p',r.mensaje));
    if(r.ruta){p.append(el('p','Fuente de la orientación: '+r.fuente_base));p.append(el('p','Siguiente paso: '+r.ruta.practica));p.append(el('p','Recurso sugerido: '+r.recurso_sugerido));}
    if(r.estado==='revision'){const a=el('a','Ir a revisión');a.href='#revision';p.append(a);}
    const g=el('div');g.className='grid';g.append(...r.fuentes.map(source));b.replaceChildren(p,g);
  }catch(_){b.replaceChildren(el('p','No se pudo consultar el servicio local. Revisa que servidor.py siga abierto.'));}
};
$('ficha').onclick=()=>{
  const a=document.createElement('a');const blob=new Blob(['Ficha de consulta para el maestro\nTema general: \nDuda a revisar: \nFuentes consultadas: \nNo añadas datos personales innecesarios.\n'],{type:'text/plain;charset=utf-8'});
  a.href=URL.createObjectURL(blob);a.download='Ficha_de_revision.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
};
Promise.all([api('/api/catalogo'),api('/api/estado')]).then(([x,m])=>{
  $('modo').textContent='Demostración local · '+m.modo;
  $('fuentes').append(...x.fuentes.map(source));
  Object.values(x.rutas).forEach(r=>{
    const a=el('article');a.append(el('h3',r.titulo),el('p',r.orientacion),el('p','Práctica: '+r.practica));
    const btn=el('button','Consultar este tema');btn.onclick=()=>{location.hash='preguntar';$('pregunta').value='Quiero estudiar '+r.titulo;$('pregunta').focus();};a.append(btn);$('itinerarios').append(a);
  });
}).catch(()=>{$('modo').textContent='Servicio local no disponible';});
