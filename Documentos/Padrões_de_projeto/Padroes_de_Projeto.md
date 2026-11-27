# Sprint 4 - Refatoração e Padrões de Projeto

Projeto: DespesaClara. Código em `despesaclara.py`, testes em `test_despesaclara.py`.

## Refatoração (evidências)

A refatoração foi feita em cima do código da Sprint 3, sem reescrever. As
funções públicas continuam existindo e os 29 testes das Sprints 2 e 3 passam
sem nenhuma alteração. Foram acrescentados 5 testes novos para os padrões
(total: 34).

| Antes (Sprint 3) | Depois (Sprint 4) | Motivo |
|---|---|---|
| `validar_arquivo` com `if`s em sequência e `try/except` misturados | Classes `RegraExtensaoCsv`, `RegraArquivoExiste`, `RegraColunasObrigatorias` em cadeia; `validar_arquivo` só monta e roda a cadeia | Uma regra por classe; nova regra sem mexer nas outras |
| `salvar_relatorio` e `imprimir_resumo` como funções soltas, chamadas direto no `main` | Classes `ExportadorCsv` e `ExportadorTerminal`; as duas funções viraram atalhos de uma linha | Novo formato de saída sem mexer no fluxo |
| `main()` com todo o fluxo e tratamento de erro | `AnalisadorDespesas.analisar()` guarda o fluxo; `main()` só chama | Um único ponto de entrada, fácil de testar com exportadores falsos |
| As chaves `empenhado/liquidado/pago` e as colunas do CSV repetidas em `somar_por_orgao`, `imprimir_resumo` e `salvar_relatorio` | Constante `COLUNAS_ESTAGIOS` usada nos três lugares | Remove código duplicado |

Conferência de que o comportamento não mudou: a saída do terminal para o mesmo
CSV e as mesmas respostas é idêntica à da versão da Sprint 3.

## Padrão 1 - Chain of Responsibility (validação do arquivo)

**Onde:** `RegraValidacao` (classe abstrata), `RegraExtensaoCsv`,
`RegraArquivoExiste`, `RegraColunasObrigatorias`, `montar_cadeia_validacao`,
`validar_arquivo`.

**Por que:** a HU1 tem várias conferências independentes (extensão, existência,
colunas). Antes, elas ficavam todas dentro de `validar_arquivo`. Na cadeia,
cada regra cuida de uma coisa, passa o arquivo para a próxima se estiver ok e
levanta `ArquivoInvalido` se não estiver, parando a cadeia. Se o Portal
mudar o formato ou quisermos conferir, por exemplo, arquivo vazio, basta criar
uma regra e encadear. O teste `test_padrao_chain_aceita_nova_regra_sem_mexer_nas_outras`
mostra isso.

**Observação:** nesta versão do padrão, cada elo ou levanta erro ou passa
adiante (não existe elo que "resolve" o pedido). É a forma usada em validações.

![Diagrama Chain of Responsibility](padrao1_chain.png)

## Padrão 2 - Strategy (saída do resultado)

**Onde:** `Exportador` (interface), `ExportadorCsv`, `ExportadorTerminal`,
usados por `AnalisadorDespesas`.

**Por que:** as HU4 (CSV) e HU5 (terminal) fazem a mesma coisa em essência:
receber o resumo por órgão e entregá-lo ao usuário, só que de jeitos
diferentes. Cada jeito virou uma estratégia com o mesmo método `exportar(resumo)`.
O analisador percorre a lista de exportadores sem saber qual é qual. Para um
novo formato (JSON, por exemplo) criamos mais uma classe, sem alterar o
fluxo. Nos testes, um exportador falso permite verificar o resumo sem criar
arquivo nem imprimir (`test_padrao_facade_usa_os_exportadores_recebidos`).

![Diagrama Strategy](padrao2_strategy.png)

## Padrão 3 - Facade (fluxo do programa)

**Onde:** `AnalisadorDespesas.analisar`, chamado por `main`.

**Por que:** o sistema é um pipeline de seis componentes (ver
`Arquitetura.md`) que precisam rodar numa ordem certa e com o mesmo
tratamento de erros. A fachada oferece um único método, `analisar(argumentos)`,
que esconde essa ordem. Quem usa o sistema (o `main`, os testes ou, no
futuro, outro programa) não precisa conhecer as etapas internas. Os erros
esperados (`ArquivoInvalido`, `OperacaoCancelada`) são tratados ali e viram
código de saída 1.

![Diagrama Facade](padrao3_facade.png)

Os blocos Entrada, Validação, Leitura, Filtro e Processamento do diagrama são
os componentes da `Arquitetura.md` (funções do módulo), não classes.
