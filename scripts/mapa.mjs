/* Filma uma animação 2D feita em página (mapa/*.html), sem placa de vídeo. A página monta cada quadro com desenhar(t).
   Uso: node scripts/mapa.mjs mapa/pix-60.html tempos.json SEGUNDOS saida.mp4 [--som som.m4a] [--fps 30] [--partes 3] [--fotos 1,5.5,20] [--sub 1]
   tempos.json é o que scripts/narrar.py escreve. --fotos grava só esses segundos, em PNG, para conferir antes. --sub 1 tira o borrão de movimento: prévia bem mais rápida.
   Precisa do Playwright e do ffmpeg. CHROME aponta para o navegador, se ele não achar sozinho. */
import { createRequire } from 'node:module';
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { extname, relative, resolve, sep } from 'node:path';
const { chromium } = createRequire(process.env.PLAYWRIGHT || import.meta.url)('playwright');
const a = process.argv.slice(2), op = (n, p) => { const i = a.indexOf('--' + n); return i < 0 ? p : a.splice(i, 2)[1]; };
const som = op('som'), fps = Number(op('fps', 30)), partes = Number(op('partes', 3)), fotos = op('fotos'), sub = op('sub');
const [pagina, tempos, seg, saida] = a;
if (!saida) { console.error('Uso: node scripts/mapa.mjs PAGINA.html tempos.json SEGUNDOS saida.mp4 [--som som.m4a] [--fps 30] [--partes 3] [--fotos 1,5]'); process.exit(1); }
const { cenas, frases } = JSON.parse(readFileSync(tempos, 'utf8')), ffmpeg = process.env.FFMPEG || 'ffmpeg';
const falas = frases.map((f, i) => ({ ...f, ate: frases[i + 1]?.cena === f.cena ? frases[i + 1].inicio - 0.3 : cenas.find((c) => c.id === f.cena).fala_ate }));
const total = Math.round(seg * fps), comeco = Date.now();
const roda = (args, entrada) => new Promise((ok, erro) => { const p = spawn(ffmpeg, ['-v', 'error', '-y', ...args], { stdio: [entrada ? 'pipe' : 'ignore', 'inherit', 'inherit'] }); p.on('error', erro); p.on('exit', (c) => (c ? erro(Error('ffmpeg parou')) : ok())); entrada?.(p.stdin); });
// A página é lida deste projeto por um endereço de mentira: nada sai para a internet. /three/ é a pasta do three.js.
const raiz = resolve('.'), tres = resolve(process.env.THREE || 'node_modules/three');
const letras = resolve(tres, '../opentype.js/dist'); // o leitor de fontes do three.js pede este por um endereço da internet
const tipos = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.ttf': 'font/ttf', '.png': 'image/png', '.jpg': 'image/jpeg' };
// Um navegador por parte: num só, todas as partes dividem o mesmo processo de desenho e as sobras do processador ficam paradas.
const navs = [], lancar = () => chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
async function abrir() {
  const nav = await lancar(); navs.push(nav);
  const p = await nav.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on('pageerror', (e) => { console.error(String(e)); process.exit(1); });
  await p.route('**/*', (r) => {
    const u = decodeURIComponent(new URL(r.request().url()).pathname), [base, resto] = u.includes('opentype.js@') ? [letras, 'opentype.module.js'] : u.startsWith('/three/') ? [tres, u.slice(7)] : [raiz, u.slice(1)], f = resolve(base, resto);
    try { return f.startsWith(base + sep) ? r.fulfill({ body: readFileSync(f), headers: { 'access-control-allow-origin': '*' }, contentType: tipos[extname(f)] || 'application/octet-stream' }) : r.abort(); } catch { return r.fulfill({ status: 404, body: '' }); }
  });
  await p.goto('http://estudio.local/' + relative(raiz, resolve(pagina)).split(sep).join('/') + (sub ? '?sub=' + Number(sub) : ''));
  await p.waitForFunction(() => window.pronto);
  await p.evaluate(([f, s]) => window.pronto.then(() => preparar(f, s)), [falas, Number(seg)]);
  return p;
}
if (fotos) {
  const p = await abrir();
  for (const t of fotos.split(',')) { await p.evaluate((x) => desenhar(x), Number(t)); await p.screenshot({ path: `${saida}-${t.padStart(5, '0')}.png` }); }
} else {
  const pedacos = [];
  await Promise.all(Array.from({ length: partes }, async (_, n) => {
    const ini = Math.floor((total * n) / partes), fim = Math.floor((total * (n + 1)) / partes), nome = `${saida}.${n}.mp4`, p = await abrir();
    pedacos[n] = nome;
    await roda(['-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', nome], async (cano) => {
      for (let q = ini; q < fim; q++) {
        await p.evaluate((x) => desenhar(x), q / fps);
        if (!cano.write(await p.screenshot({ type: 'jpeg', quality: 95 }))) await new Promise((r) => cano.once('drain', r));
      }
      cano.end();
    });
  }));
  writeFileSync(`${saida}.txt`, pedacos.map((f) => `file '${resolve(f)}'\n`).join(''));
  await roda(['-f', 'concat', '-safe', '0', '-i', `${saida}.txt`, ...(som ? ['-i', som, '-c:a', 'copy', '-shortest'] : []), '-c:v', 'copy', '-movflags', '+faststart', saida]);
  [...pedacos, `${saida}.txt`].forEach((f) => rmSync(f));
  const s = (Date.now() - comeco) / 1000;
  console.log(`${total} quadros em ${s.toFixed(0)} s: ${(s / total).toFixed(2)} s por quadro`);
}
await Promise.all(navs.map((n) => n.close()));
