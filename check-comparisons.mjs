import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import { chromium } from 'playwright';

const root = path.dirname(new URL(import.meta.url).pathname);
const sources = JSON.parse(await fs.readFile(path.join(root, 'editorial/comparisons.json'), 'utf8'));
const sitemap = await fs.readFile(path.join(root, 'sitemap.xml'), 'utf8');
const sitemapURLs = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
const hubByLocale = {id: 'bandingkan', en: 'compare'};
const cc = 'https://rancana.id';
const files = {'.js':'text/javascript','.css':'text/css','.html':'text/html; charset=UTF-8','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp','.woff':'font/woff','.woff2':'font/woff2','.ico':'image/x-icon'};
const srv = createServer(async(req,res)=>{
  try{
    let p = decodeURIComponent(new URL(req.url,'http://localhost').pathname);
    if (p.endsWith('/')) p += 'index.html';
    if (!path.extname(p)) p += '.html';
    const absolute = path.resolve(root, '.'+p);
    if(!absolute.startsWith(root+'/')) throw Error();
    const b=await fs.readFile(absolute);
    res.setHeader('Content-Type', files[path.extname(p)] || 'application/octet-stream');
    return res.end(b);
  }catch{res.statusCode=404;res.end();}
});
await new Promise(r => srv.listen(0, '127.0.0.1', r));
const origin = 'http://127.0.0.1:' + srv.address().port;
const browser = await chromium.launch({executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH||undefined,args:['--no-sandbox']});
const output = path.join(root, 'review-evidence/comparisons');
await fs.mkdir(output,{recursive:true});
const checks=[];
try {
  const external = [];
  const bad=[];
  assert.equal(sitemapURLs.length, 40);
  assert.equal(new Set(sitemapURLs).size, sitemapURLs.length);
  for(const width of [320,390,1440]){
    const context = await browser.newContext({viewport:{width,height:840}, reducedMotion:'reduce'});
    await context.route('**/*', r=> {
      if (new URL(r.request().url()).origin === origin) return r.continue();
      external.push(r.request().url());return r.abort();
    });
    const page = await context.newPage();
    page.on('pageerror',error=>bad.push(error.message));
    page.on('response',response=>{if(!response.ok()&&response.status()!==304)bad.push(response.url()+': '+response.status());});
    for(const loc of ['id','en']) {
      const hub = '/' + loc + '/' + hubByLocale[loc], peer = loc === 'id' ? 'en':'id';
      const hubPeer = '/' + peer + '/' + hubByLocale[peer];
      assert.equal((await page.goto(origin+'/'+loc+'/')).status(),200);
      const footer = page.locator('footer a[href="'+hub+'"]');
      assert.equal(await footer.count(),1);
      assert.equal(await footer.innerText(),loc==='id'?'Bandingkan aplikasi':'Compare apps');
      if(width===390)await footer.click();
      else await page.goto(origin+hub);
      assert.equal(page.url(),origin+hub);
      const expectedLinks = sources.map(s => '/' + loc + '/rancana-vs-' + s.s);
      assert.deepEqual(await page.locator('.comparison-grid a').evaluateAll(a=>a.map(e=>e.getAttribute('href'))), expectedLinks);
      assert.equal(await page.locator('header a[hreflang="'+peer+'"], .nav-slot a[hreflang="'+peer+'"]').first().getAttribute('href'), hubPeer);
      for(const [i, route] of [hub,...expectedLinks].entries()) {
        const source = i ? sources[i-1] : null;
        const response=await page.goto(origin+route);
        assert.equal(response.status(),200,route);
        assert.ok(sitemapURLs.includes(cc+route));
        assert.equal(await page.locator('html').getAttribute('lang'),loc);
        assert.equal(await page.locator('h1').count(),1);
        assert.equal(await page.locator('link[rel=canonical]').getAttribute('href'),cc+route);
        const alt = route.replace('/'+loc+'/','/'+peer+'/');
        assert.equal(await page.locator('head link[rel=alternate][hreflang="'+peer+'"]').getAttribute('href'),cc+(source ? alt : hubPeer));
        assert.equal(await page.locator('head link[rel=alternate][hreflang=x-default]').getAttribute('href'),cc+(source ? route.replace('/'+loc+'/','/id/') : '/id/bandingkan'));
        assert.equal(await page.locator('footer a[href="'+hub+'"]').count(),1);
        await page.evaluate(async()=>{for(const img of document.images)img.loading='eager';await document.fonts.ready;await Promise.all([...document.images].map(img=>img.decode()));});
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),width+' overflow '+route);
        if(source) {
          const [h,title,desc,answer,_,scene,other,trial]=source[loc];
          assert.equal(await page.locator('h1').innerText(),h);
          assert.equal(await page.title(),title);
          assert.equal(await page.locator('meta[name=description]').getAttribute('content'),desc);
          assert.equal(await page.locator('.comparison-answer p').innerText(),answer);
          const firstAction=page.locator('article .comparison-early-cta');
          assert.equal(await firstAction.count(),1,route);
          assert.equal(await firstAction.innerText(),source.start_cta[loc]+' →',route);
          assert.equal(await firstAction.getAttribute('href'),'/go/play',route);
          assert.equal(await page.locator('article .article-end a[href="/go/play"]').count(),1,route);
          assert.equal(await page.locator('.nav-slot .play-cta').count(),1,route);
          assert.equal(await page.locator('.nav-slot .play-cta').isVisible(),false,route);
          const blocks=await page.locator('article header').evaluate(h => [...h.children].map(x=>x.className));
          assert.ok(blocks.indexOf('guide-example comparison-answer') < blocks.indexOf('comparison-hero'),route);
          assert.equal(await page.locator('.comparison-sources a').count(),source.src.length,route);
          for(const paragraph of [scene,other,trial])assert.ok((await page.locator('article p').allInnerTexts()).includes(paragraph),route);
          assert.equal(await page.locator('.comparison-hero img').evaluate(i=>i.naturalWidth),1200);
          const src=await page.locator('.comparison-hero img').getAttribute('src');
          assert.equal(src,'/assets/comparisons/rancana-vs-'+source.s+'.webp');
          assert.equal(await page.locator('meta[property="og:image"]').getAttribute('content'),cc+src);
          assert.deepEqual(await page.locator('.comparison-sources li a').evaluateAll(as=>as.map(a=>[a.textContent,a.getAttribute('href')])),source.src);
          assert.equal(await page.locator('.article-back').getAttribute('href'),hub);
        }else {
          assert.equal(await page.locator('.comparison-grid img').count(),6);
          assert.deepEqual(await page.locator('.comparison-grid img').evaluateAll(imgs=>imgs.map(i=>i.naturalWidth)),sources.map(()=>1200));
        }
        const graph=JSON.parse(await page.locator('script[type="application/ld+json"]').innerText())['@graph'];
        assert.equal(graph[1]['@type'],source?'Article':'CollectionPage');
        assert.equal(graph[1].url,cc+route);
        assert.equal(graph.find(x=>x['@type']==='BreadcrumbList').itemListElement.at(-1).item,cc+route);
        assert.equal(await page.locator('script[src*="googletagmanager"]').count(),0);
        if(width!==320&&([0,1,3].includes(i))){
          await page.screenshot({path:path.join(output,loc+'-'+(source?.s||'hub')+'-'+width+'.png'),fullPage:true,animations:'disabled'});
        }
        checks.push({width,route,status:200});
      }
      if(width===390){
        await page.goto(origin+hub);
        await page.locator('.comparison-grid a').first().click();
        assert.equal(page.url(),origin+expectedLinks[0]);
        await page.locator('.nav-slot a[hreflang="'+peer+'"]').focus();
        const translated = origin+expectedLinks[0].replace('/'+loc+'/','/'+peer+'/');
        await Promise.all([page.waitForURL(translated),page.keyboard.press('Enter')]);
        assert.equal(page.url(),translated);
        await Promise.all([page.waitForURL(origin+hubPeer),page.locator('.article-back').click()]);
        assert.equal(page.url(),origin+hubPeer);
      }
    }
    await context.close();
  }
  assert.deepEqual(bad,[]);
  assert.deepEqual(external,[],'No automatic outbound requests without consent.');
  await fs.writeFile(path.join(output,'check-report.json'),JSON.stringify({checks,noOutboundOnNoConsent:true},null,2));
  console.log('PASS — '+checks.length+' comparison route/viewport checks; exact source copy, original covers, canonical/hreflang, links, language switch, public sitemap, no telemetry before consent.');
}finally{
  await browser.close();
  srv.close();
}
