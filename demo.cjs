const {chromium}=require('playwright-core'),fs=require('fs');
(async()=>{let b=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']});try{
let page=await b.newPage({viewport:{width:1250,height:840},deviceScaleFactor:2,locale:'en-US',colorScheme:'dark'});
let url='http://127.0.0.1:18127/';
await page.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
await page.addInitScript(t=>localStorage.setItem('hassTokens',JSON.stringify(t)),{...JSON.parse(fs.readFileSync('/tmp/wtpha/token-demo')),hassUrl:url.slice(0,-1),clientId:url,expires:Date.now()+1500000});
page.on("pageerror", e=>console.log(e.message.slice(0,120)));
page.on("response",r=>{if(r.status()>=400)console.log(r.status(),new URL(r.url()).pathname)});
await page.goto(url+'config/integrations/dashboard/add?domain=ztm_warsaw');
page.setDefaultTimeout(25000);
try {
const dialog=page.locator("ha-dialog:visible,ha-wa-dialog:visible").last();
const capture=async name=>{await page.waitForTimeout(700);await dialog.screenshot({path:'screens/'+name+'.png'})};
const input=page.locator('ha-form input,ha-form ha-textfield input').first();
await input.fill('Centrum');
await capture('search');
await page.getByText("Submit",{exact:true}).last().click();
await page.getByText('Centrum 01',{exact:true}).first().click();
await capture('boarding');
await page.getByText('Submit',{exact:true}).last().click();
await page.getByText(/131.*Politechnika/).first().click();
await capture('route');
} catch(e){console.log((await page.locator('body').ariaSnapshot()).slice(-1600));throw e}
}finally{await b.close()}})()
