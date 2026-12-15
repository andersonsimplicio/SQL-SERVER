# 00. Aquecimento SQL — Relembrando do Zero (Sincronizado com o Podcast)

> **Como estudar este módulo:** Dê play no podcast **`00-aquecimento-sql-do-zero.mp3`** acima e acompanhe o texto. Você pode clicar em qualquer marcador **`[🎧 MM:SS]`** para pular o áudio direto para o trecho correspondente!

---

## Abertura: O Desastre da Campanha Milionária `[🎧 00:00]`

No início do episódio, os apresentadores trazem um caso real de mercado: uma empresa extraiu a lista de clientes para disparar uma campanha de cupom milionária. A consulta SQL rodou sem nenhum erro de sintaxe, o relatório ficou bonito — mas **3 clientes antigos que não compravam há algum tempo desapareceram silenciosamente da lista**.

Esse é o perigo dos **erros silenciosos** ("mentiras bem embaladas") no SQL. Pular o Nível Zero para tentar ir direto a CTEs e Window Functions é como construir um **arranha-céu sobre areia movediça** `[🎧 01:51]`. Neste módulo você reconstrói toda a fundação (e no final resolvemos exatamente o que apagou aqueles 3 clientes!).

---

## 1. Anatomia de um Banco Relacional e Chaves (`PK` / `FK`) `[🎧 03:43]`

Diferente de planilhas soltas onde tudo fica misturado na mesma aba, um banco relacional separa cada assunto em sua própria **tabela** (linhas = registros, colunas = campos) ligada por regras matemáticas rígidas `[🎧 05:01]`:

- **Chave Primária (`PK` — Primary Key):** pense no **CPF único** de um cidadão, mas aplicado como uma "lei da física" — o banco rejeita qualquer duplicata ou valor vazio (ex.: `ClienteId` em `Clientes`, `PedidoId` em `Pedidos`).
- **Chave Estrangeira (`FK` — Foreign Key):** funciona como o **endereço / fio condutor inquebrável** que aponta para a `PK` de outra tabela (ex.: `Pedidos.ClienteId` aponta para `Clientes.ClienteId`). Se o nome ou e-mail do cliente mudar, atualiza-se em um único lugar!

### Lendo o Diagrama ER (Notação "Pé de Galinha" / *Crow's Foot*) `[🎧 07:08]`
No diagrama abaixo, a linha reta com traços (`1`) saindo de `Clientes` e se abrindo em 3 pontas ("pé de galinha") com círculo (`0..N`) em `Pedidos` significa: **1 cliente pode realizar de 0 a N pedidos** (ou seja, existem clientes cadastrados que ainda têm `0` pedidos!):

![Diagrama Entidade-Relacionamento (Pé de Galinha) das tabelas Clientes, Pedidos, Produtos, ItensPedido e Pagamentos](./img/Gemini_Generated_Image_8016a9aca9894c49.jpeg)

*(Além dessas 5 tabelas clássicas, o laboratório inclui `LogsIntegracao` para praticar observabilidade de APIs.)*

---

## 2. O Esqueleto da Leitura (`SELECT`) e a Armadilha do `AND` / `OR` `[🎧 07:46]`

Toda consulta de leitura segue um esqueleto direto — no SQL Server, `TOP N` evita puxar 1 milhão de registros só para espiar a tabela:

```sql
SELECT TOP 5
       ClienteId,
       Nome,
       Estado
FROM Clientes
WHERE Estado IN ('SP', 'RJ', 'MG')
  AND Ativo = 1
ORDER BY Nome ASC;
```

### Operadores essenciais do `WHERE`
| Operador | Exemplo | Destaque do Podcast |
| :--- | :--- | :--- |
| `=`, `<>`, `>`, `<` | `Status <> 'CANCELADO'` | Comparações exatas e de faixa |
| `IN (...)` | `Estado IN ('SP', 'RJ', 'MG')` | Mais legível que vários `OR` e otimizado nativamente pelo motor |
| `BETWEEN` | `ValorTotal BETWEEN 1000 AND 3000` | Faixa inclusiva (atenção com horários em datas!) |
| `LIKE` com `%` | `Nome LIKE 'Ana%'` | Encontra **Ana Paula**, **Ana Maria**, etc. |

### Armadilha de Precedência: `AND` vs. `OR` sem parênteses `[🎧 09:53]`
Assim como na matemática escolar a multiplicação executa antes da adição, no SQL o **`AND` tem precedência absoluta sobre o `OR`**!

```sql
-- ❌ ERRO SILENCIOSO: traz ativos de SP + TODOS os clientes do RJ (até inativos/cancelados!)
SELECT ClienteId, Nome, Estado, Ativo
FROM Clientes
WHERE Ativo = 1 AND Estado = 'SP' OR Estado = 'RJ';

-- ✅ CORRETO: parênteses explícitos (ou usar Estado IN ('SP', 'RJ'))
SELECT ClienteId, Nome, Estado, Ativo
FROM Clientes
WHERE Ativo = 1 AND (Estado = 'SP' OR Estado = 'RJ');
```

---

## 3. O Fantasma do `NULL` e suas 3 Regras de Ouro `[🎧 11:56]`

No podcast, o `NULL` é explicado como uma **caixa misteriosa lacrada sobre a mesa** (`[🎧 12:50]`): dentro dela **não existe `R$ 0` nem espaço em branco** — a única resposta honesta é *"ninguém sabe"*.

1. **Regra 1 — O "Buraco Negro" do `= NULL` (`[🎧 13:57]`):** `WHERE Email = NULL` não gera erro de sintaxe, mas engole tudo e devolve **0 linhas**. Sempre use **`IS NULL`** ou **`IS NOT NULL`**:
   ```sql
   SELECT ClienteId, Nome FROM Clientes WHERE Email IS NULL;
   ```
2. **Regra 2 — Contaminação Matemática (`[🎧 14:28]`):** se um pedido custa **R$ 3.200** e `Desconto` é `NULL`, fazer `3200 - NULL` vira **`NULL`** — criando rombos silenciosos no fechamento mensal da receita!
3. **Regra 3 — Tratamento com `ISNULL` / `COALESCE`:** substitua `NULL` por `0` apenas naquela conta:
   ```sql
   SELECT PedidoId,
          ValorTotal,
          ISNULL(Desconto, 0) AS DescontoTratado,
          ValorTotal - ISNULL(Desconto, 0) AS ValorLiquido
   FROM Pedidos;
   ```

---

## 4. Agregação (`GROUP BY`), Fichas na Mesa e `WHERE` vs. `HAVING` `[🎧 15:27]`

Funções como `COUNT(col)`, `SUM`, `AVG`, `MIN` e `MAX` **ignoram `NULL`** — a grande exceção é **`COUNT(*)`**, que conta a existência física da linha inteira.

### Analogia das Fichas de Papel na Mesa `[🎧 16:12]`
Imagine os pedidos como milhares de fichas espalhadas numa mesa enorme:
1. **`WHERE`** faz a varredura inicial descartando fichas brutas (ex.: pedidos do ano passado) — ele sofre de "miopia" e **não enxerga totais**.
2. **`GROUP BY Status`** arrasta e empilha as fichas em montinhos (*PAGO*, *PENDENTE*, *CANCELADO*).
3. **`SELECT`** conta e soma cada pilha (ex.: pilha *PAGO* = 50 fichas, soma R$ 10.000).
4. **`HAVING`** atua **sobre a pilha já pronta** no final (ex.: descarta a pilha de *PENDENTE* por ter menos fichas que o mínimo pedido pelo gerente).

```sql
SELECT Status,
       COUNT(*) AS QtdPedidos,
       SUM(ValorTotal) AS SomaTotal
FROM Pedidos
GROUP BY Status
HAVING COUNT(*) > 2
ORDER BY SomaTotal DESC;
```

> **Regra Sintática de Ferro do `GROUP BY`:** toda coluna que aparece no `SELECT` fora de uma função de agregação (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`) precisa estar obrigatoriamente listada no `GROUP BY`.

---

## 5. `INNER JOIN` vs. `LEFT JOIN` — Resolvendo o Mistério da Campanha `[🎧 18:32]`

Por que aqueles 3 clientes sumiram na história da abertura? Porque o analista usou **`INNER JOIN`** por hábito! Veja a diferença visual abaixo (e use aliases curtos como `c` para `Clientes` e `p` para `Pedidos`):

![Guia Visual de JOINs em SQL Server: INNER JOIN, LEFT JOIN, Anti-Join e pegadinha WHERE vs ON](./img/01-sql-joins-visual.jpg)

No nosso laboratório com **10 clientes** (`[🎧 19:38]`):
- Os clientes de ID **6 (Felipe)**, **8 (Henrique)** e **10 (João Pedro)** têm cadastro, mas **nunca fizeram um pedido**.
- Com **`INNER JOIN`**, eles simplesmente **somem** do relatório (exige par nos dois lados).
- Com **`LEFT JOIN`** + `COUNT(p.PedidoId)` (que ignora o `NULL` da tabela direita), o relatório mostra com honestidade: **Felipe — 0 pedidos**:

```sql
SELECT c.ClienteId,
       c.Nome,
       COUNT(p.PedidoId) AS QtdPedidos
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
GROUP BY c.ClienteId, c.Nome
ORDER BY c.ClienteId;
```

---

## 6. Mão na Massa no Laboratório (15 a 20 minutos) `[🎧 21:06]`

Como reforçado no final do episódio, a teoria entrega o **mapa da mina**, mas a fluência nasce no teclado:
1. Vá na aba **Lab SQL Server** e resolva os **6 desafios da Trilha 1 (Aquecimento SQL)**.
2. Provoque erros de propósito (teste `= NULL`, tire o `GROUP BY`, compare `INNER` vs `LEFT JOIN`) e observe os **`NULL`s destacados em amarelo** na tabela de resultados.
3. Depois, valide sua base no **Simulado Quiz → Nível 0: Aquecimento SQL (8 questões)**.

> **Reflexão final do episódio `[🎧 21:50]`:** leve a "honestidade brutal" do SQL para além do código — cheque os "parênteses lógicos" antes de concluir, aceite declarar um honesto `NULL` quando não souber um fato, e evite fazer "`INNER JOIN`s mentais" ligando fatos sem conexão real.
