#!/usr/bin/env bash
# Pauta automática diária: lê os virais do nicho e os seus resultados, um agente (Claude Code) produz um Reel e um
# carrossel e os põe na fila; o portão decide o que vai ao ar e agenda. Quem publica é outro cron (publicar_instagram.py fila).
#
#   0 7 * * *    /caminho/reels-autopilot/scripts/pauta_automatica.sh >> /caminho/reels-autopilot/pauta.log 2>&1
#   */15 * * * * cd /caminho/reels-autopilot && python3 scripts/publicar_instagram.py fila >> fila.log 2>&1
#
# ATENÇÃO: o agente roda com --permission-mode bypassPermissions (sem pedir confirmação). Rode numa máquina, usuário
# ou contêiner dedicado, sem acesso a nada que você não queira arriscar. O agente não pode publicar (--disallowedTools);
# só o portão aprova, e só o cron da fila publica.
set -u
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
cd "$RAIZ"

echo "== $(date '+%F %T') pauta automática"
python3 scripts/motor_viral.py --pagina || echo "Motor viral falhou; o agente usa o último relatório."
python3 scripts/resultados.py || echo "Resultados não vieram; o agente usa o último motor-viral/resultados.md."

copia="$(mktemp)"; cp fila.json "$copia"
timeout 3h claude -p "$(cat prompts/pauta-automatica.md)" \
  --permission-mode bypassPermissions --disallowedTools "Bash(*--publicar*)" < /dev/null | tail -20

# Portão: quem aprova é o script, não o agente. Peça que passa vai para o próximo horário livre (marca.json).
python3 scripts/portao.py "$copia"
rm -f "$copia"
python3 scripts/publicar_instagram.py token || echo "Token não renovou; ele vence 60 dias depois da última renovação."
echo "== $(date '+%F %T') fim"
