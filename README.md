# Dashboard da Memória

Painel local para acompanhar o uso de memória RAM e swap no Linux, direto no navegador, em um tema claro em tom de papel.

> **Sobre o projeto:** é um experimento de desenvolvimento de UI/UX com o Gemini. O objetivo foi explorar como apresentar dados técnicos de forma sóbria e legível. É uma das várias versões que criei do mesmo painel.

## O que mostra

- Memória usada e disponível, dividida em processos, cache, kernel e livre
- Uso de swap
- Histórico recente de RAM e swap, com pausa
- Processos por consumo, com busca, ordenação e limite de linhas

Os dados são lidos de `/proc` e atualizados a cada 2 segundos.

## Como rodar

Precisa de Linux e Python 3. Não há dependências externas.

```bash
python3 server.py
```

Abra <http://127.0.0.1:8056>. Para usar outra porta: `python3 server.py --port 9000`.

## Testes

```bash
python3 -m unittest test_dashboard
```

## Privacidade

O painel exibe o nome do computador e os processos em execução. Por padrão ele só aceita acesso da própria máquina. Não o exponha na internet.
