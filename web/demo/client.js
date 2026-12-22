// Same UI contract as the FastAPI client. Files, questions and votes stay in the tab.
import { passages, tokenize } from "./bert.js";
import { rank, answer } from "./search.js";

const docs = new Map(), cache = new Map(), stats = [];
let inference, disabled=false, vocab;
const uuid = ()=>crypto.randomUUID();
export function setKey() {}

async function asset(name) {
  const response=await fetch("./browser/"+name+".json");
  if(!response.ok) throw Error("Could not load the "+name+" file. Please refresh.");
  return response.json();
}

async function model(texts,question,progress) {
  if(disabled)throw Error("Neural models unavailable");
  try {
    inference ??=new Worker(new URL("./inference.worker.js", import.meta.url),{type:"module"});
    return await new Promise((resolve,reject)=>{
      const id=uuid();
      let timer;
      const arm=()=>{
        clearTimeout(timer);
        timer=setTimeout(()=>reject(Error("Search timed out")),55000);
      };
      arm();
      inference.onerror=()=>{clearTimeout(timer);reject(Error("The search worker stopped."));};
      inference.onmessage=({data})=>{
        if(data.id!==id)return;
        if(data.progress){arm();progress?.(data.progress);return;}
        clearTimeout(timer);
        if(data.error)reject(Error("Could not load local models."));
        else resolve(data.result);
      };
      inference.postMessage({id, texts, question});
    });
  } catch (e) {
    disabled=true;
    inference?.terminate();
    cache.clear();
    throw e;
  }
}

function register(id, filename, pages, rows){
  const doc={id,filename,pages,chunks:rows.length};
  const hits=rows.map((p,i)=>({...p,document_id:id,id:id+"-"+i,filename}));
  docs.set(id,{doc,hits});
  cache.clear();
  return doc;
}

async function add(file,progress){
  if(!file||!file.name.toLowerCase().endsWith(".pdf")||file.size>10485760)
    throw Error("Select a PDF up to 10 MiB.");
  const buffer=await file.arrayBuffer();
  const hash=await crypto.subtle.digest("SHA-256",buffer);
  const id=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,"0")).join("");
  if(docs.has(id))return docs.get(id).doc;
  const {extract}=await import("./pdf.js");
  const pages=await extract(new Uint8Array(buffer));
  vocab??=await asset("vocab");
  const rows=passages(pages,vocab);
  if(!rows.length)throw Error("No readable text found. Try a searchable PDF.");
  if(rows.length>800)throw Error("Please split this file into smaller PDFs to run search on this device.");
  try {
    const vectors = await model(rows.map(p=>p.text),null,progress);
    rows.forEach((p,i)=>{p.vector=vectors[i];});
  } catch {
    // The text index remains usable without model support.
  }
  return register(id,file.name,pages.length,rows);
}

function metrics(){
  const n=stats.length;
  const ms=stats.map(r=>r.latency_ms);
  const p95=[...ms].sort((a,b)=>a-b)[Math.ceil(n*.95)-1]||0;
  const rated=stats.filter(r=>r.rating);
  const helpful=rated.filter(r=>r.rating===1).length;
  const alerts=[];
  if(p95>2000) alerts.push("The slowest queries took over two seconds. First use includes model loading.");
  if(rated.length>=5&&helpful/rated.length<.8)alerts.push("Fewer than 80% of rated answers were helpful.");
  return {queries:n, p95_ms:p95, latencies:ms.slice(-40), cache_rate:stats.filter(q=>q.cached).length/Math.max(1,n),
    abstentions:stats.filter(q=>q.abstained).length, fallbacks:stats.filter(q=>q.fallback).length,
    cost_per_query:0, helpful, ratings:rated.length, alerts, generator:null, documents:docs.size, disabled};
}

export async function api(path,method="GET",body,progress){
  if(path==="/metrics")return metrics();
  if(path==="/evaluation")return {...await asset("results"),default_size:64};
  if(path==="/documents"){
    if(method==="POST")return add(body.get("file"),progress);
    return Array.from(docs.values(),d=>d.doc);
  }
  if(path==="/samples"){
    const samples=await asset("samples");
    for(const s of samples){
      const id="sample-"+s.filename;
      if(!docs.has(id))register(id,s.filename,s.pages,s.passages);
    }
    return;
  }
  if(path.startsWith("/documents/")&&method==="DELETE"){
    docs.delete(path.slice("/documents/".length));
    cache.clear();
    return;
  }
  if(path==="/feedback"){
    const record=stats.find(s=>s.id===body.trace_id);
    if(!record)throw Error("That answer is outside the last 500 queries.");
    record.rating=body.rating;
    return;
  }
  throw Error("Unsupported operation.");
}

export async function ask({question,document_id,mode},onEvent){
  const start=performance.now();
  const key=JSON.stringify([question,document_id,mode]);
  const current=Array.from(docs.values()).filter(d=>!document_id||d.doc.id===document_id);
  const rows=current.flatMap(d=>d.hits);
  if(!rows.length)throw Error("Choose a PDF to search.");
  const progress=message=>onEvent("progress",{message});
  vocab??=await asset("vocab");
  let output=cache.get(key);
  const cached=!!output;
  if(!output){
    try {
      const [vector]=await model([question],null,progress);
      const order=rank(question,rows,vector,mode);
      onEvent("retrieved",{count:order.length});
      output=await answer(question,order,mode==="rerank"?texts=>model(texts,question,progress):null);
    } catch(e) {
      if(!disabled)throw e;
      output=await answer(question,rank(question,rows,null,mode),null,true);
    }
    if(cache.size>=100)cache.delete(cache.keys().next().value);
    cache.set(key,output);
  }
  const trace={
    id:uuid(),mode,cached,latency_ms:Math.round(performance.now()-start),cost_usd:0,
    strategy:disabled?"Text search":"Extractive",fallback:disabled,
    usage:{input:tokenize(question,vocab).length,output:tokenize(output.answer,vocab).length,unit:"tokens"}
  };
  stats.push({...trace,abstained:output.abstained});
  if(stats.length>500)stats.shift();
  return {...output,trace};
}
