# Calculadora de rituais (RS3)

Calculadora de recursos para os rituais de Necromancy do RuneScape 3. Você monta uma lista de rituais e ela calcula:

- focus, ghostly ink, ectoplasm e light sources, contando a durabilidade de cada glyph e light source (Um ou Ungael);
- a combinação de Multiply (no site e na Necromancy cape) que dá mais saída gastando menos, respeitando o seu nível e boost;
- efeitos de Alteration necklace, Underworld Grimoire, Ring of Kayazu, pumpkin masks, Modified ritualist's mask e Ritualist's outfit;
- XP (com disturbances), tempo e o nível final;
- entradas com colunas "Tenho" e "Falta", com receitas que abrem em materiais (inks, unensouled bars, candles), e as saídas separadas;
- modo Ironman, que esconde os valores em gp.

Os dados dos rituais vêm da wiki do RS3 (páginas Rituals e Glyphs e o módulo de dados da calculadora de rituais).

## Como funciona

- `app/server.py`: servidor em Python puro (sem dependências). Entrega a página, guarda o estado em `data/state.json` e atualiza os preços do GE a cada `PRICE_REFRESH_HOURS` horas (padrão 6) em `data/prices.json`.
- `app/static/index.html`: a calculadora inteira (HTML, CSS e JS num arquivo só).

Rotas: `GET /` (página), `GET /health`, `GET|PUT /api/state` (configuração e lista salvas), `GET /api/prices` (preços em cache).

## Rodar

```bash
docker compose up -d --build
```

A porta do host está no `docker-compose.yml`. Os dados ficam em `./data` (fora do Git).

## Atualizar

Depois de mudar a página ou o servidor:

```bash
docker compose up -d --build
```

## Testes

Não há testes automatizados. Para conferir, abra a página pela porta local, monte uma lista e veja se o estado continua depois de recarregar.
