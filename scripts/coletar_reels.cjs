// Lê páginas públicas do Instagram, sem login, e imprime JSON. Chamado por motor_viral.py --pagina.
//   node coletar_reels.cjs perfis perfil_um perfil_dois   → { perfil: [{ permalink, view_count }] | { erro } }
//   node coletar_reels.cjs reels https://www.instagram.com/reel/X/ → { permalink: { like_count, comments_count, timestamp, caption } }
// Só o que qualquer visitante vê: os 12 Reels mais recentes da grade. Uma página por vez, com pausa.
// ponytail: depende do HTML do Instagram; se a grade mudar, os perfis voltam como erro e o painel mostra.
const { chromium } = require("playwright");

const numero = (texto) => {
  const m = (texto || "").trim().toLowerCase().match(/^([\d.,]+)\s*(mil|mi|k|m)?/);
  if (!m) return null;
  if (m[2]) return Math.round(parseFloat(m[1].replace(",", ".")) * { mil: 1e3, k: 1e3, mi: 1e6, m: 1e6 }[m[2]]);
  return parseInt(m[1].replace(/[.,]/g, ""), 10);
};

if (require.main === module && process.argv[2] === "teste") {
  const assert = require("assert");
  assert.deepStrictEqual(["981", "1.138", "1,4 mil", "3,9 mi", "12K", ""].map(numero), [981, 1138, 1400, 3900000, 12000, null]);
  console.log("teste ok");
  process.exit(0);
}


(async () => {
  const [modo, ...alvos] = process.argv.slice(2);
  const navegador = await chromium.launch();
  const contexto = await navegador.newContext({
    locale: "pt-BR",
    userAgent: "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
  });
  const pagina = await contexto.newPage();
  const saida = {};
  for (const alvo of alvos) {
    try {
      if (modo === "perfis") {
        await pagina.goto(`https://www.instagram.com/${alvo}/reels/`, { waitUntil: "domcontentloaded", timeout: 60000 });
        await pagina.waitForSelector('a[href*="/reel/"]', { timeout: 15000 });
        const itens = await pagina.locator('a[href*="/reel/"]').evaluateAll((as) => as.map((a) => [a.getAttribute("href"), a.innerText]));
        saida[alvo] = itens
          .map(([href, texto]) => ({ permalink: "https://www.instagram.com/reel/" + href.split("/reel/")[1], view_count: numero(texto) }))
          .filter((r) => r.view_count);
      } else {
        await pagina.goto(alvo, { waitUntil: "domcontentloaded", timeout: 60000 });
        await pagina.waitForSelector("time", { timeout: 15000 }).catch(() => {});
        const og = (await pagina.locator('meta[property="og:description"]').getAttribute("content")) || "";
        const legenda = og.match(/: "([\s\S]*)"\.?\s*$/);
        saida[alvo] = {
          like_count: numero((og.match(/([\d.,]+\s*(?:mil|mi|k|m)?)\s*(?:likes|curtidas)/i) || [])[1]),
          comments_count: numero((og.match(/([\d.,]+\s*(?:mil|mi|k|m)?)\s*(?:comments|comentários)/i) || [])[1]) || 0,
          timestamp: (await pagina.locator("time").first().getAttribute("datetime").catch(() => null)) || "",
          caption: legenda ? legenda[1] : "",
        };
      }
    } catch (e) {
      saida[alvo] = { erro: String(e.message).split("\n")[0].slice(0, 120) };
    }
    await pagina.waitForTimeout(2500);
  }
  await navegador.close();
  console.log(JSON.stringify(saida));
})();
