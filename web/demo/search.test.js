import test from "node:test";
import assert from "node:assert/strict";
import {passages, tokenize} from "./bert.js";
import {answer, rank} from "./search.js";

test("WordPiece offsets keep overlap and page numbers",()=>{
 const vocab={one:1,two:2,three:3,"##s":4};
 assert.deepEqual(tokenize("ThreeS, One",vocab).map(t=>t.id),[3,4,100,1]);
 const rows=passages(["one ".repeat(65),"Two"],vocab);
 assert.deepEqual(rows.map(p=>[p.page,p.text.split(" ").length]),[[1,64],[1,33],[2,1]]);
});

test("A similar product code is never a substitute",async()=>{
 const rows=[{id:1,page:1,filename:"x.pdf",text:"The AX-401 warranty lasts 18 months.",vector:[1]}];
 const q="How long is the AX-410 warranty?";
 const result=await answer(q,rank(q,rows,[1],"rerank"),async texts=>texts.map(()=>9));
 assert.equal(result.abstained,true);
 assert.deepEqual(result.citations,[]);
});

test("Text fallback returns a citation for matching evidence", async()=>{
 const rows=[{id:1,page:2,filename:"guide.pdf",text:"Travel receipts are due in 14 days."}];
 const q="When are travel receipts due?";
 const result=await answer(q,rank(q,rows,null,"hybrid"),null,true);
 assert.equal(result.citations[0].page,2);
 assert.equal(result.answer,rows[0].text);
});
