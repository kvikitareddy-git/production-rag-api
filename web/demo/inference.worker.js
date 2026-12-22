import * as ort from "onnxruntime-web/wasm";
import wasm from "onnxruntime-web/ort-wasm-simd-threaded.wasm?url";
import { infer } from "./bert.js";

ort.env.wasm.numThreads = 1;
ort.env.wasm.proxy = false;
ort.env.wasm.wasmPaths = {wasm: new URL(wasm, self.location.href).href};
const sessions = {};
let vocab;

async function file(name) {
  const response = await fetch(new URL("../browser/"+name, self.location.href), {signal: AbortSignal.timeout(45000)});
  if (!response.ok) throw Error("Model file unavailable");
  return response;
}
self.onmessage = async ({data: {id, question, texts}}) => {
  const progress=message=>self.postMessage({id,progress:message});
  const name = question ? "rerank" : "encoder";
  try {
    if (!sessions[name]) {
      progress(question ? "Loading the reranker on your device (22 MB)…" : "Loading local search on your device (37 MB)…");
      vocab ??= await (await file("vocab.json")).json();
      const weights = await (await file(name+".onnx")).arrayBuffer();
      sessions[name] = await ort.InferenceSession.create(new Uint8Array(weights), {
        executionProviders: ["wasm"],graphOptimizationLevel:"all"
      });
    }
    if (question) progress("Scoring the closest matches…");
    const result = await infer(ort, sessions[name], vocab, texts, question, (done,total)=>{
      if(!question && total>6) progress("Indexing "+done+" of "+total+" passages…");
    });
    self.postMessage({id,result});
  } catch {
    self.postMessage({id,error:true});
  }
};
