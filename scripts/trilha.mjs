/* Compõe a trilha com o Gerador de músicas (github.com/digitalrobertlima/music), sem abrir a tela.
   Uso: node scripts/trilha.mjs CAMINHO/music/index.html SEGUNDOS SAIDA.wav [ESTILO] [SEMENTE] [CONTROLES]
   CONTROLES são os cinco do app: velocidade,peso,sombra,energia,falhas. A mesma semente dá sempre a mesma música.
   Precisa do Playwright. CHROME aponta para o navegador, se ele não achar sozinho. */
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
const { chromium } = createRequire(process.env.PLAYWRIGHT || import.meta.url)('playwright');
const [app, seg, saida, estilo = 'Trilha de cinema', semente = '21000000', controles = '45,40,45,55,0'] = process.argv.slice(2);
if (!saida) { console.error('Uso: node scripts/trilha.mjs music/index.html SEGUNDOS SAIDA.wav [ESTILO] [SEMENTE] [CONTROLES]'); process.exit(1); }
const nav = await chromium.launch({ executablePath: process.env.CHROME || undefined });
const pg = await nav.newPage();
// O app guarda tudo num bloco fechado; aqui a página recebe uma janelinha para o compositor. O arquivo não muda.
const html = readFileSync(resolve(app), 'utf8'), fim = html.lastIndexOf('}\n</script>');
if (fim < 0) throw Error('Não reconheci o index.html do Gerador de músicas');
await pg.route('http://trilha.local/**', (r) => (new URL(r.request().url()).pathname === '/'
  ? r.fulfill({ contentType: 'text/html; charset=utf-8', body: `${html.slice(0, fim)};window.compositor={STY,render,bpm,nameOf};${html.slice(fim)}` }) : r.abort()));
await pg.goto('http://trilha.local/');
const r = await pg.evaluate(async ([seg, estilo, s, p]) => {
  const { STY, render, bpm, nameOf } = window.compositor;
  const y = STY.findIndex((e) => e.n === estilo); if (y < 0) throw Error(`Estilos: ${STY.map((e) => e.n).join(', ')}`);
  const nova = { y, s, v: [0, 0, 0, 0, 0, 0, 0], p, m: 127, d: seg / 60 }, { out, gain } = await render(nova);
  const n = out.length, L = out.getChannelData(0), R = out.getChannelData(1), b = new Int16Array(n * 2);
  for (let i = 0; i < n; i++) { b[2 * i] = Math.max(-1, Math.min(1, L[i] * gain)) * 32767; b[2 * i + 1] = Math.max(-1, Math.min(1, R[i] * gain)) * 32767; }
  const u = new Uint8Array(b.buffer); let t = ''; for (let i = 0; i < u.length; i += 32768) t += String.fromCharCode(...u.subarray(i, i + 32768));
  return { dados: btoa(t), taxa: out.sampleRate, bpm: bpm(nova), nome: nameOf(nova) };
}, [Number(seg), estilo, Number(semente), controles.split(',').map(Number)]);
await nav.close();
const d = Buffer.from(r.dados, 'base64'), h = Buffer.alloc(44);
h.write('RIFF', 0); h.writeUInt32LE(36 + d.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(2, 22);
h.writeUInt32LE(r.taxa, 24); h.writeUInt32LE(r.taxa * 4, 28); h.writeUInt16LE(4, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(d.length, 40);
writeFileSync(saida, Buffer.concat([h, d])); console.log(`${r.nome}: ${estilo}, ${r.bpm} BPM, ${(d.length / 4 / r.taxa).toFixed(1)} s`);
