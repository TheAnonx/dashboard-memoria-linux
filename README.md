# Dashboard da Memória

Painel local para acompanhar o uso de memória RAM e swap no Linux, direto no navegador, em um tema claro em tom de papel.

![Dashboard da Memória com dados de demonstração](screenshot.png)

*Captura feita com dados fictícios.*

## Sobre o projeto

Este é um **experimento de desenvolvimento de UI/UX com o Gemini**. A ideia foi explorar como apresentar dados técnicos de forma sóbria e legível: hierarquia clara, poucas cores e nada de enfeite competindo com os números. É uma das várias versões que criei do mesmo painel.

## O que mostra

- **Resumo da memória:** usada, disponível e total, dividida em processos, cache e buffers, kernel e livre
- **Swap:** quanto está em uso e quanto resta
- **Histórico:** RAM e swap nos últimos minutos, com botão de pausa
- **Processos:** por consumo, com busca por nome ou PID, ordenação e limite de linhas

## Um trecho do código

![Cálculo da divisão da memória em meminfo.py](codigo.png)

## Como rodar

Precisa de Linux e Python 3 (testado com o 3.14). Não há dependências para instalar.

```bash
git clone https://github.com/TheAnonx/dashboard-memoria-linux.git
cd dashboard-memoria-linux
python3 server.py
```

Abra <http://127.0.0.1:8056>.

| Opção | Padrão | Para que serve |
|---|---|---|
| `--port` | `8056` | Porta do servidor |
| `--host` | `127.0.0.1` | Endereço de escuta |
| `--proc-dir` | `/proc` | Pasta de onde os dados são lidos |

## Como funciona

O servidor, feito só com a biblioteca padrão do Python, lê `/proc/meminfo` e os dados de cada processo, e entrega tudo em JSON. A página (HTML, CSS e JavaScript puros) atualiza a cada 2 segundos.

A memória por processo usa o PSS, que divide as páginas compartilhadas entre quem as usa. Quando o PSS não pode ser lido, como em processos de outros usuários, o painel usa o RSS.

```
server.py       servidor HTTP
collector.py    coleta e histórico
meminfo.py      cálculo das métricas de memória
processes.py    leitura dos processos
static/         interface
```

API: `/api/health` e `/api/snapshot` (aceita `q` para filtrar e `limit` para limitar).

## Testes

```bash
python3 -m unittest test_dashboard
```

## Privacidade

O painel exibe o nome do computador e os processos em execução, e não tem senha. Por padrão só aceita acesso da própria máquina. **Não o exponha na internet.**

## Licença

[MIT](LICENSE)
