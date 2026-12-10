const $=id=>document.getElementById(id);
const local=location.pathname.startsWith("/studio/") || location.pathname==="/studio";
let active=null, saved=null;
const show=(id,visible)=>{$(id).hidden=!visible};
function configure(){
 const op=$("op").value, discover=op==="discover";
 show("providerField",discover);show("queryField",discover||op==="retrieve");
 show("repoField",!discover);show("pathField",op==="github-file");
 show("splitFields",["hf-rows","retrieve","stream"].includes(op));
}
if(local){
 $("mode").textContent="Gateway cùng origin: REST API có xác thực; token không lưu trữ.";
 show("tokenField",true);
 if(location.hostname==="127.0.0.1"&&location.port==="8766")show("back",true);
}else{
 for(const opt of $("op").options)if(opt.value!=="discover")opt.disabled=true;
 show("local",true);
}
$("op").onchange=configure;configure();
async function publicSearch(q,provider,signal){
 const tasks=[];
 for(const kind of ["hf-dataset","hf-model","github"]){
  if(provider!=="all"&&provider!==kind)continue;
  let url;
  if(kind==="github"){url=new URL("https://api.github.com/search/repositories");url.searchParams.set("q",q);url.searchParams.set("per_page","5")}
  else{url=new URL("https://huggingface.co/api/"+(kind==="hf-dataset"?"datasets":"models"));url.searchParams.set("search",q);url.searchParams.set("limit","5")}
  tasks.push((async()=>{try{
   const r=await fetch(url,{signal,credentials:"omit",redirect:"error"});
   if(!r.ok)throw Error("HTTP "+r.status);
   const d=await r.json();
   const rows=(kind==="github"?d.items:d).slice(0,5).filter(x=>!x.private&&!x.gated);
   return {provider:kind,results:rows.map(x=>({id:x.full_name||x.id,description:x.description||null,source:kind==="github"?"https://github.com/"+x.full_name:"https://huggingface.co/"+(kind==="hf-dataset"?"datasets/":"")+x.id,untrusted_content:true}))};
  }catch(e){return {provider:kind,error:String(e.message)}}})());
 }
 return {mode:"public-metadata",providers:await Promise.all(tasks)};
}
function parameters(op){
 const dataset=$("repo").value.trim(),query=$("query").value.trim(),config=$("config").value,split=$("split").value,offset=Number($("offset").value);
 switch(op){
 case "discover":return {query,provider:$("provider").value,limit:5};
 case "github-file":return {repo:dataset,path:$("path").value};
 case "hf-splits":return {dataset};
 case "hf-rows":return {dataset,config,split,offset,limit:10};
 case "retrieve":return {dataset,config,split,query,limit:5};
 case "stream":return {dataset,config,split,offset,max_rows:40};
 }
}
async function consume(r){
 const reader=r.body.getReader(), decoder=new TextDecoder();let buf="",end=false;
 const frames=[];
 try{while(true){const {value,done}=await reader.read();buf+=decoder.decode(value,{stream:!done});
 const lines=buf.split("\n");buf=lines.pop();for(const line of lines){if(!line)continue;const frame=JSON.parse(line);frames.push(frame);$("out").textContent=JSON.stringify(frames,null,2);if(frame.type==="error")throw Error(frame.message);if(frame.type==="end")end=true}
 if(done)break}
 if(buf.trim()||!end)throw Error("Luồng không hoàn chỉnh");return frames;
 }finally{await reader.cancel().catch(()=>{});reader.releaseLock()}
}
$("search").onsubmit=async e=>{
 e.preventDefault();if(active)return;active=new AbortController();saved=null;
 $("save").disabled=true;$("run").disabled=true;$("stop").disabled=false;$("out").textContent="";$("status").textContent="Đang truy xuất...";
 const timer=setTimeout(()=>active?.abort(),90000);
 try{const op=$("op").value,p=parameters(op);
 if(!local)saved=await publicSearch(p.query,p.provider,active.signal);
 else{const token=$("token").value;if(token.length<32)throw Error("Nhập token Gateway hợp lệ");
 const r=await fetch("/v1/"+op,{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+token},body:JSON.stringify(p),signal:active.signal,redirect:"error"});
 if(!r.ok)throw Error("Gateway HTTP "+r.status);
 saved=op==="stream"?await consume(r):await r.json();}
 $("out").textContent=JSON.stringify(saved,null,2);$("save").disabled=false;
 $("status").textContent=saved?.providers?.some(x=>x.error)||saved?.errors?.length?"Kết quả có lỗi nguồn; xem chi tiết.":"Đã nhận phản hồi.";
 }catch(e){$("status").textContent=e.name==="AbortError"?"Đã dừng / hết thời gian.":"Lỗi: "+e.message}
 finally{clearTimeout(timer);active=null;$("run").disabled=false;$("stop").disabled=true}
};
$("stop").onclick=()=>active?.abort();
$("save").onclick=()=>{if(!saved)return;const u=URL.createObjectURL(new Blob([JSON.stringify(saved,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download="vistream-evidence.json";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
