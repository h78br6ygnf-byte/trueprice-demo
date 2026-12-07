(function(){
const $=id=>document.getElementById(id);
let api="",adminKey="";
function setStatus(message){$("status").textContent=message}
function cleanBase(){return $("api").value.trim().replace(/\/$/,"")}
async function call(path,options={}){
 const response=await fetch(api+path,{...options,headers:{"Content-Type":"application/json","X-Admin-Key":adminKey,...(options.headers||{})}});
 const data=await response.json().catch(()=>({detail:"Risposta non valida dal server"}));
 if(!response.ok)throw new Error(data.detail||("HTTP "+response.status));
 return data;
}
function field(label,value,type="text"){
 const wrap=document.createElement("div");wrap.className="field";
 const l=document.createElement("label");l.textContent=label;
 const input=document.createElement("input");input.type=type;input.value=value||"";
 wrap.append(l,input);return {wrap,input};
}
async function load(){
 api=cleanBase();adminKey=$("key").value;
 if(!api.startsWith("https://")||!adminKey){setStatus("Inserisci URL HTTPS e chiave amministrativa.");return}
 setStatus("Caricamento…");$("merchants").replaceChildren();
 try{
  const result=await call("/api/v1/admin/merchants?status="+encodeURIComponent($("filter").value));
  setStatus(result.count+" negozi trovati.");
  if(!result.items.length){$("merchants").textContent="Nessun negozio in questa coda.";return}
  result.items.forEach(item=>renderMerchant(item));
 }catch(error){setStatus(error.message)}
}
function renderMerchant(item){
 const card=document.createElement("article");card.className="merchant";
 const head=document.createElement("div");head.className="merchant-head";
 const title=document.createElement("div");const h=document.createElement("h2");h.textContent=item.legal_name||item.website_domain||item.id;
 const meta=document.createElement("div");meta.className="muted";meta.textContent=(item.website_domain||"Dominio non indicato")+" · "+item.id;
 title.append(h,meta);const badge=document.createElement("span");badge.className="pill";badge.textContent=item.verification_status;
 head.append(title,badge);card.append(head);
 const grid=document.createElement("div");grid.className="grid";
 const legal=field("Ragione sociale",item.legal_name);
 const vat=field("Partita IVA",item.vat_number);
 const evidence=field("URL prova HTTPS (obbligatorio)","");
 const returns=field("URL condizioni di reso HTTPS","");
 const warranty=field("URL garanzia HTTPS","");
 const support=field("Contatto assistenza","");
 const reviewer=field("Revisore",$("reviewer").value);
 [legal,vat,evidence,returns,warranty,support,reviewer].forEach(x=>grid.append(x.wrap));
 card.append(grid);
 const confirmWrap=document.createElement("label");confirmWrap.className="check";
 const confirm=document.createElement("input");confirm.type="checkbox";
 const confirmText=document.createElement("span");confirmText.textContent="Confermo di aver controllato realmente identità legale, partita IVA, sito, condizioni di reso, garanzia e contatto assistenza. La sola compilazione del modulo non costituisce verifica.";
 confirmWrap.append(confirm,confirmText);card.append(confirmWrap);
 const actions=document.createElement("div");actions.className="actions";
 async function submit(decision){
  if(!api||!adminKey){setStatus("Ricollegati prima di inviare.");return}
  const payload={decision,reviewer:reviewer.input.value.trim(),legal_name:legal.input.value.trim(),vat_number:vat.input.value.trim()||null,evidence_urls:[evidence.input.value.trim()],return_policy_url:returns.input.value.trim()||null,warranty_policy_url:warranty.input.value.trim()||null,support_contact:support.input.value.trim()||null,manual_checks_confirmed:confirm.checked};
  if(!payload.reviewer||!payload.legal_name||!payload.evidence_urls[0]){setStatus("Compila revisore, ragione sociale e URL prova.");return}
  if(decision==="VERIFIED"&&!confirm.checked){setStatus("Per verificare devi confermare tutti i controlli manuali.");return}
  try{await call("/api/v1/admin/merchants/"+encodeURIComponent(item.id)+"/review",{method:"POST",body:JSON.stringify(payload)});setStatus("Revisione registrata: "+decision);await load()}catch(error){setStatus(error.message)}
 }
 const verify=document.createElement("button");verify.textContent="Verifica negozio";verify.addEventListener("click",()=>submit("VERIFIED"));
 const reject=document.createElement("button");reject.className="danger";reject.textContent="Respingi";reject.addEventListener("click",()=>submit("REJECTED"));
 const suspend=document.createElement("button");suspend.className="secondary";suspend.textContent="Sospendi";suspend.addEventListener("click",()=>submit("SUSPENDED"));
 actions.append(verify,reject,suspend);card.append(actions);$("merchants").append(card);
}
$("load").addEventListener("click",load);
$("filter").addEventListener("change",()=>{if(api&&adminKey)load()});
$("clear").addEventListener("click",()=>{$("key").value="";adminKey="";api="";$("merchants").replaceChildren();setStatus("Chiave cancellata dalla pagina.")});
})();
