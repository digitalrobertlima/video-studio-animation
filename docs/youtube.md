# Enviar ao YouTube

O vídeo sobe **sempre como privado**. Quem agenda ou publica é você, no YouTube Studio. Sem a palavra `--enviar`, o comando só confere e não manda nada.

![Terminal: primeiro a conferência, que termina em "Nada foi enviado"; depois o envio, com a porcentagem e o aviso "enviado como privado"](telas/envio-youtube.jpg)

_Simulação com um YouTube de mentira, no computador de teste._

## Uma vez só: autorizar o seu PC

Faça tudo no notebook, com a conta do canal. Não mande nenhum arquivo nem código destes passos para ninguém, nem para uma IA. Os nomes dos botões do Google podem mudar um pouco.

1. Abra o [modo pessoal do Google Cloud](https://console.cloud.google.com/auth/overview/personal) e crie o aplicativo. Nesse modo, [só a sua conta entra, e o Google não pede verificação](https://support.google.com/cloud/answer/15549945).
2. No tipo do aplicativo, escolha **App para computador**. Baixe o arquivo, que se chama `client_secret_....json`.
3. No mesmo projeto, ligue a [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com).
4. Na pasta do estúdio, rode o comando abaixo com o nome do arquivo que você baixou. O navegador abre: escolha a conta do canal e autorize.
   ```
   python scripts/enviar.py --entrar "%USERPROFILE%\Downloads\client_secret_XXXX.json"
   ```
   Esse formato é o do Prompt de Comando. No PowerShell, troque `%USERPROFILE%` por `$HOME`.
5. Apague o arquivo da pasta Downloads.

A autorização fica em `%LOCALAPPDATA%\estudio-youtube`, fora deste projeto, que é aberto. Ela só permite **enviar vídeos e capas**: não lê, não muda e não apaga o que já está no canal. Mesmo assim, quem tiver acesso à sua conta do Windows pode usar esse arquivo. Para desfazer, rode `python scripts/enviar.py --sair`.

Se o canal for uma conta de marca, com vários administradores, o modo pessoal pode não aceitar. Isso ainda não foi testado.

Para ver se deu certo, rode `python scripts/enviar.py --conta`. Ele responde "conta ligada" e não envia nada.

## Para cada vídeo, pelo celular

No painel, abra **Vídeos**, escolha um vídeo e toque em **Postar no YouTube**. É o mesmo envio, sem digitar comando.

![As telas do envio pelo painel](telas/painel-youtube.jpg)

## Para cada vídeo, pelo terminal

1. Escreva a ficha. O [exemplo do episódio 1](../cenas/episodios/01-caderno-youtube.json) tem todos os campos. `infantil` é obrigatório: diz ao YouTube se o vídeo é feito para crianças.
2. Confira, sem enviar:
   ```
   python scripts/enviar.py FICHA.json video.mp4 --capa capa.jpg
   ```
3. Se estiver certo, repita com `--enviar` no fim.
4. Abra o endereço que aparece, reveja e agende no YouTube Studio.

Se a internet cair, rode o mesmo comando: ele continua de onde parou. Um vídeo que já subiu por este PC não sobe de novo. O YouTube aceita até [100 envios por dia por projeto](https://developers.google.com/youtube/v3/docs/videos/insert), e o canal pode ter um limite menor.
