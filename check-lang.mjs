// node website/check-lang.mjs — guards ID/EN copy and locale sniff.
import { readFile } from 'node:fs/promises';
import assert from 'node:assert/strict';

const root = new URL('.', import.meta.url);
const index = await readFile(new URL('index.html', root), 'utf8');
const lang = await readFile(new URL('lang.js', root), 'utf8');

for (const cls of ['hero-title', 'hero-sub-1', 'hero-sub-2', 'section-title', 'section-copy',
                   'closing-title', 'closing-sub', 'pill-light', 'legal']) {
  const tag = index.match(new RegExp(`<[^>]*class="(?:[^"]*\\s)?${cls}(?:\\s[^"]*)?"[^>]*>`));
  assert.ok(tag, `no element with class ${cls}`);
  assert.match(tag[0], /data-id="[^"]+"/, `${cls} has no data-id copy`);
}
assert.match(index, /<title data-id="[^"]+"/, 'page title has no data-id copy');
assert.equal((index.match(/data-id="/g) ?? []).length, 83, 'copy count changed — translate the new string, then bump this number');
assert.match(index, /href="\/id\/privacy"/);
assert.match(index, /href="\/id\/terms"/);
assert.match(index, /href="\/id\/delete-account"/);
const compareFooter = '<a href="/id/bandingkan" data-locale-page="compare" data-id="Bandingkan aplikasi" data-en="Compare apps">Compare apps</a>';
assert.equal(index.split(compareFooter).length - 1, 1, 'one explicitly translated comparison hub footer entry');
assert.match(lang, /page === 'compare' && lang === 'id' \? 'bandingkan' : page/);

// Approved website CTA: black pill + official Play prism (not the full badge / lockup).
const playHrefs = index.match(/href="\/go\/play"/g) ?? [];
assert.equal(playHrefs.length, 4, 'header, hero, closing and footer must link to the Play listing');
assert.equal((index.match(/class="play-mark"/g) ?? []).length, 3, 'header + hero + closing need the Play prism');
assert.equal((index.match(/play-cta/g) ?? []).length, 3, 'header + hero + closing need play-cta');
assert.equal((index.match(/data-id="Dapatkan di Google Play"/g) ?? []).length, 3);
assert.equal((index.match(/>Get it on Google Play</g) ?? []).length, 3);
assert.match(index, /src="assets\/google-play-icon\.svg"/);
assert.doesNotMatch(index, /assets\/badges\//, 'do not ship full Google Play badges');
assert.doesNotMatch(index, /play-badge|get-it-on-google-play\.png/i, 'do not ship full Google Play badges');

for (const file of ['privacy.html', 'terms.html', 'delete-account.html', 'help.html', 'premium.html', 'about.html', 'dukung.html', 'college-schedule.html', 'flashcard-guide.html', 'articles.html', 'todo-guide.html']) {
  const html = await readFile(new URL(file, root), 'utf8');
  assert.match(html, /data-lang="en"/, `${file} missing EN block`);
  assert.match(html, /data-lang="id"/, `${file} missing ID block`);
  assert.match(html, /src="lang\.js"/, `${file} missing lang.js`);
  assert.doesNotMatch(html, /Planora/, `${file} still says Planora`);
}

const zones = lang.match(/\/\^Asia\\\/\(([^)]+)\)\$\//)[1].split('|');
const re = new RegExp(`^Asia/(${zones.join('|')})$`);
for (const tz of ['Asia/Jakarta', 'Asia/Pontianak', 'Asia/Makassar', 'Asia/Jayapura']) assert.match(tz, re);
for (const tz of ['Asia/Singapore', 'Europe/Amsterdam', 'America/New_York']) assert.doesNotMatch(tz, re);

console.log('ok — ID/EN copy complete, legal pages bilingual, locale sniff covers 4 Indonesian zones');
