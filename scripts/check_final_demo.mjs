import {createRequire} from 'node:module';
import os from 'node:os';
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const require=createRequire(import.meta.url);
const runtime=process.env.RUNTIME_NODE_MODULES??path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
const {chromium}=require(require.resolve('playwright',{paths:[runtime]}));
const root=path.resolve('.'),out=path.join(root,'results/runs/rna_course_submission_20261114/demo_qa');
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'msedge',headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];
page.on('pageerror',e=>errors.push(e.message));
await page.goto(pathToFileURL(path.join(root,'output/final_project/demo.html')).href);
await page.waitForSelector('#rows tr');
if(await page.locator('#rows tr').count()!==12)throw Error('Missing top-12 targets');
const checked=await page.evaluate(()=>{
 let witnesses=0,curveScoresChecked=0;
 for(const x of data.examples){
  for(let i=0;i<x.targets.length;i++){
   const scores=curveScores(x,x.witness[i]);const rr=ranks(scores);
   if(rr[i]!==x.maximum_rank[i])throw Error('Browser witness mismatch');
   witnesses++;curveScoresChecked+=scores.length;
  }
 }
 let trainingWitnesses=0,trainingDenseChecks=0;
 for(const x of data.arm_training_examples.examples)for(const m of Object.values(x.models)){
  if(Math.abs(trainingLoss(x,m,m.mixture)-m.worst_loss)>1e-10)throw Error('New training witness loss mismatch');
  for(let i=0;i<=1000;i++)if(trainingLoss(x,m,i/1000)>m.worst_loss+1e-9)throw Error('Training boundary loss smaller than dense grid');
  trainingWitnesses++;trainingDenseChecks+=1001;
 }
 if(document.querySelectorAll('#training-results tr').length!==6)throw Error('Missing training result rows');
 return {witnesses,curveScoresChecked,trainingWitnesses,trainingDenseChecks};
});
await page.locator('#training-mixture').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}))});
if(await page.locator('#training-weight').innerText()!=='0.000000')throw Error('Training slider did not update');
await page.locator('#training-live button').first().click();
await page.locator('#training-example').selectOption('2');
if(await page.locator('#training-live tr').count()!==6)throw Error('Training selector missing models');
const first=await page.locator('#rows').innerText();
await page.locator('#mixture').evaluate(e=>{e.value='0';e.dispatchEvent(new Event('input',{bubbles:true}))});
if(await page.locator('#weight').innerText()!=='0.000')throw Error('Slider label did not update');
const endpoint=await page.locator('#rows').innerText();
if(first===endpoint)throw Error('Slider did not change any score');
await page.locator('#rows button').first().click();
if(!(await page.locator('#weight').innerText()).includes('.'))throw Error('Witness button did not evaluate');
await page.locator('#example').selectOption('2');
await page.evaluate(()=>window.scrollTo(0,0));
await page.screenshot({path:path.join(out,'training_desktop.png')});
await page.screenshot({path:path.join(out,'desktop.png'),fullPage:true});
await page.setViewportSize({width:390,height:844});
await page.evaluate(()=>window.scrollTo(0,0));
await page.screenshot({path:path.join(out,'training_mobile.png')});
if(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1))throw Error('Mobile page overflow');
await page.screenshot({path:path.join(out,'mobile.png'),fullPage:true});
if(errors.length)throw Error(errors.join('\n'));
const receipt={status:'passed',browser:'Microsoft Edge headless',...checked,
 checked:['earlier demo cases and saved witnesses','18 newly trained model/query curves and 18,018 grid losses','both mixture sliders and query selectors','full-precision witness buttons','six-method results table','desktop and mobile layout'],javascriptErrors:errors};
await fs.writeFile(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2));
await browser.close();console.log(JSON.stringify(receipt));
