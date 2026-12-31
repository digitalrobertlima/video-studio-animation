# Estúdio de animação

Você cola um texto e sai um vídeo narrado, com cenas em 3D, legenda, música e efeitos. Tudo é feito no seu computador, **sem depender de nenhuma IA**.

![Colar o texto, ver a prévia, mudar uma cena, escolher a voz e fazer o vídeo](docs/telas/painel-filme.jpg)

## Fazer um vídeo, do começo ao fim

1. Abra o ícone **Estudio de video**, na área de trabalho, ou o arquivo `ligar.cmd`. O painel abre no navegador. Deixe a janela preta aberta.
2. Cole o texto e toque em **Montar o vídeo**. Sem ideia? Toque em **Usar um exemplo**.
3. Veja a prévia. Para mudar alguma coisa, toque na cena: dá para trocar a fala, o valor, os nomes e a imagem.
4. Escolha quem fala: a voz do computador, a sua voz ou só legenda.
5. Escolha em pé, deitado ou os dois, e toque em **Fazer o vídeo**.
6. Quando terminar, ele fica em **Vídeos**: assista, baixe, mude ou poste no YouTube.

Ainda não instalou? Veja [Preparar o computador](#preparar-o-computador-windows) e [Painel no celular](#painel-no-celular).

| Arquivo | Para que serve | Precisa no dia a dia? |
| --- | --- | --- |
| `ligar.cmd` | Abre o estúdio. Tudo é feito por ele | **Sim, só ele** |
| `run.cmd` | Recebe pedidos de vídeo feitos de fora de casa, pelo site do GitHub | Não |

### Os modelos de cena

![Os treze modelos de cena](docs/telas/modelos-de-cena.jpg)

Regras simples escolhem o modelo de cada frase: uma fala entre aspas vira mensagem no celular, "R$ 800" vira oito notas de cem, "13 de cada 100" vira cem moedas em que treze ficam. Elas erram às vezes. Trocar é um toque.

Os desenhos ficam em [`mapa/modelos.js`](mapa/modelos.js), e os campos, os limites e as regras em [`scripts/roteiro.py`](scripts/roteiro.py).

### Com ajuda de uma IA, se você quiser

**Pedir a uma IA** copia um pedido pronto. Cole no Claude, no Gemini, no ChatGPT, no DeepSeek ou em um modelo do seu próprio computador e traga a resposta. O painel não se liga a nenhuma delas, não pede conta nem chave, e confere a resposta antes de usar. Se todas sumirem amanhã, o estúdio continua fazendo vídeo.

### O que é baixado, e quando

| Escolha | Na primeira vez | Depois |
| --- | --- | --- |
| Voz do computador (cadu, do [Piper](https://huggingface.co/rhasspy/piper-voices), CC0) | Uns 130 MB, em `estudio-video/voz` | Sem internet |
| A minha voz | O reconhecedor de fala, perto de 1 GB, em `estudio-video/ouvido`. Ele acha o tempo de cada palavra para a imagem seguir você | Sem internet |
| Sem voz | Nada | Sem internet |

A sua gravação fica em `estudio-video/vozes`, fora do repositório, e não vai para lugar nenhum. A música é do [Gerador de músicas](https://github.com/digitalrobertlima/music), e os efeitos são feitos por [`scripts/sons.py`](scripts/sons.py).

Quem desenha é o Edge ou o Chrome já instalado, invisível, com um perfil vazio e sem extensões: ele não enxerga as suas abas, senhas nem carteiras. Se a placa de vídeo não ajudar, até três dividem o trabalho no processador. O limite de temperatura vale do mesmo jeito. A biblioteca 3D ([three.js](https://threejs.org), MIT, com opentype.js, MIT) está em `mapa/tres`.

## Cenas no Blender

Este é o outro caminho: você descreve uma cena num arquivo JSON, o Blender monta e renderiza, e sai um MP4.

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

## Painel no celular

![O painel no celular: primeira vez, criar, fila, render e temperatura](docs/telas/painel-celular.jpg)

Com o computador ligado, o celular comanda tudo pela Wi-Fi de casa: cria vídeos, monta a fila, pausa, cancela, assiste, baixa e vê a temperatura.

**Instalar, uma vez.** No PowerShell, sem ser como administrador:

```powershell
cd $HOME
git clone https://github.com/digitalrobertlima/video-studio-animation estudio
.\estudio\ligar.cmd
```

1. Deixe a janela aberta. Ela mostra o endereço e um código de seis números.
2. Se o Windows perguntar se o Python pode usar a rede, permita só em **redes privadas**.
3. No celular, na mesma Wi-Fi, abra o endereço e digite o código. É só na primeira vez em cada aparelho.

Nos outros dias, é só abrir o ícone **Estudio de video**, que ele põe na área de trabalho, ou o `ligar.cmd`, na pasta `estudio`. Ele busca a versão nova sozinho. Fechou a janela, a fila para; ao abrir de novo, ela continua do quadro que faltou.

![O painel no computador e no celular deitado](docs/telas/painel-computador.jpg)

**Para não estragar o computador**

- Só um render por vez, venha do painel, do GitHub ou do terminal. Os outros esperam.
- A cada 10 segundos ele mede a temperatura. Passou do limite, espera esfriar 8 graus entre um quadro e outro e volta sozinho.

| Ritmo | Placa de vídeo | Processador | Descanso entre os quadros |
| --- | --- | --- | --- |
| Leve | 70 °C | 80 °C | metade do tempo do quadro |
| Normal (padrão) | 78 °C | 88 °C | não |
| Forte | 84 °C | 94 °C | não |

- Fora da tomada, para quando a bateria chega a 30%. Enquanto trabalha, pede ao Windows para não dormir.
- A temperatura da placa vem do `nvidia-smi`. A do processador vem do sensor da placa-mãe, que nem todo notebook informa: o painel avisa quando falta.
- **Não ficar parado**, na tela Fila: sem pedidos, ele faz a versão final das cenas que ainda não têm. Um pedido seu passa na frente.

**Segurança**

- Só aceita a rede local, e só aparelhos que entraram com o código. Dá para tirar um aparelho na tela PCs.
- O celular só consegue pedir uma [lista fechada de ações](scripts/painel.py). Não existe campo para comando, e uma cena colada é só dado: não aponta para arquivos nem vira código.
- A conversa entre celular e computador não é criptografada (`http`). Use só na sua Wi-Fi, nunca numa rede pública, e não abra a porta 8765 no roteador.

### Legenda, vídeo em pé e capas pelo celular

![Conferir as palavras, escolher o título, montar a capa e o resultado](docs/telas/painel-acabamento.jpg)

Na tela **Vídeos**, envie um vídeo narrado ou abra um que o estúdio já fez. O painel leva um passo de cada vez:

1. Cole o roteiro, se tiver. Os episódios do repositório já vêm preenchidos.
2. Escolha de onde vem a voz: o som do próprio vídeo ou uma gravação só da voz, com o mesmo tempo dele.
3. Confira as palavras. Onde a fala saiu diferente do roteiro, o painel avisa. Toque numa palavra para corrigir.
4. Escolha o título, o estilo, o lado da imagem e até duas capas.

Saem o vídeo deitado, o vídeo em pé e as capas, prontos para baixar. Este trabalho passa na frente dos renders, e o render interrompido volta do quadro que faltou.

Na primeira vez, o computador baixa o reconhecedor de fala (perto de 1 GB em disco, com o modelo). Ele fica em `estudio-video/ouvido`, e apagar essa pasta desfaz a instalação. A voz é ouvida no próprio computador. O vídeo, a voz e as palavras ficam em `estudio-video/acabados`, fora do repositório.

### Postar no YouTube pelo celular

![Escolher o vídeo, escrever os textos, conferir tudo, acompanhar o envio e abrir no YouTube Studio](docs/telas/painel-youtube.jpg)

_Simulação com um YouTube de mentira._

Em **Vídeos**, abra um vídeo e toque em **Postar no YouTube**. O painel vê se a conta está ligada, pergunta o vídeo, os textos, se é feito para crianças e a capa, e mostra tudo junto antes de enviar. Só o toque em **Enviar para o YouTube** manda alguma coisa.

![Os textos já preenchidos, duas capas para escolher, a troca do texto da capa e a conferência](docs/telas/painel-sugestoes.jpg)

Título, descrição, palavras de busca e duas capas **já vêm prontos**, e você muda o que quiser. Nas cenas do repositório, eles saem de [`cenas/ideias/`](cenas/ideias): ponha ali um arquivo com o nome da cena. Nos outros vídeos, saem do que é falado; se o painel ainda não ouviu o vídeo, ele oferece ouvir. Também dá para copiar um pedido, colar na IA que você usa e trazer a resposta. As imagens das capas são do próprio vídeo.

O vídeo sobe **sempre como privado**. Quem publica ou agenda é você, no YouTube Studio, e o painel dá o link. O envio não usa a placa de vídeo, então não interrompe os renders. Se a internet cair ou a janela fechar, toque em **Continuar o envio**.

A conta é ligada uma vez só, no computador: [passo a passo](docs/youtube.md). O celular nunca recebe a autorização.

### Vários computadores

![Dois computadores ajudando, na tela Agora e na tela PCs](docs/telas/painel-varios-pcs.jpg)

Outros computadores da casa aparecem no mesmo painel, com o que cada um está fazendo, a temperatura e um botão de pausar.

1. No outro computador, instale o estúdio do mesmo jeito (`git clone`, como acima).
2. Abra `ajudar.cmd`. No Linux, rode `python3 scripts/ajudar.py`.
3. Digite o endereço e o código que estão na janela do painel.

As tarefas dos outros computadores chegam pelo GitHub, não pelo painel. Daqui eles só recebem "pausar" e o ritmo, e a chave de cada um só serve para contar o que está fazendo. Se o painel sumir, eles seguem trabalhando com o próprio limite de temperatura, e a pausa vence em um minuto. Se o endereço do notebook mudar na rede, rode `ajudar` de novo.

Quando um render começa sem o painel ligado, abre uma versão que só acompanha e pausa. Ela desliga depois de 2 horas sem uso. Para não abrir, defina `ESTUDIO_PAINEL=0`.

Testes do painel, sem precisar do Blender: `python -m unittest discover tests`.

## Pedir vídeos de fora de casa, pelo GitHub

Esta parte é opcional. Para fazer vídeos em casa, o `ligar.cmd` basta.

O GitHub pode mandar o trabalho para o seu computador, por um programa chamado runner. **Nunca registre o runner num repositório público:** um estranho poderia rodar código na sua máquina. Use um repositório privado, separado deste.

1. Crie um repositório privado e copie [`runner/animate.yml`](runner/animate.yml) para `.github/workflows/animate.yml` dele. Ele baixa este estúdio sozinho.
2. No privado, abra **Settings > Actions > Runners > New self-hosted runner** e escolha **Windows**.
3. Abra o PowerShell **sem** ser como administrador, rode `cd $HOME` (ele pode abrir numa pasta do Windows onde você não pode gravar) e depois os comandos que a página mostra. O código que aparece ali é secreto: não mande para ninguém.
4. Quando perguntar se quer rodar como serviço, responda **N**. Nas outras perguntas, só aperte Enter.
5. Rode `.\run.cmd`. Com a janela aberta, o computador aceita trabalhos. Fechou a janela, parou.

Para renderizar, no privado: **Actions > Renderizar animação > Run workflow**. O MP4 fica nos artifacts da execução por 14 dias. Se falhar, a página mostra o erro e o artifact traz `erro.txt` com o traceback completo.

Deixe o computador na tomada e sem suspender durante o render. O que entrar na `main` daqui roda no computador do runner, então leia cada PR antes de aceitar.

## A equipe de 12 agentes

![Você fala com o Diretor, que distribui para onze especialistas e para em quatro pontos para o seu ok](docs/equipe.jpg)

Doze cargos para fazer um vídeo do começo ao fim, dentro do Claude Code. Você fala com o Diretor; ele pergunta, mostra o plano, distribui e confere.

1. Abra a pasta do estúdio no Claude Code, no aplicativo de computador ou no terminal.
2. Escreva `/equipe` e o seu pedido: `/equipe um vídeo de 60 segundos sobre o golpe do Pix`.
3. Na primeira vez, responda cinco perguntas. As respostas viram o cérebro do canal, que os 12 leem antes de cada peça.

Ele para e espera você em quatro pontos: o ângulo, o roteiro, os quadros de prova e o vídeo final. Ninguém publica, gasta nem envia mensagem por você.

- Os cargos ficam em [`.claude/agents`](.claude/agents), e o Diretor em [`.claude/skills/equipe`](.claude/skills/equipe/SKILL.md). É tudo texto: abra e mude.
- As [regras](equipe/REGRAS.md) valem para todos, e a [régua visual](equipe/regua-visual.md) ajuda a decidir se uma animação passa, nos dois formatos: em pé de até 60 segundos e deitado de 5 a 10 minutos.
- O cérebro, os trabalhos e os modelos aprovados ficam só no seu computador.
- **Não precisa ser o Claude.** Os cargos são texto comum, e o [`AGENTS.md`](AGENTS.md) ensina qualquer programa de IA que leia esse arquivo a trabalhar com eles. Num chat comum, copie o [`equipe/PARA-COLAR.md`](equipe/PARA-COLAR.md) inteiro e escreva o pedido no fim: é a equipe toda num texto só.
- Animação no navegador não precisa de placa de vídeo. Precisa de [Node 22.19 ou mais novo](https://nodejs.org), ffmpeg e [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache 2.0). Peça ao Técnico para instalar.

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
| `cena` | Só nas cenas de cinema: o script em `cenas/` que monta tudo no lugar dos campos acima |
| `audio` | Caminho de um arquivo do repositório, ou `null` |

Num notebook com i7-8550U e NVIDIA MX110, um quadro em 720p da cena de teste levou 6,7 s no EEVEE sem traçado de raios, 25,7 s no Cycles com a placa e 50,7 s no Cycles com o processador. Por isso o padrão é o EEVEE, agora com traçado de raios para os reflexos, o que deixa cada quadro um pouco mais lento; escolha `CYCLES` quando quiser luz e reflexos mais fiéis.

Para testar outra fluidez, escolha o FPS no pedido ou use `--fps 12`. A duração continua a mesma: 12 FPS faz metade dos quadros de 24, e o render leva cerca de metade do tempo.

`EEVEE_NEXT` vale como opção, mas no Blender 5 o nome interno virou `BLENDER_EEVEE`; o script troca sozinho. Os pedaços (`chunk_size`) rodam em sequência: servem para retomar depois de uma falha, não para acelerar.

## Prévia rápida

Comece sempre por ela: sai com metade da largura e da altura, 8 amostras e 12 FPS. Quando estiver do seu gosto, peça a final.

- No pedido pelo celular, `qualidade` já vem em **previa rapida**; troque para **final** no fim.
- No computador, acrescente `--previa`.

## Cena de cinema: os bits na fibra

![O fio de cabelo sobre a fibra de vidro, os bits dentro do núcleo, a luz chegando ao sensor e a eletricidade na placa](docs/fibra.jpg)

`specs/fibra.json` mostra um pagamento em Bitcoin dentro de um cabo de internet. Cenas assim não cabem no JSON: o campo `cena` aponta para um script do Blender em [`cenas/`](cenas/fibra.py), e o resto do caminho é o mesmo.

As medidas são reais: vidro de 0,125 mm, núcleo de 0,009 mm e, por cima, um fio de cabelo de 0,07 mm. Os pulsos escrevem `BTC` em binário. Duas licenças para dar para ver: a luz de verdade é infravermelha, e os pulsos foram encurtados e desacelerados.

## Um filme inteiro: você é o bit

![O botão enviar, o interior da fibra, a placa do computador, o nó, a rede, o minerador, os cofres e a chegada](docs/filme.jpg)

`specs/filme.json` tem 58 segundos em primeira pessoa: a câmera entra na fibra e viaja junto com o pagamento. São sete cenas num arquivo só, [`cenas/filme.py`](cenas/filme.py). O nó é o computador que confere a assinatura e o livro de contas; o minerador é a sala de máquinas que gira o segredo de um cofre; os blocos são cofres presos por correntes.

Os cortes seguem `cenas/bitcoin-tempos.json`, que sai da narração. Mudou a voz ou o texto, grave de novo, copie o `tempos.json` novo e ajuste `fim` na spec.

## Cinco minutos, um capítulo de cada vez

![A assinatura, o fundo do mar, a entrada do nó, a sala de espera, a ampulheta, a torre de blocos, o prêmio que cai pela metade e os satoshis](docs/longo.jpg)

A versão longa tem 20 capítulos. Cada um é uma spec em [`specs/longo/`](specs/longo) com a sua fala, os seus tempos e o seu áudio, então renderiza sozinho, em qualquer computador:

```
roteiro -> voz -> capitulos.py -> um render por capítulo -> juntar.py
```

| Etapa | Comando | Repete sozinha quando |
| --- | --- | --- |
| Voz | `narrar.py cenas/longo-roteiro.json som --conferir --modelo PASTA_DA_VOZ` | muda uma frase: só ela é gravada de novo |
| Som | `trilha.mjs`, `efeitos.py` e `misturar.sh` | muda a voz |
| Capítulos | `capitulos.py cenas/longo-tempos.json specs/longo SOM_INTEIRO.m4a` | muda o tempo ou o desenho de uma cena |
| Render | `estudio.py --spec specs/longo/04-mar.json --previa` | muda aquela spec |
| Montagem | `juntar.py PASTA_DOS_VIDEOS completo.mp4` | fica pronto o último capítulo |
| Ampliar | `ampliar.py completo.mp4 completo-1080p.mp4` | muda o vídeo de entrada |

O workflow [`runner/capitulos.yml`](runner/capitulos.yml) põe os capítulos numa fila. Com um PC, eles rodam um depois do outro. Com vários, cada PC livre com a etiqueta `blender` pega o próximo. Se um desligar no meio, só o capítulo dele é refeito.

### Renderizar pequeno e ampliar

![À esquerda, o quadro de 480x270 só esticado; à direita, ampliado para 1080p](docs/ampliar.jpg)

`scripts/ampliar.py` usa o [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (BSD de 3 cláusulas). Bordas e textos ficam bem mais nítidos. Letra que já nasceu borrada continua errada, então a versão final parte de 640x360 ou mais. O workflow é o [`runner/ampliar.yml`](runner/ampliar.yml).

## Episódios curtos, para quem nunca ouviu falar

![Seu Zé anota o fiado, alguém arranca a folha, a rua inteira tem uma cópia igual do caderno e a cópia mexida aparece em vermelho](docs/caderno.jpg)

`specs/episodios/01-caderno.json` tem uns 30 segundos e uma ideia só: um caderno que todo mundo confere. As regras da série:

1. Dá para entender só ouvindo e olhando. Nada depende de saber ler.
2. A situação do dia a dia vem primeiro, e o nome técnico só no fim.
3. Uma ideia por episódio, repetida na última frase.
4. Nenhuma promessa de ganho.

A cena é [`cenas/caderno.py`](cenas/caderno.py) e o texto é [`cenas/episodios/01-caderno.json`](cenas/episodios/01-caderno.json). O campo `marcas` da spec diz em que quadro cada frase começa. A spec vem sem áudio: grave o texto com a sua voz ou com `narrar.py`, acerte as `marcas` e junte o som na montagem.

Para trocar só a voz de um episódio pronto, sem renderizar de novo, use `python scripts/encaixar.py SPEC video.mp4 tempos.json som.m4a saida.mp4`. Ele acelera ou freia cada trecho para casar com a fala nova.

### Acabamento: legenda, vídeo em pé e capas

![O vídeo em pé e as capas nos dois estilos de título: folha, um papel de caderno rasgado com marca-texto, e letreiro, em letras amarelas grandes com relevo vermelho](docs/acabamento.jpg)

Com o vídeo e a voz prontos, dois comandos fazem o resto. Nada é renderizado de novo e nenhum usa placa de vídeo, então qualquer PC parado serve. No episódio 1, de 30 segundos, os dois juntos levaram menos de um minuto.

```
python scripts/legendas.py cenas/episodios/01-caderno.json voz.wav palavras.json
python scripts/acabar.py cenas/episodios/01-caderno-acabamento.json video.mp4 palavras.json pronto --tempos tempos.json
```

1. `legendas.py` ouve a voz e marca quando cada palavra é dita. A escrita vem do roteiro. Onde a fala mudou, ele avisa. Leia os avisos e corrija o `palavras.json` à mão, se precisar.
2. `acabar.py` grava na pasta `pronto` o vídeo deitado (1920x1080), o vídeo em pé (1080x1920) e cada capa nos dois formatos.

O arquivo de acabamento diz o título, os textos das capas e que parte da cena fica no centro do vídeo em pé. Faça duas ou três capas e escolha a melhor. O vídeo em pé é um recorte do deitado: na hora de criar a cena, deixe o que importa no meio.

O título e as capas têm dois estilos, no campo `estilo`: `folha` (papel de caderno rasgado, em cima na imagem) e `letreiro` (letra de placa, embaixo). O que estiver entre `*asteriscos*` sai grande.

As letras são livres para uso comercial (licença OFL, em `fontes/`): [Nunito](https://github.com/googlefonts/nunito) na legenda, Caveat Brush e Lilita One nos títulos. Não publique a voz nem o `palavras.json` de uma gravação sua neste repositório, que é aberto.

### Envio ao YouTube, sempre como privado

![Terminal com a conferência e o envio, que termina em "enviado como privado"](docs/telas/envio-youtube.jpg)

`python scripts/enviar.py FICHA.json video.mp4 --capa capa.jpg` confere título, descrição e capa. Dá para fazer tudo isso [pelo celular](#postar-no-youtube-pelo-celular). Com `--enviar` no fim, sobe como privado, e você agenda no YouTube Studio. A autorização é feita por você no seu PC e fica fora deste projeto: veja o [passo a passo](docs/youtube.md).

## Siga o dinheiro: a série de perseguição

![Doze quadros do primeiro vídeo: a mensagem no celular, os oitocentos reais, o susto, o filho na porta, o golpista, as contas e o dinheiro bloqueado](docs/pix-nove-cenas.jpg)

Em cada vídeo, a câmera persegue uma coisa por dentro do sistema. O primeiro conta um golpe do Pix em 60 segundos. A animação é uma página em 3D, filmada pelo navegador: não precisa do Blender nem de placa de vídeo. O jeito de desenhar está na [direção de arte](equipe/direcao-de-arte.md).

| Arquivo | O que é |
| --- | --- |
| [`mapa/pix-60.html`](mapa/pix-60.html) | O vídeo. As cenas seguem o começo de cada frase; ao trocar a voz, elas acompanham |
| [`mapa/estudio.js`](mapa/estudio.js) | Peças para os próximos vídeos: personagens, celular, cofre, moeda, luz e câmera |
| [`mapa/pix-gancho.html`](mapa/pix-gancho.html) | O gancho de 15 segundos que definiu o estilo |
| [`cenas/episodios/02-pix-60s.json`](cenas/episodios/02-pix-60s.json) | O texto da narração |
| [`scripts/mapa.mjs`](scripts/mapa.mjs) | Filma a página. `--partes` divide o trabalho; deixe um núcleo do processador livre |
| [`scripts/gravacao.py`](scripts/gravacao.py) | Monta a voz a partir de uma gravação de verdade e marca o tempo de cada palavra |
| [`scripts/sons.py`](scripts/sons.py) | Efeitos sonoros e volume da música, a partir de uma lista de momentos |

```
npm install three opentype.js playwright
python scripts/narrar.py cenas/episodios/02-pix-60s.json som
python scripts/sons.py mapa/pix-60-sons.json 60 som/efeitos.wav som/trilha.wav som/trilha-pronta.wav
bash scripts/misturar.sh som/voz.wav som/trilha-pronta.wav som/final.m4a som/efeitos.wav
node scripts/mapa.mjs mapa/pix-60.html som/tempos.json 60 pix.mp4 --som som/final.m4a --fps 24 --sub 4 --partes 3
```

Medido num computador de 4 núcleos, sem placa de vídeo: 1.440 quadros em 15 minutos. A gravação da voz fica fora do repositório.

## Narração e trilha

O roteiro fica em [`cenas/bitcoin-roteiro.json`](cenas/bitcoin-roteiro.json). A voz sai primeiro, e as imagens seguem os tempos dela.

```
python scripts/narrar.py cenas/bitcoin-roteiro.json som --modelo PASTA_DA_VOZ
node scripts/trilha.mjs PASTA/music/index.html 58 som/trilha.wav
python scripts/efeitos.py cenas/bitcoin-tempos.json som/efeitos.wav
bash scripts/misturar.sh som/voz.wav som/trilha.wav som/final.m4a som/efeitos.wav
```

| Voz | Onde roda | Pode vender o vídeo? |
| --- | --- | --- |
| `grave` (padrão), `media`, `leve`, `clara` | No seu computador, sem internet | Sim, avisando que a voz é gerada por máquina ([Supertonic 3, OpenRAIL-M](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE)) |
| `alex`, `santa`, `dora` | No seu computador, sem internet | Sim ([Kokoro-82M, Apache 2.0](https://huggingface.co/hexgrad/Kokoro-82M)) |
| `cadu`, `jeff` | No seu computador, sem internet | Sim, são de domínio público ([Piper](https://huggingface.co/rhasspy/piper-voices), CC0) |
| `faber` | No seu computador, sem internet | Sim, dando crédito à base Hi-Fi TTS (Piper, CC BY 4.0) |
| `antonio`, `francisca`, `thalita` | Serviço da Microsoft, pela internet | Não está claro: não há [regra pública para esse uso](https://learn.microsoft.com/answers/a/12839267). Para vender, use o plano pago do Azure |
| A sua, com `--gravadas PASTA` | Um áudio por cena, com o nome dela | Sim, é sua |

O começo de `scripts/narrar.py` diz o que instalar e de onde baixar cada voz. Com `--conferir`, um reconhecedor de fala ouve cada frase, recusa a que soar em outro idioma e fica com a melhor de até seis gravações. Os áudios de `cenas/audio/` usam as vozes `grave` (filme) e `leve` (fibra), **geradas por máquina**. Os efeitos sonoros são sintetizados por `scripts/efeitos.py`. A trilha é composta pelo [Gerador de músicas](https://github.com/digitalrobertlima/music), e a mixagem vem do [Reels Studio](https://github.com/digitalrobertlima/reels-studio): a música abaixa sozinha enquanto há fala.

## O que o Claude faz bem e onde ele falha

- **Vai bem:** cenários simples, luz, câmera, textos, objetos com movimento, ciclos e animação por fórmula.
- **Precisa da sua direção:** ritmo, enquadramento e estilo. Ele não vê o vídeo inteiro como você vê; peça quadros de prova antes do render final.
- **Ainda é fraco:** esqueleto de personagem (rigging), pesos de pele, rostos, roupas e andar natural. Para personagem, parta de um modelo já com esqueleto e de movimentos prontos, como os do Mixamo.

## Licença

[MIT](LICENSE). Use, mude e venda à vontade, mantendo o aviso de autoria.
