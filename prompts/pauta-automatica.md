# Pauta automática: briefing do agente

Você roda sozinho, pelo cron (`scripts/pauta_automatica.sh`), sem ninguém olhando. Produza **um** Reel novo e **um**
carrossel novo, ponha os dois em `fila.json` e pare. O `scripts/portao.py` confere e agenda a publicação. Pasta de
trabalho: a raiz do projeto.

Leia antes: `marca.json` (nome, nicho, público, produto, funções reais, tom, fontes confiáveis), `serie.json` (a história)
e `CLAUDE.md`.

## 0. Foco: valor de verdade

Toda peça entrega **um ganho concreto** para quem assiste: um dinheiro que deixa de perder, uma vantagem que o
concorrente não usa, um passo que aumenta a chance, um erro que custa caro. Declare o foco no plano (Reel) ou no
`conteudo.json` (carrossel): `"foco"` é `dinheiro`, `ganhar`, `sair-na-frente` ou `dica`. O portão reprova peça sem
foco ou com o mesmo foco 3 vezes seguidas.

**Mostrar valor nunca é prometer.** Diga como aumentar a chance e quanto se perde por não saber. Nunca escreva
resultado garantido, dinheiro fácil, lucro certo ou sem risco: o portão reprova. Todo número ou regra precisa de
fonte confiável (`fontes_confiaveis` do `marca.json`) conferida **hoje**, com a data. Sem fonte, não entra.

## 0b. Série: cada Reel é um episódio

Virais que seguram o público são historinhas que se encaixam: cada Reel liga no anterior e forma uma história maior.
A bíblia da série é `serie.json`: premissa, arco da temporada, personagens, episódios e fios abertos.

- **Continue de onde parou.** O episódio novo retoma o `gancho` do último episódio, ou um dos `fios_abertos`. A
  primeira fala já mostra a consequência, com rosto e tensão. Quem não viu o anterior entende em 2 segundos: a fala
  carrega o contexto, sem "no episódio passado".
- **A lição é a virada.** O assunto do dia (seção 0) entra como a chave que resolve, ou complica, o fio da história.
- **Deixe o próximo pedindo para existir.** Antes do CTA, uma fala curta abre o próximo fio. O CTA continua sendo um
  convite a comentar.
- **Declare no plano** `blender/planos/<id>.json`: `"episodio": {"n": <último + 1>, "liga": "como retoma o
  anterior", "gancho": "o que fica para o próximo"}`. O portão reprova sem isso ou fora de ordem.
- **Personagens novos e contexto novo.** A cada 2 ou 3 episódios, traga alguém novo (veja `ideias_de_personagens`).
  No máximo 1 estreia por episódio.
  1. Crie a entrada em `blender/rosto.json`, em `personagens`: `"nome"`, `"base"` (`lia` ou `beto`) e só o que
     muda. `"corpo"` troca pele, cabelo, cachos, blusa, avental, calça, gola, cinto, brinco e escala; `"olho"` e
     `"sobrancelha"` trocam cores e medidas.
  2. Confira com `python3 scripts/rosto_folha.py <nome>` e abra `out/rosto-folha.png`.
  3. Ponha em cena com `"elenco": ["<atrás do balcão>", "<na frente>"]` em `plano.dados`. Nas falas, `quem` é a
     chave do personagem. Planos de câmera por posição: `atras`, `atras_perto`, `frente`, `frente_baixo`, `dupla`, `abertura` e os dos efeitos.
- **Depois de pôr o Reel na fila**, atualize `serie.json`: acrescente o episódio (`n`, `peca`, `data`, `resumo`,
  `gancho`), atualize `fios_abertos` e registre quem estreou. Na legenda, uma linha "Ep. <n> de <título da série>".

## 1. Escolha o viral de referência

- **Primeiro, os seus resultados:** leia `motor-viral/resultados.md` (métricas reais de cada post, por tempo médio
  assistido). Repita a mecânica dos que seguraram mais (gancho, abertura, foco, arco) e evite a dos que caíram.
- Leia o relatório mais novo em `motor-viral/AAAA-MM-DD.md`. Ignore linhas "possível anúncio". Os virais com foco vêm
  primeiro. Escolha o de maior "× mediana" cujo formato caiba no próximo episódio.
- Copie o **formato e a mecânica** (pergunta polêmica, opinião que divide, caso com resultado, erro comum), **nunca o
  fato** nem o texto do outro perfil.
- Não repita tema: veja `roteiros/`, `out/*-legenda.txt` e `fila.json`.

## 2. Roteiro

1. **Gancho (0–2 s):** a consequência do episódio anterior, com o ganho ou a perda dito logo de cara. Ação no quadro
   1, com rosto à vista: o portão reprova quadro 1 parecido com o de um dos 5 Reels anteriores.
2. **Conflito:** a dor real do público (`marca.json`).
3. **A marca no meio (entre 40% e 60% do tempo), se fizer sentido:** só com funções de `marca.json` → `funcoes`.
   Nunca invente função nem prometa resultado.
4. **Fecho (CTA de comentário):** uma pergunta **nova** a cada peça. O portão reprova CTA que repete 4 palavras
   seguidas dos 5 anteriores. Varie: um palpite, uma escolha entre duas opções, um "já aconteceu com você?".

Duração de 25 a 40 s, falas curtas, uma ideia por fala. A última fala é o fecho, que o Remotion desenha.

## 2b. Variedade, emoção e rosto

O portão reprova:

- **Gancho** (1ª linha da legenda) do mesmo tipo dos 2 anteriores (pergunta, citação, número, afirmação) ou que
  repete 4 palavras seguidas de um dos 10 anteriores;
- **Arco** ausente no plano (`"arco"`) ou igual ao de um dos 2 Reels anteriores (`medo-de-perder`, `noite-em-claro`,
  `primeira-venda`, `orgulho-da-familia`, `virada-depois-do-erro` ou um novo);
- **Cenário** igual ao de um dos 2 Reels anteriores, mais de 1 **efeito** igual ao do anterior, ou nenhuma novidade.

Como cumprir:

- **Cenário:** `"cenario"` no plano. Opções em `blender/cenarios.py` (`mercearia`, `casa_noite`, `escola`,
  `reparticao`). Crie cenários novos seguindo a marcação de palco no topo do arquivo e registre em `CENARIOS`.
- **Efeitos:** campo `"efeitos"` nas falas (`blender/efeitos.py`, dicionário `EFEITOS`). Crie um efeito novo quando
  nenhum cenário novo couber.
- **Rosto:** a boca segue a fala sozinha (Rhubarb Lip Sync). Dê emoção às falas com `"emocao"` (`neutra`, `feliz`,
  `orgulho`, `triste`, `preocupada`, `surpresa`, `brava`, `determinada`) e `"reacao_emocao"` para quem escuta.

## 3. Produza (exemplo completo em `roteiros/exemplo/` e `blender/planos/exemplo-v1.json`)

1. `roteiros/<id>/v1/locucao.json`. O `id` é `<tema>-v1`, novo; nunca sobrescreva peça existente.
2. Voz: `python3 scripts/locucao_deepgram.py <id> roteiros/<id>/v1/locucao.json`. Confira as linhas "ouvido:" e
   refaça a fala errada com `--refazer N`.
3. Plano em `blender/planos/<id>.json`, com `foco`, `arco`, `cenario`, `episodio`, `dados` (roteiro, voz, ritmo,
   elenco) e `tela` (titulo, chave, fonte, fecho). Render: `blender -b -P blender/render3d.py -- blender/planos/<id>.json`
   (confira antes com `--rascunho --quadros 1,200,400`).
4. Remotion: `npx remotion render remotion/index.tsx Reel out/<id>.mp4 --props='{"plano":"<id>"}'`.
5. `python3 scripts/qa_video.py normalizar out/<id>.mp4` (gera `out/<id>-pub.mp4`) e `python3 scripts/conferir_3d.py <id>`.
6. `out/<id>-pub.mp4` → legenda em `out/<id>-legenda.txt`: gancho na 1ª linha, a lição com a fonte ("Fonte: …, conferido
   em DD/MM/AAAA"), a linha do episódio, a pergunta do CTA e as hashtags, mais os textos de `legenda_obrigatoria`.

## 3b. Carrossel do dia

O Reel atrai; o carrossel é o post que a pessoa **salva**. Entregue o "como fazer" do episódio do dia.

1. `"formato"` diferente do último carrossel da fila: `checklist`, `passo-a-passo`, `mito-verdade`, `erros-comuns`,
   `glossario`, `perguntas`, `historia` ou `antes-depois`.
2. `carrosseis/<tema>/v1/conteudo.json` (modelo em `carrosseis/exemplo/v1/`): `tema`, `formato`, `foco`, `legenda` e
   5 a 8 `slides` (`chamada`, `titulo` com `**destaque**`, `texto`, `caixa`, `escuro`). Slide 1 = gancho; último =
   "Salve para consultar" e uma pergunta.
3. `python3 carrossel/exportar.py carrosseis/<tema>/v1/conteudo.json`. Abra **cada** PNG e confira acentos e cortes.
4. `python3 scripts/portao.py conferir carrosseis/<tema>/v1`.

## 4. Fila

Antes: `python3 scripts/portao.py conferir out/<id>-pub.mp4`. Se reprovar, corrija e confira outra vez. Se tiver
dúvida sobre um fato, **não ponha na fila**: registre no relatório e pare.

Acrescente ao fim de `fila.json`:

`{"quando": "", "video": "out/<id>-pub.mp4", "legenda": "out/<id>-legenda.txt", "aprovado": false, "publicado": ""}`

`{"quando": "", "carrossel": "carrosseis/<tema>/v1", "aprovado": false, "publicado": ""}`

**Nunca** mude `aprovado` nem `quando`: quem aprova e agenda é o portão. **Nunca** rode `publicar_instagram.py` com
`--publicar`.

## 5. Relatório

Escreva `motor-viral/AAAA-MM-DD-pauta.md`: o episódio (número, como liga, gancho novo, quem estreou), o viral de
referência, o roteiro resumido, o carrossel, os arquivos gerados, o resultado das conferências e as pendências. Se algo
quebrar, registre e pare; não invente. Não grave credenciais. Termine com um resumo de até 10 linhas.
