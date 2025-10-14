# AI-Augmented Credit Decisioning / Análise de Crédito com IA Demo

<img src="./static/screenshot.png" width="500"/>

## Overview

Esta demonstração interativa apresenta como a **Plataforma de Inteligência de Dados da Databricks** pode transformar a análise de crédito tradicional através de fluxos de trabalho aumentados por Inteligência Artificial. Construída especificamente para instituições financeiras, esta demo ilustra o poder de combinar sistemas baseados em regras com agentes de IA modernos para entregar avaliações de crédito mais detalhadas, precisas e justas.

### Diferença Fundamental

A **abordagem tradicional baseada em score de crédito (ex: Serasa, SPC)** foca na **elegibilidade ao crédito** - histórico de pagamento, utilização de crédito, tempo de relacionamento com o mercado, etc. Ela responde à pergunta: *"Esta pessoa foi confiável com crédito no passado?"*

O **complemento com IA Generativa** pode avaliar a **capacidade de pagamento** (affordability) analisando um espectro mais amplo de dados - volatilidade da renda, categorias de despesas, eventos de vida (como mudança ou divórcio) e variações sazonais. Ela responde à pergunta: *"Esta pessoa pode, realisticamente, arcar com este pagamento, considerando seu cenário financeiro completo?"*

Essa abordagem dupla permite que as instituições financeiras tomem decisões mais informadas, compreendendo tanto o histórico de crédito quanto a capacidade real de pagamento do cliente.

## Propósito da Demonstração

Esta aplicação demonstra como a Databricks permite que instituições financeiras:
- **Vá além das limitações dos scores tradicionais** com insights gerados por IA que capturam o que os modelos de *scoring* não conseguem ver.
- **Integre-se de forma transparente** com APIs de birôs de crédito e sistemas de provisionamento existentes.
- **Utilize o Unity Catalog** para acesso seguro e governado a dados e execução de funções.
- **Implemente fluxos de trabalho com agentes de IA** (agentic workflows) para uma orquestração inteligente de serviços utilizando *Model Context Protocol (MCP)*.
- **Mantém a conformidade regulatória** enquanto alcança uma precisão superior nas decisões.


## Customização e Branding

A demo possui **branding institucional dinâmico** que adapta toda a experiência da aplicação:
- **Integração de marca em tempo real** usando a API da Brandfetch.
- **Temas de interface adaptáveis** que correspondem aos esquemas de cores e logos da instituição.
- **Apresentação profissional** que ressoa com executivos de bancos e equipes técnicas.
- **Capacidade de white-label** para demonstrações voltadas ao cliente.

## Perfis de Clientes

A demo inclui quatro perfis de clientes cuidadosamente elaborados para destacar a vantagem da IA sobre os sistemas de pontuação tradicionais.:

### 1. **Ana Julia Oliveira** - Trabalhadora da "Gig Economy"
*Score de Crédito: 678*
> **Desafio**: Renda inconsistente de trabalhos como freelancer e motorista de aplicativo cria um perfil de crédito imprevisível. No entanto, os últimos meses mostram uma forte trajetória de crescimento nos ganhos e hábitos de consumo disciplinados, indicando uma estabilidade financeira emergente.

**Vantagem da IA**: Reconhece padrões de crescimento de renda e disciplina de gastos que os scores tradicionais não capturam.

### 2. **Carlos Ferreira** - Em Recuperação de Emergência Médica
*Score de Crédito: 712*
> **Desafio**: Excelente histórico de pagamentos de longo prazo interrompido por despesas médicas imprevistas. Demonstra, no entanto, um plano de gestão de dívidas responsável com renda em constante melhoria para restaurar um índice saudável de utilização de crédito.

**Vantagem da IA**: Distingue um estresse financeiro temporário de uma má gestão crônica.

### 3. **Ana Sanchez** - Alta Renda com Perfil Complexo
*Score de Crédito: 798*
> **Desafio**: Score de crédito alto (798) e histórico de pagamento excelente, mas com métricas de utilização enganosas devido à inclusão de um financiamento de veículo, que mascara uma gestão de crédito saudável.

**Vantagem da IA**: Fornece uma análise detalhada que vai além das taxas de utilização superficiais, separando o endividamento de longo prazo do crédito rotativo.

### 4. **Lucas Martins** - Profissional em Transição de Vida
*Score de Crédito: 689*
> **Desafio**: Forte disciplina de pagamento a longo prazo e renda crescente, mas com uma utilização de crédito elevada no momento, sugerindo um aperto temporário no fluxo de caixa (devido a um divórcio e mudança de residência) em vez de má gestão de crédito.

**Vantagem da IA**: Identifica tendências de trajetória positivas que são mascaradas por picos temporários de utilização de crédito relacionados a eventos de vida.


## Arquitetura de Referência

<img src="./static/architecture.png" width="500"/>

## Como Começar

1.  **Clone o repositório**
    ```bash
    git clone <url-do-repositorio>
    cd demo_branding
    ```

2.  **Instale as dependências**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configure as variáveis de ambiente (opcional)**
    ```bash
    # Para branding dinâmico
    export BRAND_API_KEY="sua_chave_de_api_do_brandfetch"

    # Para conectar ao Databricks
    export DATABRICKS_HOST="seu_host_databricks"
    export DATABRICKS_TOKEN="seu_token_databricks"
    ```

4.  **Execute a aplicação**
    ```bash
    python app.py
    ```

5.  **Acesse a demo**
    ```
    http://localhost:8080
    ```

### Fluxo da Demonstração

1.  **Configuração da Instituição** - Configure a marca e os detalhes da sua instituição.
2.  **Seleção de Perfil** - Escolha entre os 4 perfis de cliente.
3.  **Solicitação de Crédito** - Inicie um pedido de aumento de limite de crédito.
4.  **Alternar entre IA vs. Regras** - Compare a decisão baseada em regras tradicionais com a decisão aumentada por IA.
5.  **Processamento em Tempo Real** - Assista ao fluxo de trabalho completo com as chamadas de serviço integradas.

---

**Construído para clientes Databricks** pela equipe de _Field Engineering_ para demonstrar aplicações de IA do mundo real em serviços financeiros.