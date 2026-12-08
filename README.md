# rs3-tools

Calculadoras e ferramentas para RuneScape 3, num servidor só (na tela, "RS3 Utilitários"). A página inicial lista os módulos e uma barra no topo leva de um para outro. Cada módulo guarda a própria configuração no navegador de quem usa; os botões Exportar e Importar da barra levam a configuração de um navegador para outro.

## Módulos

### Rituais

Calculadora de recursos para os rituais de Necromancy. Você monta uma lista de rituais e ela calcula:

- focus, ghostly ink, ectoplasm e light sources, contando a durabilidade de cada glyph e light source (Um ou Ungael);
- a combinação de Multiply (no site e na Necromancy cape) que dá mais saída gastando menos, respeitando o seu nível e boost;
- efeitos de Alteration necklace, Underworld Grimoire, Ring of Kayazu, pumpkin masks, Modified ritualist's mask e Ritualist's outfit;
- XP (com disturbances), tempo e o nível final; o nick fica salvo e o botão Sincronizar traz o XP atual de Necromancy dos hiscores oficiais (o nível sai da tabela de XP);
- entradas com colunas "Tenho" e "Falta", com receitas que abrem em materiais (inks, unensouled bars, candles), e as saídas separadas;
- desenho do ritual site no formato do jogo, montado ritual a ritual da lista: reaproveita os glyphs que já estão lá e, quando falta espaço, substitui o que vai demorar mais para ser usado de novo;
- "Site atual no jogo": os glyphs já desenhados e a durabilidade de cada um entram no cálculo, e o site do fim da lista pode virar o novo site atual;
- modo Ironman, que esconde os valores em gp.

Os dados dos rituais vêm da wiki do RS3 (páginas Rituals e Glyphs e o módulo de dados da calculadora de rituais).

### Base camp

Planejador de workers do Anachronia base camp. Você informa os tiers do Town Hall, Storehouse, Sleeping Quarters e Command Centre, o estoque de cada recurso e as construções que quer fazer (base camp, bait boxes, deposit boxes, Storm Barn, pens do Dinosaur Farm, estações do Dream of Iaia ou uma meta personalizada). Ele mostra:

- quantos workers colocar em cada recurso para terminar no menor tempo (cada worker junta 60 por hora, entregues de 10 em 10 minutos), o tempo de cada recurso e a previsão de término;
- o que fazer com os workers que sobram (nos recursos da construção, livres ou todos num recurso);
- requisitos de cada construção e aviso quando o custo passa da capacidade do Storehouse.

Custos e requisitos vêm da wiki do RS3 (página do Anachronia base camp e o módulo da calculadora de workers). Os ícones dos recursos são os da wiki, em `app/modules/basecamp/img/`.

Depois de colocar os workers no jogo, o botão **Travar** guarda a hora e a distribuição: a previsão de término deixa de andar e embaixo de cada recurso do estoque aparece o estimado de agora. Ao destravar, dá para manter o estoque digitado ou usar o estimado. Enquanto está travado, se com o estoque estimado outra distribuição terminar pelo menos 30 minutos antes, aparece um aviso com o tempo que dá para ganhar e quantos workers colocar em cada recurso.

### Checklist

Lista de itens para juntar. A busca procura nos itens do GE pelo nome em inglês ou em português e mostra o ícone oficial do jogo e o preço (quando o ícone oficial vem vazio, usa o da RuneScape Wiki). Itens fora do GE entram sem ícone. Para cada item: quanto precisa, quanto tem (o "ok" preenche com o que precisa), quanto falta e o custo do que falta no preço do GE. Os campos aceitam `10k`, `2,5m` e `1b`, e Preciso e Tenho aceitam contas simples (`28+28`, `3*500`, `10k-250`). No Tenho, uma soma ou subtração sobre o que já tem (`507+10`, ou só `+10` / `-3`) vira um atalho embaixo do campo: clicar nele repete a conta. Em "+ ingrediente" dá para montar a receita de um item, com até 5 níveis: cada ingrediente tem a quantidade por unidade do item de cima, e o quanto precisa sai do que ainda falta dele. Item com receita tem o custo somado pelos ingredientes. As receitas ficam guardadas no navegador (e vão junto no Exportar): ao adicionar de novo um item, os ingredientes vêm juntos. As receitas dos frames do Fort Forinthry (frame → 3 refined planks → 4 planks cada) já vêm prontas. A opção Ironman troca os preços do GE por um preço digitado em cada item.

### Rotina

Painel das atividades repetíveis, separadas em Diário, Semanal, Mensal e Shop runs. Clicar numa atividade marca como feita (fica verde, com a hora) e ela volta a ficar pendente sozinha no reset do jogo:

- diário às 00:00 UTC, semanal na quarta às 00:00 UTC e mensal no dia 1º às 00:00 UTC; as shop runs seguem o reset semanal;
- cada grupo mostra quantas já foram feitas, quanto falta para o próximo reset (no fuso do navegador) e um botão para desmarcar tudo;
- o Thalmund's Wares só pode ser marcado na quarta (UTC); no resto da semana fica apagado com a contagem até abrir;
- o cadeado no canto do card marca uma atividade que você ainda não liberou no jogo: ela fica apagada, não pode ser marcada e sai da contagem do grupo;
- o (i) ao lado do nome mostra os requisitos da atividade (quests, níveis), tirados da wiki;
- cada atividade tem uma anotação livre, editada num modal, e um link para a página da wiki.

A lista de atividades fica no começo do script de `app/modules/rotina/index.html` (`ACTS`).

### Calculadoras

Calculadoras de skills, uma por aba, com o ícone da skill (as imagens da wiki, inclusive as dos itens fora do GE, ficam em `app/modules/calculadoras/img/`) e o método (por enquanto, Firemaking com bonfire). Em vez de um item só do nível atual até a meta, monta uma escadinha de passos: do 10 ao 15 com tal tronco, do 15 ao 35 com outro, e assim por diante.

- Nick com o botão Sincronizar (puxa o XP atual da skill dos hiscores), XP e nível atuais, XP e nível da meta. Preencher o XP acerta o nível, e preencher o nível usa o XP do começo dele.
- A escolha automática de cada passo pode ser a de mais XP por item (o padrão) ou a mais barata (menor gp por XP, pelo preço do GE). Um passo novo começa quando libera um item que muda essa escolha.
- Em cada passo dá para trocar o item ou o nível em que ele termina. Os passos anteriores ficam fixos e os seguintes se refazem a partir dali. "Refazer automático" desfaz as escolhas.
- Boosts: avatar do clan, equipamento da skill (em Firemaking, Flame gloves e Ring of fire), outros boosts em % e bonus XP guardado (dobra o que você ganha até acabar).
- O total junta a quantidade e o custo de cada item, e "Mandar para o Checklist" soma esses itens no Checklist do mesmo navegador.
- Itens fora do GE (Blisterwood, Curly root, Driftwood...) não entram na escolha automática, só à mão.
- A opção Ironman troca os preços do GE pelos digitados na seção "Preços do Ironman", que lista todos os itens da skill (começam em 0). Os preços ficam salvos por item, valem em todas as abas e vão junto para o Checklist.

- Método de cálculo do XP: **Estimativa** (o padrão) ou **Wiki**. Na Wiki, o XP de cada item é fixo, como na calculadora da wiki (`Module:Skill calc/<Skill>/data`). Na Estimativa, o XP sobe com o nível da skill, e a escadinha calcula nível a nível. Em Firemaking (bonfire), o XP do tronco sobe cerca de 0,73% do valor base por nível, a partir do XP no nível exigido. Esse valor vem de medições no jogo quando existem (Logs, Willow, Maple, Yew). Para os outros troncos, vem da coluna "Bonfire (1 player)" da página Bonfire da wiki, tratada como medida 5 níveis acima do exigido, porque nos troncos medidos a tabela ficou acima do valor no nível exigido. As medições ficam nos dados da skill (`ini`) e podem ser acrescentadas conforme aparecerem.

O XP de cada item vem dos dados da calculadora da wiki (`Module:Skill calc/<Skill>/data`). Skill nova entra como mais uma entrada em `SKILLS`, no começo do script de `app/modules/calculadoras/index.html`.

## Como funciona

- `app/server.py`: servidor em Python puro (sem dependências). Entrega as páginas, consulta os hiscores (até `HISCORE_LIMIT` consultas por minuto por IP, padrão 10, com cache de 1 minuto por nick) e guarda os preços de todos os itens do GE (com id e nome em português) em `data/prices.json`. Os ícones oficiais dos itens são baixados na primeira vez que alguém pede e ficam em `data/icons/`. Os preços só são atualizados pelo botão "Atualizar preços" (no máximo uma vez a cada `PRICE_COOLDOWN` segundos, padrão 180), ou uma vez ao subir o servidor se ainda não houver cache.
- `app/static/`: página inicial (`index.html`) e o que é comum a todos os módulos: `shared.css` (cores e barra de navegação) e `shared.js` (monta a barra a partir da lista de módulos, cuida de Exportar/Importar e oferece `wikiLink(página, texto)` e `wikiUrl(página)` para nomes de itens virarem links para a wiki do RS3).
- `app/modules/<módulo>/`: um módulo por pasta, servido em `/<módulo>/`. Tem um `index.html` e um `module.json` com `nome`, `descricao`, `ordem` e, se precisar, `apelidos_ge` (nome usado na página → nome no GE, para ter preço com outro nome).

Rotas: `GET /` (página inicial), `GET /health`, `GET /api/modules` (lista de módulos), `GET /api/hiscore?player=<nick>` (skills do jogador nos hiscores oficiais do RS3), `GET /api/prices` (preços em cache e segundos até poder atualizar de novo, também em `/<módulo>/api/prices`), `POST /api/prices/refresh` (atualiza os preços se o intervalo mínimo já passou), `GET /api/items?q=<texto>` (busca itens do GE em inglês ou português) e `GET /api/items?ids=<id,id>` (preço atual dos itens), `GET /api/icon/<id>.gif` (ícone oficial do item, ou o PNG da RuneScape Wiki quando o oficial vem vazio).

## Novo módulo

1. Crie `app/modules/<nome>/` (letras minúsculas, números e hífen) com `index.html` e `module.json`.
2. No `index.html`, inclua `/shared.css` no `<head>` e `<script src="/shared.js"></script>` logo no começo do `<body>`.
3. Guarde a configuração no `localStorage` com uma chave própria e coloque essa chave em `<body data-store="chave">` (opcional: `data-store-req="campo"`, um campo que precisa ser lista no arquivo importado) para ganhar Exportar/Importar na barra. Para preços, `fetch('api/prices')`.
4. Use `wikiLink()` nos nomes de itens, rituais e construções que aparecem na tela (menos onde o elemento já é clicável por outro motivo).
5. Rode `docker compose up -d --build`. O módulo aparece na página inicial e na barra.

## Rodar

```bash
docker compose up -d --build
```

A porta do host está no `docker-compose.yml`. O cache de preços fica em `./data` (fora do Git).

## Atualizar

Depois de mudar a página ou o servidor:

```bash
docker compose up -d --build
```

## Testes

Não há testes automatizados. Para conferir, abra a página pela porta local, abra cada módulo pela página inicial e veja se a configuração continua depois de recarregar e se Exportar/Importar devolve o mesmo estado.
