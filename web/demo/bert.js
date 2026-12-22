// Both MiniLM checkpoints use this uncased BERT WordPiece vocabulary.
export function tokenize(text, vocab) {
  const pieces = [];
  const basic = /[\u3400-\u9fff\uf900-\ufaff]|[^\p{L}\p{N}\s]|[\p{L}\p{N}][\p{L}\p{M}\p{N}]*/gu;
  for (const m of text.matchAll(basic)) {
    const token = m[0].toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
    let i = 0;
    const parts = [];
    while (i < token.length && token.length <= 100) {
      let j = token.length;
      let id;
      for (; j > i; --j) {
        const key = (i ? "##" : "") + token.slice(i, j);
        if (Object.hasOwn(vocab, key)) { id = vocab[key]; break; }
      }
      if (id === undefined) break;
      parts.push({id, start: m.index+i, end: m.index+j});
      i = j;
    }
    if (i === token.length && parts.length) pieces.push(...parts);
    else pieces.push({id: 100, start: m.index, end: m.index + m[0].length});
  }
  return pieces;
}

export function passages(pages, vocab) {
  const out = [];
  for (const [page, text] of pages.entries()) {
    const all = tokenize(text, vocab);
    for (let pos = 0; pos < all.length; pos += 32) {
      const end = Math.min(all.length, pos + 64);
      out.push({page: page + 1, text: text.slice(all[pos].start, all[end-1].end)});
      if (end === all.length) break;
    }
  }
  return out;
}

function feed(ort, rows, vocab, question, names) {
  const prefix = [101];
  if (question) prefix.push(...tokenize(question, vocab).slice(0,252).map(t=>t.id),102);
  const sequences = rows.map(text=>[
    ...prefix,
    ...tokenize(text,vocab).slice(0,(question ? 511:255)-prefix.length).map(t=>t.id),
    102,
  ]);
  const width = Math.max(...sequences.map(s=>s.length));
  const inputs = {};
  for(const key of names) {
    const data = new BigInt64Array(rows.length*width);
    sequences.forEach((seq,i)=>seq.forEach((id,j)=>{
      data[i*width+j] = key === "input_ids" ? BigInt(id)
        : key==="attention_mask" || (question && j>=prefix.length) ? 1n : 0n;
    }));
    inputs[key] = new ort.Tensor("int64",data,[rows.length,width]);
  }
  return {inputs,width,sequences};
}

export async function infer(ort, model, vocab, texts, question = null, progress = ()=>{}) {
  const result = [];
  for(let pos=0;pos<texts.length;pos+=6) {
    const rows=texts.slice(pos,pos+6);
    const {inputs,width,sequences} = feed(ort,rows,vocab,question,model.inputNames);
    const outputs=await model.run(inputs);
    const {data,dims}=outputs[model.outputNames[0]];
    if (question) result.push(...data);
    else {
      const d=dims[2];
      sequences.forEach((seq,i)=>{
        const vec = new Float32Array(d);
        for(let j=0;j<seq.length;j++){
          const offset=(i*width+j)*d;
          for(let k=0;k<d;k++) vec[k]+=data[offset+k];
        }
        const norm = Math.hypot(...vec) || 1;
        result.push(vec.map(x=>x/norm));
      });
    }
    for (const t of [...Object.values(inputs),...Object.values(outputs)]) t.dispose();
    progress(result.length,texts.length);
  }
  return result;
}
