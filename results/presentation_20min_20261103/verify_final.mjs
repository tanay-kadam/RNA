import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {FileBlob,PresentationFile} from 'file:///C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
const root='C:/Users/kadam/RNA';
const work=root+'/results/presentation_20min_20261103';
const file=root+'/docs/completed_experiments/ncRNA_KG_link_prediction_20min_final.pptx';
const p=await PresentationFile.importPptx(await FileBlob.load(file));
await fs.mkdir(work+'/final_previews',{recursive:true});
for(let i=0;i<p.slides.items.length;i++){
 const image=await p.export({slide:p.slides.items[i],format:'png',scale:1});
 await fs.writeFile(work+'/final_previews/slide-'+String(i+1).padStart(2,'0')+'.png',new Uint8Array(await image.arrayBuffer()));
}
const outline=JSON.parse(await fs.readFile(work+'/slide_outline.json','utf8'));
const receipt={file,sha256:createHash('sha256').update(await fs.readFile(file)).digest('hex'),slides:p.slides.items.length,mainSlides:outline.main_slides,appendixSlides:outline.appendix_slides,mainSeconds:outline.main_seconds,finalImportAndRenderPassed:true};
await fs.writeFile(work+'/final_render_receipt.json',JSON.stringify(receipt,null,2));
console.log(JSON.stringify(receipt));
