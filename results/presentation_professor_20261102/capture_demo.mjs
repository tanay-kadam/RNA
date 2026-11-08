import fs from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
const require=createRequire(import.meta.url);
const {chromium}=require('C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const browser=await chromium.launch({channel:'msedge',headless:true});
try {
const page=await browser.newPage({viewport:{width:1600,height:1050}});
await page.goto(pathToFileURL('C:/Users/kadam/RNA/docs/ncRNA_kg_explorer.html').href);
await page.waitForFunction(()=>window.KGExplorer && document.querySelectorAll('#graph circle').length>1);
await page.getByRole('button',{name:'MALAT1',exact:true}).click();
await page.locator('[data-relation="1"]').uncheck();
await page.locator('[data-relation="2"]').uncheck();
await page.screenshot({path:'C:/Users/kadam/RNA/results/presentation_professor_20261102/rna_demo.png',fullPage:true});
const types=await page.evaluate(()=>{const d=KGExplorer.data;return {keys:Object.keys(d),sample:d.nodes?.slice(0,2)};});
await fs.writeFile('C:/Users/kadam/RNA/results/presentation_professor_20261102/demo_capture.json',JSON.stringify(types));
} finally {await browser.close();}
