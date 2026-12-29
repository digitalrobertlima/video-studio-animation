# Estúdio de animação

Você descreve uma cena num arquivo JSON, o Blender monta e renderiza no seu próprio computador, e sai um MP4.

![Três quadros da cena de exemplo: argola dourada girando, com legendas](docs/exemplo.jpg)

`specs/*.json` → `blender/build_scene.py` → `.blend` → `blender/render_frames.py` → PNG → `scripts/assemble_video.sh` → MP4

`scripts/estudio.py` faz o caminho inteiro. O runner e o uso local chamam esse mesmo arquivo.

## Preparar o computador (Windows)

1. Blender 5.2 LTS, na pasta padrão.
2. [Git para Windows](https://git-scm.com/download/win), que traz o `bash`.
3. ffmpeg: no PowerShell, `winget install Gyan.FFmpeg`. Depois feche e abra o terminal.

## Testar no computador

No PowerShell, dentro da pasta do repositório:

```powershell
$py = "C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"
& $py scripts\estudio.py --spec specs\teste-rapido.json
& $py scripts\estudio.py --spec specs\exemplo.json
```

O MP4 sai na pasta `saida`. Os quadros ficam em `estudio-video`, na sua pasta de usuário: se parar no meio, rode de novo e ele continua. Apague essa pasta quando quiser liberar espaço.

Cada etapa também roda sozinha, com `blender --background`:

```powershell
$b = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
& $b --background --python-exit-code 1 --python blender\build_scene.py -- --spec specs\exemplo.json --out-blend saida\cena.blend
& $b --background --python-exit-code 1 --python blender\render_frames.py -- --blend saida\cena.blend --start 1 --end 24 --engine CYCLES --out saida\frames
```

## Acompanhar o render

![A página no celular: renderizando, vídeo pronto e erro](docs/acompanhar.jpg)

Quando o render começa, uma página abre sozinha no computador, com a última imagem pronta, a porcentagem e o tempo que falta. No fim ela vira o tocador do vídeo.

No celular, na mesma rede Wi-Fi, abra o endereço que aparece na própria página. Na primeira vez, o Windows pergunta se o Python pode usar a rede: permita só em **redes privadas**.

A página não aceita comandos e não passa pela internet, mas quem estiver na sua Wi-Fi consegue abrir. Ela desliga sozinha depois de 2 horas sem uso. Para não ligar, defina `ESTUDIO_PAINEL=0`.

## Pedir vídeos pelo celular

O GitHub pode mandar o trabalho para o seu computador, por um programa chamado runner. **Nunca registre o runner num repositório público:** um estranho poderia rodar código na sua máquina. Use um repositório privado, separado deste.

1. Crie um repositório privado e copie [`runner/animate.yml`](runner/animate.yml) para `.github/workflows/animate.yml` dele. Ele baixa este estúdio sozinho.
2. No privado, abra **Settings > Actions > Runners > New self-hosted runner** e escolha **Windows**.
3. Abra o PowerShell **sem** ser como administrador, rode `cd $HOME` (ele pode abrir numa pasta do Windows onde você não pode gravar) e depois os comandos que a página mostra. O código que aparece ali é secreto: não mande para ninguém.
4. Quando perguntar se quer rodar como serviço, responda **N**. Nas outras perguntas, só aperte Enter.
5. Rode `.\run.cmd`. Com a janela aberta, o computador aceita trabalhos. Fechou a janela, parou.

Para renderizar, no privado: **Actions > Renderizar animação > Run workflow**. O MP4 fica nos artifacts da execução por 14 dias. Se falhar, a página mostra o erro e o artifact traz `erro.txt` com o traceback completo.

Deixe o computador na tomada e sem suspender durante o render. O que entrar na `main` daqui roda no computador do runner, então leia cada PR antes de aceitar.

## Criar uma cena com IA

Copie o [PROMPT-IA.md](PROMPT-IA.md), cole em qualquer IA com o seu pedido e salve a resposta em `specs/`. A cena `portal` segue essas mesmas regras (quadros feitos no Cycles):

![Três quadros da cena portal: anéis de neon se abrindo em volta de uma esfera](docs/portal.jpg)

## Escrever uma cena à mão

Copie `specs/exemplo.json` e mude. Tudo em metros e graus.

| Campo | O que é |
| --- | --- |
| `fps`, `resolucao`, `frames`, `amostras` | Velocidade, tamanho (números pares), primeiro e último quadro, qualidade |
| `camera` | `orbital` (`alvo`, `raio`, `altura`, `voltas`) ou `fixa` (`posicao`, `keyframes`) |
| `iluminacao` | `fundo` e `luzes` (`AREA`, `POINT`, `SUN`, `SPOT`) |
| `objetos` | `forma`: `toro`, `cubo`, `esfera`, `cilindro`, `plano` ou `texto`; com `material` e `animacao` (`keyframes`, `flutuar`) |
| `beats` | A narrativa: trechos com `inicio`, `fim` e, se quiser, `legenda` |
| `audio` | Caminho de um arquivo do repositório, ou `null` |

Num notebook com i7-8550U e NVIDIA MX110, um quadro em 720p da cena de teste levou 6,7 s no EEVEE sem traçado de raios, 25,7 s no Cycles com a placa e 50,7 s no Cycles com o processador. Por isso o padrão é o EEVEE, agora com traçado de raios para os reflexos, o que deixa cada quadro um pouco mais lento; escolha `CYCLES` quando quiser luz e reflexos mais fiéis.

`EEVEE_NEXT` vale como opção, mas no Blender 5 o nome interno virou `BLENDER_EEVEE`; o script troca sozinho. Os pedaços (`chunk_size`) rodam em sequência: servem para retomar depois de uma falha, não para acelerar.

## O que o Claude faz bem e onde ele falha

- **Vai bem:** cenários simples, luz, câmera, textos, objetos com movimento, ciclos e animação por fórmula.
- **Precisa da sua direção:** ritmo, enquadramento e estilo. Ele não vê o vídeo inteiro como você vê; peça quadros de prova antes do render final.
- **Ainda é fraco:** esqueleto de personagem (rigging), pesos de pele, rostos, roupas e andar natural. Para personagem, parta de um modelo já com esqueleto e de movimentos prontos, como os do Mixamo.

## Licença

[MIT](LICENSE). Use, mude e venda à vontade, mantendo o aviso de autoria.
