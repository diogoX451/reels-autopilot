# reels-autopilot

Piloto automático de Reels e carrosséis para o Instagram. Todo dia ele:

1. descobre o que viralizou no seu nicho e o que deu certo nos **seus** posts;
2. escreve o próximo **episódio de uma série**, com personagens 3D que falam, piscam e mudam de expressão;
3. gera a voz, renderiza no Blender, monta o Reel no Remotion e cria o carrossel do dia;
4. passa tudo por um **portão** de qualidade e variedade;
5. publica sozinho, no horário, pela API oficial do Instagram.

Feito em Python, Blender e Remotion, com o Claude Code como roteirista e produtor. Licença MIT.

![Quadros do Reel de exemplo](docs/exemplo-reel.jpg)

![Carrossel de exemplo](docs/exemplo-carrossel.jpg)

```
 07:00  motor_viral.py ──► virais do nicho (× mediana de cada perfil)
        resultados.py  ──► métricas reais dos seus posts (tempo médio, alcance, salvos)
             │
             ▼
        agente (claude -p + prompts/pauta-automatica.md)
          roteiro do episódio ─► voz (Deepgram) ─► Blender ─► Remotion ─► QA
          carrossel do dia ─► PNGs 4:5
             │  põe na fila.json
             ▼
        portao.py ──► 8 regras; aprova e agenda (12:00 Reel, 18:00 carrossel)
             │
 */15   publicar_instagram.py fila ──► Instagram
```

## O que vem pronto

- **Personagens 3D de demonstração** (Lia e Beto) com rosto completo: pálpebras, íris que miram o mesmo ponto,
  sobrancelhas, 8 emoções e boca com shape keys sincronizada pela fala (Rhubarb Lip Sync). Tudo ajustável em
  `blender/rosto.json`, com prévia em `python3 scripts/rosto_folha.py`.
- **Personagens novos sem código:** uma entrada em `rosto.json` com `"base"` e só o que muda. Exemplo: `nico`.
- **Série:** `serie.json` guarda premissa, arco da temporada, personagens, episódios e fios abertos. Cada Reel retoma o
  gancho do anterior e deixa um novo.
- **4 cenários** (mercearia, cozinha de madrugada, refeitório de escola, repartição) e **19 efeitos 3D** (confete,
  luz dramática, carimbo, barra que sobe, linha do tempo, vista explodida, relógio, balão de fala…).
- **Motor viral:** acha os Reels que passaram de 3× a mediana do próprio perfil, nos perfis do seu nicho.
- **Portão com 8 regras:** QA técnico (formato, volume, tela preta, fala ouvida × roteiro, movimento), variedade de
  cenário e efeito, gancho e CTA que não se repetem, foco em valor sem promessa, quadro 1 diferente dos anteriores e
  continuidade da série.
- **Carrossel** em HTML exportado em PNG, com as cores e o logo da sua marca.

## Requisitos

Linux ou macOS, Python 3.10+, Node 20+, ffmpeg, [Blender](https://www.blender.org/download/) (testado no 5.2; GPU
recomendada), `cloudflared`, Claude Code e Google Chrome. Opcionais: Rhubarb Lip Sync e Playwright.

## Instalação

```bash
git clone https://github.com/diogoX451/reels-autopilot.git
cd reels-autopilot
npm install
python3 -m pip install pillow
python3 scripts/sons.py            # gera trilha e efeitos sonoros (sem direitos de terceiros)
cp .env.example .env               # preencha: docs/CHAVES.md
python3 scripts/checar.py --rede   # diz o que falta
```

Depois edite **`marca.json`**: nome, nicho, público, o que o produto faz de verdade, cores, logo (em `public/`),
perfis de referência do nicho e horários. E reescreva **`serie.json`** com a premissa da sua série.

**Chaves:** o passo a passo de cada uma, com links, está em [docs/CHAVES.md](docs/CHAVES.md). São duas: o token do
Instagram (`IG_ACCESS_TOKEN`) e a chave do Deepgram (`DEEPGRAM_KEY`), mais o login do Claude Code.

## Primeiro Reel, à mão

O exemplo em `roteiros/exemplo/` e `blender/planos/exemplo-v1.json` mostra o formato de tudo.

```bash
python3 scripts/locucao_deepgram.py exemplo roteiros/exemplo/v1/locucao.json        # voz + tempos
blender -b -P blender/render3d.py -- blender/planos/exemplo-v1.json --rascunho --quadros 1,200,400   # conferir
blender -b -P blender/render3d.py -- blender/planos/exemplo-v1.json                  # render completo
npx remotion render remotion/index.tsx Reel out/exemplo-v1.mp4 --props='{"plano":"exemplo-v1"}'
python3 scripts/qa_video.py normalizar out/exemplo-v1.mp4                           # -> out/exemplo-v1-pub.mp4
# escreva a legenda em out/exemplo-v1-legenda.txt e faça um ensaio (sem --publicar, nada é enviado):
python3 scripts/publicar_instagram.py reel out/exemplo-v1-pub.mp4 out/exemplo-v1-legenda.txt
```

Carrossel: `python3 carrossel/exportar.py carrosseis/exemplo/v1/conteudo.json`.

## Ligar o piloto automático

```bash
crontab -e
```

```cron
0 7 * * *    /caminho/reels-autopilot/scripts/pauta_automatica.sh >> /caminho/reels-autopilot/pauta.log 2>&1
*/15 * * * * cd /caminho/reels-autopilot && python3 scripts/publicar_instagram.py fila >> fila.log 2>&1
```

O que o portão reprova fica em `fila.json` com `"aprovado": false` e o motivo em `"reprovado"`. Para revisar antes de
ir ao ar, deixe só a primeira linha do cron e publique à mão.

## Personalizar

| Quero mudar | Onde |
|---|---|
| marca, cores, logo, nicho, horários | `marca.json` |
| história, personagens da série | `serie.json` |
| rosto, emoções, boca, personagem novo | `blender/rosto.json` + `python3 scripts/rosto_folha.py <nome>` |
| corpo e poses | `blender/personagens.py` (`ESTILOS`, `POSES`) |
| cenário novo | `blender/cenarios.py` (siga a marcação de palco do topo) |
| efeito 3D novo | `blender/efeitos.py` (`EFEITOS`) |
| textos na tela, fontes | `remotion/Reel.tsx` |
| regras de qualidade | `scripts/portao.py` (`python3 scripts/portao.py teste`) |
| o que o agente faz | `prompts/pauta-automatica.md` |

## Segurança e limites

- O agente roda sem pedir confirmação (`bypassPermissions`). Use máquina, usuário ou contêiner dedicado.
- `.env` nunca vai para o git. Token vazado: gere outro e apague o antigo.
- O portão mede arquivo e texto; não confere fatos. Revise as fontes que o agente cita.
- O motor viral em `--pagina` lê só o que qualquer visitante vê, uma página por vez. Respeite os termos de uso do
  Instagram; a via oficial é a API (Business Discovery, com Facebook Login).
- Personagens são fictícios e as vozes são sintéticas: o aviso já vai no cartão final (`marca.json` → `aviso`).

## Créditos e licenças

- Código deste repositório: [MIT](LICENSE).
- [Remotion](https://www.remotion.dev/) tem licença própria: gratuito para pessoas e equipes pequenas; empresas
  maiores precisam de licença. Veja [remotion.dev/license](https://www.remotion.dev/license).
- [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync) (MIT), de Daniel Wolf.
- `scripts/audit_motion.py` vem da skill [blender-video-layers](https://github.com/diogoX451/skills) (MIT).
