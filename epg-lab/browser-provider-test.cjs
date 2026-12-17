const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
(async () => {
 const browser = await chromium.launch({headless:true});
 try {
 const page = await browser.newPage();
 const now = Math.floor(Date.now()/1000);
 const base = {source:'fixture',feedId:'fixture',names:['Fixture'],market:'US',category:'FAST',groups:[],stationMarkets:[]};
 const a = {...base,id:'a',name:'Fixture Plex',platform:'plex',programs:[[now-60,now+600,'Plex program']],links:[{provider:'plex',url:'https://example.com/plex'}],agrees:true};
 const b = {...base,id:'b',name:'Fixture local',platform:null,programs:[[now-60,now+600,'Local program']],searchLinks:[{provider:'youtube-tv',url:'https://tv.youtube.com/search/KUTV',kind:'search'}],agrees:false};
 const row = {...a,id:'combined',defaultVariant:'a',variants:[a,b],platforms:['plex']};
 const data = {entries:[a,b],consolidated:[row],asOf:now,register:{entries:[]},markets:{},providerLabels:{plex:'Plex','youtube-tv':'YouTube TV'}};
 await page.setContent(fs.readFileSync('test-guide.html','utf8').replace('/*DATA*/',JSON.stringify(data)));
 await page.locator('#view').selectOption('combined');
 assert.match(await page.locator('#rows section').innerText(),/Plex program/);
 assert.equal(await page.locator('#rows a').getAttribute('href'),'https://example.com/plex');
 await page.locator('#rows select').selectOption('1');
 assert.match(await page.locator('#rows section').innerText(),/Local program/);
 assert.equal(await page.locator('#rows a').getAttribute('href'),'https://tv.youtube.com/search/KUTV');
 assert.match(await page.locator('#rows a').innerText(),/availability unverified/);
 assert.equal(await page.locator('#rows a').count(),1);
 await page.locator('#rows select').selectOption('0');
 assert.equal(await page.locator('#rows a').getAttribute('href'),'https://example.com/plex');
 console.log('Provider variant browser test passed');
 } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
