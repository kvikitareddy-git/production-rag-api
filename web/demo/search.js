// Match the search modes and evidence thresholds in rag/search.py and rag/answer.py.
const stop=new Set("a an the what who are is was were how to i me my do does did can will could should for of on at from which be in or about tell please and with where when why would many much long there it by that this we our you your show give according document pdf say".split(" "));
const words=text=>text.toLowerCase().match(/[\p{L}\p{N}]+(?:[-_.][\p{L}\p{N}]+)*/gu)||[];
const keywords=text=>words(text).filter(t=>!stop.has(t));
const sentences=text=>text.split(/(?<=[.!?])\s+/).filter(s=>s.length>=5);
const dot=(a,b)=>a.reduce((sum,val,i)=>sum+val*b[i],0);
const overlap=(a,b)=>a.filter(t=>b.includes(t)).length;
const hasCodes=(codes,text)=>codes.every(code=>words(text).includes(code));

export function rank(question, passages, queryVector, mode) {
  const query=[...new Set(keywords(question))];
  const tokens=passages.map(p=>keywords(p.text));
  const mean = Math.max(1,tokens.reduce((s,t)=>s+t.length,0)/Math.max(passages.length,1));
  const idf=query.map(t=>{
    const df=tokens.filter(row=>row.includes(t)).length;
    return Math.log1p((passages.length-df+0.5)/(df+0.5));
  });
  const rows=passages.map(({vector,...p},i)=>{
    const terms=tokens[i];
    const unique=[...new Set(terms)];
    // When WASM is unavailable, compute cosine on binary word vectors.
    const cosine=queryVector && vector ? dot(queryVector,vector) :
      overlap(query,unique)/Math.sqrt(Math.max(1,query.length*unique.length));
    const hit={...p,cosine};
    if(mode!=="vector"){
      const norm=1.5*(.25+.75*terms.length/mean);
      hit.bm25 = query.reduce((s,t,n)=>{
        const count=terms.reduce((total,w)=>total+Number(w===t),0);
        return s+idf[n]*count*2.5/(count+norm);
      },0);
      hit.rrf=0;
    }
    return hit;
  });
  const vector = [...rows].sort((a,b)=>b.cosine-a.cosine).slice(0,50);
  if(mode==="vector") return vector.slice(0,5);
  const lex = rows.filter(h=>h.bm25>0).sort((a,b)=>b.bm25-a.bm25).slice(0,50);
  for(const order of [vector,lex]) order.forEach((hit,i)=>{hit.rrf+=1/(61+i);});
  return [...new Set([...vector,...lex])].sort((a,b)=>b.rrf-a.rrf).slice(0,20);
}

export async function answer(question, ranked, reranker, lexical=false) {
  const wanted=[...new Set(keywords(question))];
  const codes=wanted.filter(t=>/\d/u.test(t));
  const matches=text=>hasCodes(codes,text);
  if(reranker && ranked.length){
    const logits=await reranker(ranked.map(p=>p.text));
    ranked.forEach((h,i)=>{h.rerank=logits[i];});
    ranked.sort((a,b)=>Number(matches(b.text))-Number(matches(a.text))||b.rerank-a.rerank);
  }
  const hits=ranked.slice(0,5);
  const unknown={hits,abstained:true,answer:"I don't know based on the available documents.",citations:[]};
  if(!wanted.length)return unknown;
  const choices = new Map();
  for(const [i,h] of hits.slice(0,reranker?3:5).entries()){
    if(!lexical && h.cosine<(reranker ? .18 : .24)) continue;
    for(const quote of sentences(h.text)) {
      if(!matches(quote)||choices.has(quote)) continue;
      const coverage=overlap(wanted,keywords(quote))/wanted.length;
      if(!reranker && coverage < (lexical ? .5 : .45) && (lexical || h.cosine<.55))continue;
      choices.set(quote,{quote,hit:h,score:coverage+h.cosine*.4+.2/(i+1)});
    }
  }
  const pool=[...choices.values()].slice(0,48);
  if(!pool.length)return unknown;
  if(reranker) {
    const logits=await reranker(pool.map(p=>p.quote));
    pool.forEach((p,i)=>{p.score=logits[i];});
  }
  let {quote,hit,score}=pool.sort((a,b)=>b.score-a.score)[0];
  if(reranker && score<1)return unknown;
  for(const peer of hits) {
    if(peer.document_id!==hit.document_id||peer.page!==hit.page||peer.id===hit.id) continue;
    const longer=sentences(peer.text).find(s=>s.length>quote.length&&(
      (!/[.!?]$/.test(quote)&&s.startsWith(quote))||
      (hit.text.startsWith(quote)&&s.endsWith(quote))));
    if(longer) {quote=longer;hit=peer;break;}
  }
  const {id,document_id,filename,page}=hit;
  return {hits,abstained:false,answer:quote,citations:[{id,document_id,filename,page,quote}]};
}
