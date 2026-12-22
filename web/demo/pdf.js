import {getDocument, GlobalWorkerOptions} from "pdfjs-dist/legacy/build/pdf.mjs";
import workerSrc from "pdfjs-dist/legacy/build/pdf.worker.min.mjs?url";

GlobalWorkerOptions.workerSrc=workerSrc;
export async function extract(bytes) {
  const task=getDocument({data:bytes, isEvalSupported:false, useSystemFonts:false, disableFontFace:true, isOffscreenCanvasSupported:false, useWasm:false});
  const pages=[];
  try {
    const pdf=await task.promise;
    if(pdf.numPages>100)throw Error("Please choose a document with 100 pages or fewer.");
    let length=0;
    for(let i=1;i<=pdf.numPages;i++){
      const page=await pdf.getPage(i);
      const content=await page.getTextContent();
      const text=content.items.map(t=>t.str || "").join(" ").replace(/\s+/g," ").trim();
      length+=text.length;
      if(length>400000)throw Error("Please split this document into smaller PDFs.");
      pages.push(text);
      page.cleanup();
    }
    if(!pages.some(Boolean))throw Error("No readable text. Use OCR on scanned pages first.");
    return pages;
  } catch (e) {
    if(e.name==="PasswordException")throw Error("Please unlock the PDF before adding it.");
    if(e.name!=="Error")throw Error("Unable to read this PDF. Try a file with selectable text.");
    throw e;
  } finally {await task.destroy();}
}
