# 00. Aquecimento SQL — Relembrando do Zero (Base para o Avançado)

Se faz bastante tempo que você não escreve SQL, **comece por aqui**. Este módulo reconstrói a base passo a passo usando exatamente as tabelas do nosso **Lab SQL Server** para que você possa testar tudo na prática e chegar seguro nos tópicos avançados.

---

## 1. Como um Banco Relacional Funciona (em 2 minutos)

Imagine uma coleção de **planilhas conectadas entre si**:
- **Tabela** = uma planilha sobre um assunto (ex.: `Clientes`, `Pedidos`, `Produtos`).
- **Linha (registro)** = um item individual (ex.: a cliente Ana Paula, ou o pedido `105`).
- **Coluna (campo)** = uma característica daquele item (ex.: `Nome`, `Email`, `ValorTotal`).
- **Chave Primária (`PK` — Primary Key)** = o "RG único" de cada linha (ex.: `ClienteId` na tabela `Clientes`; `PedidoId` na tabela `Pedidos`). Nunca se repete e nunca é vazia.
- **Chave Estrangeira (`FK` — Foreign Key)** = uma coluna que aponta para a `PK` de outra tabela para ligá-las. Ex.: `Pedidos.ClienteId` aponta para `Clientes.ClienteId`.

### Mapa das Tabelas do Nosso Laboratório
```text
Clientes (ClienteId PK, Nome, Email, Segmento, Estado, Ativo, DataCadastro)
    │
    └── 1 para N ──► Pedidos (PedidoId PK, ClienteId FK, DataPedido, Status, ValorTotal, Desconto, Canal)
                         │
                         ├── 1 para N ──► ItensPedido (ItemId PK, PedidoId FK, ProdutoId FK, Quantidade, PrecoAplicado)
                         │                     └── N para 1 ──► Produtos (ProdutoId PK, SKU, Nome, Categoria, PrecoUnitario)
                         │
                         └── 1 para N ──► Pagamentos (PagamentoId PK, PedidoId FK, Metodo, StatusPagamento, ValorPago)
```
*(Também temos `LogsIntegracao` para treinar consultas de monitoramento de APIs.)*

---

## 2. Passo 1 — Lendo Dados: `SELECT`, `FROM`, `WHERE`, `ORDER BY` e `TOP`

Toda consulta de leitura segue um esqueleto simples:

```sql
SELECT TOP 5            -- 4) Quantas linhas mostrar (no SQL Server usamos TOP N)
       ClienteId,       -- 3) Quais colunas mostrar
       Nome,
       Estado
FROM Clientes           -- 1) De qual tabela ler
WHERE Estado = 'SP'     -- 2) Quais linhas manter (filtro)
  AND Ativo = 1
ORDER BY Nome ASC;      -- 5) Em qual ordem exibir (ASC = A-Z / menor-maior; DESC = maior-menor)
```

### Operadores mais usados no `WHERE`
| Operador | Exemplo | Significado |
| :--- | :--- | :--- |
| `=` e `<>` | `Status = 'PAGO'`, `Status <> 'CANCELADO'` | Igual / Diferente |
| `>`, `>=`, `<`, `<=` | `ValorTotal >= 3000` | Comparação numérica ou de data |
| `AND` / `OR` | `Estado = 'SP' OR Estado = 'RJ'` | Ambas verdadeiras / Pelo menos uma verdadeira |
| `IN (...)` | `Estado IN ('SP', 'RJ', 'MG')` | Atalho limpo para vários `OR` |
| `BETWEEN` | `ValorTotal BETWEEN 1000 AND 3000` | Faixa inclusiva (cuidado com datas com hora!) |
| `LIKE` | `Nome LIKE 'Ana%'` | Busca por texto (`%` = qualquer sequência de caracteres) |

> **Dica prática:** Quando misturar `AND` e `OR` no mesmo `WHERE`, use sempre parênteses: `WHERE Ativo = 1 AND (Estado = 'SP' OR Estado = 'RJ')`.

---

## 3. Passo 2 — Entendendo o `NULL` (onde a maioria tropeça!)

No SQL, **`NULL` NÃO é zero (`0`) e NÃO é texto vazio (`''`)**.
`NULL` significa **"valor desconhecido / não informado"** (por exemplo, um cliente que não cadastrou e-mail ou um pedido sem desconto).

### As 3 regras de ouro do `NULL`
1. **Nunca compare com `=` ou `<>`**: `WHERE Email = NULL` **não retorna nada**! Use sempre `IS NULL` ou `IS NOT NULL`:
   ```sql
   SELECT ClienteId, Nome
   FROM Clientes
   WHERE Email IS NULL;
   ```
2. **Qualquer conta com `NULL` vira `NULL`**: se um pedido tem `ValorTotal = 3200` e `Desconto = NULL`, fazer `ValorTotal - Desconto` resulta em **`NULL`**!
3. **Substituindo `NULL` por um valor padrão**: no SQL Server usamos `ISNULL(coluna, padrao)` ou `COALESCE(coluna, padrao)`:
   ```sql
   SELECT PedidoId,
          ValorTotal,
          ISNULL(Desconto, 0) AS DescontoTratado,
          ValorTotal - ISNULL(Desconto, 0) AS ValorLiquido
   FROM Pedidos;
   ```

---

## 4. Passo 3 — Resumindo Dados: `GROUP BY`, Agregações e `HAVING`

Quando queremos **resumir** várias linhas em totais (ex.: "quanto vendemos por status?"), usamos funções de agregação:
- `COUNT(*)` → conta quantas linhas existem.
- `COUNT(coluna)` → conta apenas linhas onde aquela coluna **não é `NULL`**.
- `SUM(coluna)` → soma valores (ignora `NULL`).
- `AVG(coluna)` → média (ignora `NULL`).
- `MIN(coluna)` / `MAX(coluna)` → menor / maior valor.

### Analogia das "Pilhas" para entender `GROUP BY` e `HAVING`
Imagine as linhas de `Pedidos` como fichas de papel em cima de uma mesa:
1. **`WHERE`** = antes de tudo, você joga fora as fichas que não interessam (ex.: só fichas de 2026).
2. **`GROUP BY Status`** = você separa as fichas restantes em **pilhas** — uma pilha para `'PAGO'`, uma para `'PENDENTE'`, uma para `'CANCELADO'`.
3. **`SELECT Status, COUNT(*), SUM(ValorTotal)`** = você conta quantas fichas há em cada pilha e soma os valores de cada pilha.
4. **`HAVING COUNT(*) > 2`** = agora você olha para as pilhas prontas e descarta as pilhas pequenas (mantém só pilhas com mais de 2 pedidos).

```sql
SELECT Status,
       COUNT(*) AS QtdPedidos,
       SUM(ValorTotal) AS SomaTotal
FROM Pedidos
GROUP BY Status
HAVING COUNT(*) > 2
ORDER BY SomaTotal DESC;
```

> **Regra obrigatória do `GROUP BY`:** toda coluna que aparece no `SELECT` **fora** de uma função de agregação (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`) precisa estar listada no `GROUP BY`.

---

## 5. Passo 4 — Juntando Tabelas: `INNER JOIN` vs `LEFT JOIN`

Na tabela `Pedidos` existe apenas `ClienteId = 1`, mas o **nome** do cliente está na tabela `Clientes`. Para trazer os dois juntos, usamos `JOIN` ligando a chave estrangeira à chave primária!

### `INNER JOIN` (só quem tem par dos dois lados)
Retorna apenas os pedidos cujo cliente existe (e apenas clientes que fizeram pedidos):
```sql
SELECT p.PedidoId,
       c.Nome AS NomeCliente,
       p.DataPedido,
       p.ValorTotal
FROM Pedidos p
INNER JOIN Clientes c ON c.ClienteId = p.ClienteId
ORDER BY p.PedidoId;
```
*(Repare nos apelidos curtos `p` para `Pedidos` e `c` para `Clientes` — deixam a query limpa e evitam ambiguidade quando duas tabelas têm colunas com o mesmo nome.)*

### `LEFT JOIN` (mantém TODOS da tabela da esquerda!)
No nosso banco, os clientes **6 (Felipe)**, **8 (Henrique)** e **10 (João Pedro)** nunca fizeram pedido.
- Com `INNER JOIN`, eles **desaparecem** do resultado.
- Com `LEFT JOIN`, **todos os 10 clientes aparecem**; para quem não tem pedido, as colunas de `Pedidos` vêm como `NULL`:

```sql
SELECT c.ClienteId,
       c.Nome,
       COUNT(p.PedidoId) AS QtdPedidos
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
GROUP BY c.ClienteId, c.Nome
ORDER BY c.ClienteId;
```
> **Veja a mágica:** `COUNT(p.PedidoId)` ignora `NULL`, então os clientes 6, 8 e 10 mostram **`0`** em vez de desaparecerem!

---

## 6. Mini-Simulação Prática (Faça Agora Antes do Avançado!)

Antes de abrir o Módulo 1, faça este aquecimento rápido de **15 a 20 minutos**:
1. Vá na aba **Lab SQL Server** e resolva os **6 desafios da Trilha de Aquecimento** (do `Aquecimento 1` ao `Aquecimento 6`).
2. Não tenha pressa: clique em **Executar Query** quantas vezes quiser para explorar os dados, ver os `NULL`s destacados em amarelo e olhar o resultado real antes de clicar em **Validar Desafio**.
3. Em seguida, vá na aba **Simulado Quiz**, selecione **`Nível 0: Aquecimento SQL — Fundamentos (8 questões)`** em *Modo Estudo* e valide se todos os conceitos básicos ficaram sólidos.

Quando completar os 6 desafios de Aquecimento e o Quiz Nível 0, você terá todo o **arcabouço** pronto para avançar com segurança para CTEs, Window Functions, Planos de Execução, Índices e APIs!
