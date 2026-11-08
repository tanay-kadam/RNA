import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {FileBlob,PresentationFile} from 'file:///C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
const root='C:/Users/kadam/RNA',work=root+'/results/professor_meeting_splits_20261103';
const file=root+'/docs/completed_experiments/ncRNA_KG_professor_meeting_splits_20261103.pptx';
const p=await PresentationFile.importPptx(await FileBlob.load(file));
await fs.mkdir(work+'/final_previews',{recursive:true});
for(let i=0;i<p.slides.items.length;i++){
 const image=await p.export({slide:p.slides.items[i],format:'png',scale:1});
 await fs.writeFile(work+'/final_previews/slide-'+String(i+1).padStart(2,'0')+'.png',new Uint8Array(await image.arrayBuffer()));
}
const outline=JSON.parse(await fs.readFile(work+'/outline.json','utf8'));
if(p.slides.items.length!==21||outline.mainSlides!==16)throw Error('Unexpected slide count');
const receipt={file,sha256:createHash('sha256').update(await fs.readFile(file)).digest('hex'),slides:p.slides.items.length,mainSlides:outline.mainSlides,backupSlides:outline.backupSlides,discussionSeconds:outline.discussionSeconds,finalImportAndRenderPassed:true};
await fs.writeFile(work+'/final_render_receipt.json',JSON.stringify(receipt,null,2));
console.log(JSON.stringify(receipt));
