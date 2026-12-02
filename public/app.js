'use strict';
const $ = s => document.querySelector(s);
const form = $('#route-form');
let token = sessionStorage.getItem('flex-token') || '';
let routes = [], history = [], chart, timer;
let demoMode=false, demoRoutes=[], demoHistory=[];
const money = v => new Intl.NumberFormat('pt-BR',{style:'currency',currency:'BRL'}).format(Number(v));
const time = v => new Date(v).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo'});
const day = v => v.split('-').reverse().join('/');
function notify(message){ $('#status').textContent=message; $('#status').style.display='block'; clearTimeout(timer); timer=setTimeout(()=>$('#status').style.display='none',7000); }
async function api(path, options={}) {
 if(demoMode)return demoApi(path,options);
 const response = await fetch('/api/'+path,{...options,headers:{'Authorization':'Bearer '+token,'Content-Type':'application/json',...options.headers}});
 const data = await response.json();
 if(!response.ok) {
  if(response.status===401){sessionStorage.removeItem('flex-token'); $('#dashboard').hidden=true; $('#login').hidden=false;}
  throw new Error(data.error || 'Não foi possível concluir a operação.');
 }
 return data;
}
function element(tag, text, className){const node=document.createElement(tag); if(text!==undefined) node.textContent=text;if(className) node.className=className;return node;}
function latest(id){return history.filter(h=>String(h.rota_id)===String(id)).at(-1);}
function renderRoutes(){
 $('#total').textContent=routes.length;
 $('#active').textContent=routes.filter(r=>r.ativo).length;
 $('#deals').textContent=routes.filter(r=>{const h=latest(r.id);return h && Number(h.preco)<=Number(r.max_preco_alerta);}).length;
 $('#empty-routes').hidden=routes.length>0;
 $('#routes').replaceChildren();
 for(const route of routes){
  const row=element('article',undefined,'route');
  const name=element('div');name.append(element('h3',route.apelido),element('span',route.origem+' → '+route.destino,'pair'),document.createTextNode(' '),element('span',route.ativo?'Ativa':'Pausada','badge'+(route.ativo?'':' paused')));
  name.append(element('small',day(route.data_inicio)+' a '+day(route.data_fim),'dates'));
  const ceiling=element('div');ceiling.append(element('small','Seu teto de alerta'),element('div',money(route.max_preco_alerta),'price'));
  const quoteBox=element('div');const h=latest(route.id);quoteBox.append(element('small','Última cotação no filtro'),element('div',h?money(h.preco):'Aguardando busca','price'));if(h)quoteBox.append(element('small','Voo '+day(h.data_voo)),element('small',time(h.data_consulta)));
  const actions=element('div',undefined,'actions');
  for(const [label,action] of [['Consultar preço',()=>quote(route)],['Editar',()=>edit(route)],['Duplicar',()=>edit({...route,id:'',apelido:route.apelido+' (cópia)'})],[route.ativo?'Pausar':'Ativar',()=>toggle(route)],['Excluir',()=>remove(route)]]){
   const button=element('button',label,label==='Excluir'?'danger':'secondary');button.onclick=action;actions.append(button);
  }
  row.append(name,ceiling,quoteBox,actions);$('#routes').append(row);
 }
}
function renderChart(){
 if(chart)chart.destroy();
 $('#empty-chart').hidden=history.length>0;
 if(!window.Chart){notify('Não foi possível carregar o gráfico. Verifique sua conexão.');return;}
 const colors=['#00896f','#6476df','#ed9657','#bc67aa','#309abc','#c2a33e','#6d9c63'];
 const groups=new Map();
 history.forEach(h=>{if(!groups.has(h.rota_id))groups.set(h.rota_id,[]);groups.get(h.rota_id).push({x:new Date(h.data_consulta).getTime(),y:Number(h.preco),flight:h.data_voo});});
 const moments=history.map(h=>new Date(h.data_consulta).getTime());
 const first=moments.length?Math.min(...moments):undefined;
 const last=moments.length?Math.max(...moments):undefined;
 chart=new Chart($('#chart'),{type:'line',data:{datasets:[...groups].map(([id,data],i)=>{
  const r=routes.find(r=>String(r.id)===String(id));return {label:r?`${r.origem} → ${r.destino} · ${r.apelido}`:String(id),data,borderColor:colors[i%colors.length],backgroundColor:colors[i%colors.length],borderWidth:2,pointRadius:3,tension:.2};
 })},options:{animation:false,responsive:true,maintainAspectRatio:false,parsing:false,interaction:{mode:'nearest',intersect:false},plugins:{legend:{position:'bottom',labels:{usePointStyle:true,boxWidth:7,padding:20}},tooltip:{callbacks:{title:items=>time(items[0].parsed.x),label:ctx=>ctx.dataset.label+': '+money(ctx.parsed.y)+' · voo '+day(ctx.raw.flight)}}},scales:{x:{type:'linear',min:moments.length?(first===last?first-3600000:first):undefined,max:moments.length?(first===last?last+3600000:last):undefined,grid:{display:false},ticks:{maxTicksLimit:5,callback:value=>time(value)}},y:{ticks:{callback:v=>money(v)},grid:{color:'#edf2f3'}}}}});
}
async function loadHistory(){const data=await api('historico?dias='+$('#days').value+'&destino='+encodeURIComponent($('#destination').value));history=data.items;$('#chart-note').textContent='Horários de Brasília. Clique na legenda para comparar origens.'+(history.length===data.limite?' Limite de 10.000 pontos atingido; reduza o período.':'');renderRoutes();renderChart();}
async function load(){
 $('#refresh').disabled=true;
 try{
  if(!demoMode){
   const check=await api('configuracao',{method:'POST',body:JSON.stringify({acao:'verificar_banco'})});
   if(!check.ok){$('#login').hidden=true;$('#dashboard').hidden=false;$('#db-setup').hidden=false;return;}
   $('#db-setup').hidden=true;
  }
  routes=await api('rotas');
  const selection=$('#destination').value;
  $('#destination').replaceChildren(new Option('Todos',''));
  [...new Set(routes.map(r=>r.destino))].sort().forEach(d=>$('#destination').add(new Option(d,d)));
  $('#destination').value=[...$('#destination').options].some(o=>o.value===selection)?selection:'';
  await loadHistory();$('#login').hidden=true;$('#dashboard').hidden=false;chart?.resize();
 }catch(error){notify(error.message);}finally{$('#refresh').disabled=false;}
}
function edit(route={}){
 form.reset();$('#form-error').textContent='';
 for(const field of ['id','apelido','origem','destino','max_preco_alerta','data_inicio','data_fim'])form.elements[field].value=route[field]??'';
 form.elements.ativo.checked=route.ativo??true;
 $('#editor-title').textContent=route.id?'Editar rota':'Nova rota';$('#editor').showModal();
}
const pendingQuotes=new Set();
async function quote(route){
 if(demoMode){notify('A demonstração não consulta tarifas reais. Conecte a conta de preços primeiro.');return;}
 if(pendingQuotes.has(route.id))return;

 pendingQuotes.add(route.id);notify('Consultando o calendário de preços...');
 try{
  const result=await api('consulta',{method:'POST',body:JSON.stringify({rota_id:route.id})});
  await load();notify(result.encontrado?'Cotação salva: '+money(result.cotacao.preco)+' · voo '+day(result.cotacao.data_voo):'O provedor não retornou ofertas para esse intervalo.');
 }catch(error){notify(error.message);}finally{pendingQuotes.delete(route.id);}
}
async function toggle(route){try{await api('rotas',{method:'PUT',body:JSON.stringify({...route,ativo:!route.ativo})});await load();}catch(e){notify(e.message);}}
async function remove(route){if(!confirm(`Excluir “${route.apelido}” e todo o histórico desta rota?`))return;try{await api('rotas?id='+route.id,{method:'DELETE'});await load();}catch(e){notify(e.message);}}
form.onsubmit=async event=>{
 event.preventDefault();$('#save').disabled=true;$('#form-error').textContent='';
 const data=Object.fromEntries(new FormData(form));data.ativo=form.elements.ativo.checked;
 data.origem=data.origem.trim().toUpperCase();data.destino=data.destino.trim().toUpperCase();
 try{await api('rotas',{method:data.id?'PUT':'POST',body:JSON.stringify(data)});$('#editor').close();await load();notify(demoMode?'Rota salva apenas na demonstração.':'Rota salva. Ela será incluída na próxima execução do robô se estiver ativa.');}catch(e){$('#form-error').textContent=e.message;}finally{$('#save').disabled=false;}
};
for(const [field,list] of [['origem','origin-list'],['destino','destination-list']]){
 let debounce, sequence=0;
 form.elements[field].oninput=()=>{clearTimeout(debounce);const q=form.elements[field].value.trim();const current=++sequence;if(q.length<2)return;
  debounce=setTimeout(async()=>{try{const airports=await api('aeroportos?q='+encodeURIComponent(q));if(current!==sequence)return;$('#'+list).replaceChildren(...airports.map(a=>new Option(`${a.nome} · ${a.cidade}`,a.codigo)));}catch(e){notify(e.message+' Você também pode informar o código IATA diretamente.');}},500);
 };
}
$('#new-route').onclick=()=>edit();$('#close').onclick=()=>$('#editor').close();$('#refresh').onclick=load;
$('#destination').onchange=()=>loadHistory().catch(e=>notify(e.message));$('#days').onchange=$('#destination').onchange;
$('#login-form').onsubmit=e=>{e.preventDefault();token=$('#token').value.trim();sessionStorage.setItem('flex-token',token);$('#token').value='';load();};
$('#logout').onclick=()=>{demoMode=false;$('#demo-banner').hidden=true;token='';sessionStorage.removeItem('flex-token');$('#dashboard').hidden=true;$('#login').hidden=false;chart?.destroy();chart=null;routes=[];history=[];$('#routes').replaceChildren();configuration();};
function demoApi(path,options){
 const url=new URL(path,'https://demo.local/');
 if(url.pathname==='/aeroportos')return [];
 if(url.pathname==='/historico'){
  const dest=url.searchParams.get('destino');const cutoff=Date.now()-Number(url.searchParams.get('dias')||30)*86400000;
  return {items:demoHistory.filter(h=>(!dest||h.destino===dest)&&new Date(h.data_consulta).getTime()>=cutoff),limite:10000};
 }
 if(options.method==='DELETE'){
  const id=Number(url.searchParams.get('id'));demoRoutes=demoRoutes.filter(r=>r.id!==id);demoHistory=demoHistory.filter(h=>h.rota_id!==id);return {ok:true};
 }
 if(options.method==='POST'||options.method==='PUT'){
  const data=JSON.parse(options.body);
  if(!/^[A-Z]{3}$/.test(data.origem)||!/^[A-Z]{3}$/.test(data.destino)||data.origem===data.destino)throw new Error('Escolha códigos IATA distintos com três letras.');
  const interval=(new Date(data.data_fim)-new Date(data.data_inicio))/86400000;
  if(!Number.isFinite(interval)||interval<0||interval>30)throw new Error('Escolha um intervalo de até 31 dias.');
  if(!(Number(data.max_preco_alerta)>0))throw new Error('Informe um teto positivo.');
  if(options.method==='POST'){data.id=Math.max(0,...demoRoutes.map(r=>r.id))+1;demoRoutes.push(data);}
  else{data.id=Number(data.id);demoRoutes=demoRoutes.map(r=>r.id===data.id?data:r);}
  return data;
 }
 return structuredClone(demoRoutes);
}
$('#demo').onclick=()=>{
 demoMode=true;$('#setup').hidden=true;
 const future=days=>new Date(Date.now()+days*86400000).toISOString().slice(0,10);
 demoRoutes=[
  {id:1,apelido:'Férias Maceió · Goiânia',origem:'GYN',destino:'MCZ',max_preco_alerta:'950.00',ativo:true,data_inicio:future(30),data_fim:future(36)},
  {id:2,apelido:'Férias Maceió · Brasília',origem:'BSB',destino:'MCZ',max_preco_alerta:'950.00',ativo:true,data_inicio:future(30),data_fim:future(36)},
  {id:3,apelido:'Fim de semana em Salvador',origem:'GYN',destino:'SSA',max_preco_alerta:'700.00',ativo:false,data_inicio:future(45),data_fim:future(47)}
 ];
 demoHistory=[];
 demoRoutes.forEach((r,index)=>{for(let n=0;n<14;n++)demoHistory.push({rota_id:r.id,origem:r.origem,destino:r.destino,data_voo:r.data_inicio,preco:String(Math.round(1250-index*100-n*25+Math.sin(n*1.4+index)*65)),data_consulta:new Date(Date.now()-(13-n)*86400000).toISOString()});});
 demoHistory.sort((a,b)=>new Date(a.data_consulta)-new Date(b.data_consulta));
 $('#demo-banner').hidden=false;$('#db-setup').hidden=true;load();
};
async function configuration(){
 try{
  const response=await fetch('/api/configuracao');
  if(!response.ok)throw new Error('Configuração indisponível.');
  const config=await response.json();
  if(demoMode)return;
  $('#setup').hidden=config.painel&&config.banco_configurado&&config.tarifas_configuradas;
  $('#setup-summary').textContent='A busca gratuita já funciona sem conta de API. Para guardar rotas e histórico, conecte seu banco e defina o acesso administrativo.';
  const steps=[
   [config.painel,'Definir ADMIN_TOKEN na Vercel: será sua senha de acesso ao painel.'],
   [config.banco_configurado,'Definir DATABASE_URL na Vercel: conexão PostgreSQL para guardar rotas e histórico.'],

  ];
  $('#setup-items').replaceChildren(...steps.map(([ok,label])=>element('li',(ok?'✓ Configurado: ':'Pendente: ')+label)));
 }catch(error){$('#setup').hidden=false;$('#setup-summary').textContent='Não foi possível verificar a configuração. Tente atualizar a página.';}
}
$('#init-db').onclick=async()=>{
 $('#init-db').disabled=true;$('#db-error').textContent='';
 try{await api('configuracao',{method:'POST',body:JSON.stringify({acao:'preparar_banco'})});await load();notify('Banco preparado. Você já pode cadastrar rotas.');}
 catch(error){$('#db-error').textContent=error.message;}finally{$('#init-db').disabled=false;}
};
configuration();
if(token)load();

$('#search-date').value=new Date(Date.now()+30*86400000).toISOString().slice(0,10);
$('#search-date').min=new Date().toISOString().slice(0,10);
for(const [inputId,listId] of [['search-origin','search-origins'],['search-destination','search-destinations']]){
 let timer, sequence=0;
 $('#'+inputId).oninput=()=>{
  clearTimeout(timer);const q=$('#'+inputId).value.trim(),current=++sequence;if(q.length<2)return;
  timer=setTimeout(async()=>{try{const r=await fetch('/api/aeroportos?q='+encodeURIComponent(q));if(!r.ok)return;const data=await r.json();if(current!==sequence)return;$('#'+listId).replaceChildren(...data.map(a=>new Option(a.nome,a.codigo)));}catch{}},250);
 };
}
$('#search-form').onsubmit=async event=>{
 event.preventDefault();$('#search-submit').disabled=true;$('#search-submit').textContent='Buscando...';$('#search-results').replaceChildren();$('#search-message').textContent='Consultando preços na fonte gratuita. Aguarde...';
 const controller=new AbortController();const deadline=setTimeout(()=>controller.abort(),35000);
 try{
  const response=await fetch('/api/pesquisar',{method:'POST',headers:{'Content-Type':'application/json'},signal:controller.signal,body:JSON.stringify({origem:$('#search-origin').value.trim().toUpperCase(),destino:$('#search-destination').value.trim().toUpperCase(),data_voo:$('#search-date').value})});
  const result=await response.json();if(!response.ok)throw new Error(result.error||'Não foi possível consultar.');
  $('#search-message').textContent=result.ofertas.length?`${result.ofertas.length} opção(ões) retornada(s) · consulta ${time(result.consultado_em)}${result.cache?' · resultado em cache de até 5 minutos':''}`:'A fonte não retornou preços legíveis para esta data. Isso não garante ausência de voos.';
  const url=new URL(result.url_busca);if(url.protocol!=='https:'||url.hostname!=='www.google.com')throw new Error('Link de consulta inválido.');
  for(const offer of result.ofertas){
   const row=element('article',undefined,'offer-row');
   const details=element('div');
   const arrival=offer.chegada?` · chegada ${offer.chegada}${offer.data_chegada!==offer.data_voo?' em '+day(offer.data_chegada):''}`:'';
   const connections=offer.conexoes?`${offer.conexoes} conexão(ões)${offer.aeroportos_conexao?.length?' · '+offer.aeroportos_conexao.join(' → '):''}`:'Voo direto';
   details.append(element('b',offer.companhias),element('small',`${result.origem} → ${result.destino} · ${day(offer.data_voo)}`),element('small',`Saída ${offer.saida}${arrival}`),element('small',connections));
   row.append(details,element('strong',money(offer.preco)));const link=element('a','Abrir pesquisa no Google Voos ↗');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';row.append(link);$('#search-results').append(row);
  }
  if(!result.ofertas.length){const link=element('a','Abrir busca no Google Voos ↗');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';$('#search-results').append(link);}
 }catch(error){$('#search-message').textContent=error.name==='AbortError'?'A fonte demorou a responder. Tente novamente mais tarde.':error.message;}
 finally{clearTimeout(deadline);$('#search-submit').disabled=false;$('#search-submit').textContent='Buscar preços ↗';}
};
