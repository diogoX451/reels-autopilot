# Chaves e contas: passo a passo

Você precisa de **duas chaves** no arquivo `.env`, mais o **Claude Code** com login feito. Comece com
`cp .env.example .env` e, no fim, confira tudo com:

```bash
python3 scripts/checar.py --rede
```

> **Segurança.** O `.env` está no `.gitignore` e nunca deve ir para o GitHub. Quem tem o token do Instagram consegue
> publicar na sua conta. Se uma chave vazar, gere outra (passos abaixo) e apague a antiga.

---

## 1. Instagram: `IG_ACCESS_TOKEN`

Usado para publicar Reels e carrosséis (`publicar_instagram.py`) e para ler as métricas dos seus posts (`resultados.py`).
O projeto usa a **API do Instagram com login do Instagram** (Instagram Login), a API oficial da Meta.

### 1.1 Conta profissional

No app do Instagram: **Configurações → Tipo de conta e ferramentas → Mudar para conta profissional**. Pode ser
Criador de conteúdo ou Empresa. Conta pessoal não publica pela API.

### 1.2 App na Meta

1. Entre em [developers.facebook.com](https://developers.facebook.com/) com a sua conta do Facebook e aceite os termos de
   desenvolvedor, se for o primeiro app.
2. **Meus apps → Criar app**. Escolha o caso de uso de **Instagram** (gerenciar conteúdo e mensagens do Instagram) e o
   tipo **Empresa**, se perguntado.
3. No painel do app, abra **Instagram → API setup with Instagram business login** (Configuração da API com login do
   Instagram para empresas).

### 1.3 Gerar o token

1. Em **Generate access tokens**, clique em **Add account** e entre na conta profissional do Instagram.
   - Se a conta não aparecer: **Funções do app → Funções → Testadores do Instagram**, adicione o @ da conta e aceite o
     convite no Instagram (**Configurações → Apps e sites → Convites de testador**).
2. Autorize as permissões:
   - `instagram_business_basic`: ler o perfil;
   - `instagram_business_content_publish`: publicar;
   - `instagram_business_manage_insights`: métricas dos posts (`resultados.py`).
3. Clique em **Generate token** e copie. O token começa com `IGA` e vale **60 dias**.
4. No `.env`: `IG_ACCESS_TOKEN=IGA...`

Para publicar só na **sua** conta, o app pode continuar em modo de desenvolvimento: a análise do app (App Review) só é
exigida para publicar em contas de outras pessoas.

### 1.4 Renovação

O token de 60 dias se renova sozinho: a pauta diária roda `python3 scripts/publicar_instagram.py token`, que troca o
token por um novo de mais 60 dias e grava no `.env`. A renovação só funciona com token com mais de 24 horas de vida.
Se o token vencer (por exemplo, a máquina ficou desligada por 2 meses), gere outro no painel (passo 1.3).

### 1.5 Como o vídeo chega à Meta

Pelo Instagram Login, a Meta baixa o vídeo e as imagens de uma URL pública. O `publicar_instagram.py` abre um túnel
rápido da Cloudflare (`cloudflared`, sem conta e sem custo) só durante o envio e fecha em seguida: nada fica hospedado.
Instale o `cloudflared` pelo [guia da Cloudflare](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).

### Alternativa: Facebook Login (token `EAA...`)

Se a sua conta do Instagram está ligada a uma Página do Facebook e você prefere o Facebook Login:
`IG_ACCESS_TOKEN=EAA...`, `META_APP_ID` e `META_APP_SECRET` no `.env`. Depois, `python3 scripts/publicar_instagram.py token`
troca o token curto por um de 60 dias e descobre o `IG_USER_ID` sozinho. Essa via também libera o motor viral pela API
oficial (Business Discovery): `python3 scripts/motor_viral.py` sem `--pagina`.

---

## 2. Deepgram: `DEEPGRAM_KEY`

Usado para gerar as vozes (texto em fala) e para medir o tempo de cada palavra, o que sincroniza legenda, boca e corte
de câmera. Também confere se a fala ouvida bate com o roteiro (`qa_video.py falas`).

1. Crie a conta em [console.deepgram.com](https://console.deepgram.com/). Conta nova costuma vir com crédito de teste.
2. No projeto: **API Keys → Create a New API Key**. Dê um nome (ex.: `reels-autopilot`), mantenha a permissão padrão.
3. Copie a chave: ela aparece **uma vez só**.
4. No `.env`: `DEEPGRAM_KEY=...`

Vozes em português usadas no exemplo: `flux-bianca-pt` e `flux-mateus-pt`. Outras na docstring de
`scripts/locucao_deepgram.py`. Cada Reel gasta poucos segundos de fala e de transcrição; acompanhe o uso no console.

---

## 3. Claude Code: o agente da pauta

A pauta diária roda `claude -p` (modo sem interface) com o briefing de `prompts/pauta-automatica.md`.

1. Instale: veja [docs.claude.com/claude-code](https://docs.claude.com/en/docs/claude-code/overview).
2. Rode `claude` uma vez no terminal e faça login (assinatura) ou defina `ANTHROPIC_API_KEY` no ambiente do cron
   (cobrança por uso da API).
3. Teste: `claude -p "diga ok"`.

> O agente roda com `--permission-mode bypassPermissions`: ele executa comandos sem pedir confirmação. Use uma
> máquina, usuário ou contêiner só para isso. Ele **não** pode publicar: só o `portao.py` aprova e só o cron da fila
> publica.

---

## 4. Opcionais (sem chave)

| O quê | Para quê | Como |
|---|---|---|
| Rhubarb Lip Sync | boca sincronizada com a fala | baixe em [github.com/DanielSWolf/rhubarb-lip-sync/releases](https://github.com/DanielSWolf/rhubarb-lip-sync/releases), descompacte e ponha no PATH ou em `RHUBARB=/caminho/rhubarb` no `.env`. Sem ele, a boca segue o volume. |
| Playwright | motor viral sem token (`--pagina`) | `npm i -g playwright && npx playwright install chromium` |
| Google Chrome | exportar carrossel | instale o Chrome ou aponte `CHROME_BIN` para um Chromium |
