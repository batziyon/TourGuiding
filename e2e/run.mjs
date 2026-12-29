import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({headless:true, ...(process.env.CHROMIUM_PATH ? {executablePath:process.env.CHROMIUM_PATH}:{}), args:['--no-sandbox']});
const base = 'http://localhost:3000';
const cases = [];
const tc = (id, name, fn) => cases.push({id,name,fn});
const eq = async (locator, value) => {
  await locator.waitFor({state:'visible'});
  assert.equal(await locator.getAttribute('aria-pressed'),value);
};
const expectText = async (page, text) => page.getByText(text,{exact:false}).first().waitFor({state:'visible'});
const login = async (page,email='one@example.com',password='testpass123') => {
  await page.goto(base+'/login');
  await page.getByLabel('כתובת אימייל').fill(email);
  await page.getByLabel('סיסמה',{exact:true}).fill(password);
  await page.getByRole('button',{name:/התחבר לחשבון/}).click();
};
const home = async page => {await page.waitForURL('**/home'); await expectText(page,'לאן נוסעים היום?');};
const profile = async page => {await page.getByRole('link',{name:'הפרופיל שלי',exact:true}).click(); await page.getByRole('heading',{name:'העדפות הפרופיל הקבועות שלך'}).waitFor();};
const button = (page,name) => page.getByRole('button',{name,exact:true});
const save = async page => {await button(page,'שמור שינויים בפרופיל').first().click(); await expectText(page,'השינויים בפרופיל נשמרו בהצלחה');};
const logout = async page => {await page.getByRole('button',{name:/התנתק|התנתקות/}).first().click(); await page.waitForURL('**/login');};
tc('E01','US3 valid login and identity',async p=>{await login(p); await home(p); await expectText(p,'שלום Test One');});
tc('E02','US3 invalid password',async p=>{await login(p,'one@example.com','bad'); await expectText(p,'מייל או סיסמה שגויים'); assert.match(p.url(),/login$/);});
tc('E03','US3 empty fields',async p=>{await p.goto(base+'/login'); await p.getByRole('button',{name:/התחבר לחשבון/}).click(); await expectText(p,'יש למלא את כל השדות');});
tc('E04','US3 malformed email',async p=>{await login(p,'invalid','testpass123'); await expectText(p,'כתובת אימייל אינה תקינה');});
tc('E05','US3 protected page, logout and revoked token',async p=>{
  await p.goto(base+'/profile'); await p.waitForURL('**/login'); await login(p); await home(p); await profile(p);
  const token=await p.evaluate(()=>JSON.parse(sessionStorage.getItem('user')).token);
  await logout(p); await p.goBack(); await p.waitForURL('**/login');
  assert.equal(await p.evaluate(()=>sessionStorage.getItem('tripDraft')),null);
  const r=await p.request.get('http://localhost:8000/api/me',{headers:{Authorization:'Bearer '+token}}); assert.equal(r.status(),401);
});
tc('E06','US3 isolated demo profile',async p=>{
  await p.goto(base+'/login'); await button(p,'משפחה עם ילדים').click(); await home(p); await expectText(p,'שלום משפחה עם ילדים'); await profile(p);
  assert.equal(await p.getByLabel('סוג טיול').inputValue(),'משפחתי');
});
tc('E07','US16 saved preferences and confirmation after reload',async p=>{
  await login(p); await home(p); await profile(p);
  await button(p,'תחבורה ציבורית').click(); await p.locator('#notes').fill('Fixture museums'); await save(p);
  await p.reload(); await eq(button(p,'תחבורה ציבורית'),'true'); assert.equal(await p.locator('#notes').inputValue(),'Fixture museums');
});
tc('E08','US16 persistence after relogin and isolation from another account',async p=>{
  await login(p);await home(p);await profile(p);await button(p,'הליכה רגלית').click();await save(p);await logout(p);
  await login(p);await home(p);await profile(p);await eq(button(p,'הליכה רגלית'),'true');await logout(p);
  await login(p,'two@example.com');await home(p);await profile(p);await eq(button(p,'הליכה רגלית'),'false');
});
tc('E09','US16 maximum five interests',async p=>{
  await login(p);await home(p);await profile(p);
  const choices=p.locator('.tg-interests button');
  for(let i=0;i<await choices.count();i++) if(await choices.nth(i).getAttribute('aria-pressed')==='true') await choices.nth(i).click();
  for(let i=0;i<5;i++) await choices.nth(i).click();
  await choices.nth(5).click(); await expectText(p,'ניתן לבחור עד חמישה תחומי עניין'); assert.equal(await p.locator('.tg-interests button[aria-pressed=true]').count(),5);
});
tc('E10','US16 planner inherits defaults; temporary transport does not overwrite profile',async p=>{
  await login(p);await home(p);await profile(p);await button(p,'תחבורה ציבורית').click();await save(p);
  await p.getByRole('link',{name:'בית',exact:true}).click();await home(p);await button(p,'לתכנון טיול').click();await p.waitForURL('**/plan');
  await expectText(p,'תחבורה ציבורית');
  await p.getByPlaceholder('לדוגמה: ירושלים, רומא, פריז...').fill('Jerusalem');
  await button(p,'צור מסלול טיול').click();
  await expectText(p,'לוח זמנים – Jerusalem (תחבורה ציבורית)');await expectText(p,'Fixture stop 3');
  await p.getByText('עריכה זמנית לטיול הנוכחי בלבד (לא דורס את הפרופיל)',{exact:true}).click();
  await p.locator('select').filter({has:p.locator('option',{hasText:'תחבורה ציבורית'})}).selectOption('הליכה');
  await button(p,'צור מסלול טיול').click();await expectText(p,'לוח זמנים – Jerusalem (הליכה)');
  await p.getByRole('link',{name:'חזרה למסך הבית'}).click();await home(p);await profile(p);await eq(button(p,'תחבורה ציבורית'),'true');
});
let failures=0;
for(const {id,name,fn} of cases){
  const context=await browser.newContext();
  await context.route('**/*',r=>{const u=new URL(r.request().url());return ['localhost','127.0.0.1'].includes(u.hostname)?r.continue():r.abort();});
  const page=await context.newPage(); page.setDefaultTimeout(10000);
  try{await fn(page);console.log('PASS '+id+' '+name);}catch(e){failures++;console.error('FAIL '+id+' '+name+'\n'+e.message);}
  finally{await context.close();}
}
await browser.close();
console.log((cases.length-failures)+'/'+cases.length+' PASS — isolated integration (mock DB and AI)');
process.exitCode=failures?1:0;
