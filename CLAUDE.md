# reels-autopilot: instruções para agentes

- O fluxo diário está em `prompts/pauta-automatica.md`. Siga-o também quando o pedido for "faça um Reel".
- Configuração da marca: `marca.json`. História: `serie.json`. Rosto e personagens: `blender/rosto.json`.
- Nunca grave, imprima ou faça commit de credenciais (`.env`). Leia-as só pelos scripts.
- Nunca rode `scripts/publicar_instagram.py` com `--publicar` nem mude `aprovado`/`quando` em `fila.json`: quem aprova
  é `scripts/portao.py`.
- Não sobrescreva peças existentes: versão nova é `<tema>-v2`.
- Todo fato ou número na peça precisa de fonte confiável conferida no dia, com a data. Sem fonte, não entra.
- Antes de entregar: `python3 scripts/portao.py conferir out/<id>-pub.mp4` (ou `carrosseis/<tema>/vN`).
- Testes rápidos: `python3 scripts/portao.py teste`, `python3 scripts/motor_viral.py --demo`,
  `python3 scripts/qa_video.py teste`, `python3 scripts/conferir_3d.py --teste`, `python3 blender/motion.py`.
