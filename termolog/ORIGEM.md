# Origem desta pasta

Esta pasta é uma **cópia do TermoLOG** ([ES2-UFPI/TermoLOG](https://github.com/ES2-UFPI/TermoLOG), licença MIT, ver `LICENSE`), adaptada para a AP3 do TermoStats.

- **Commit de origem:** `8b1ad35141dde93af8d905bdb631c7979980be06`, o `main` de 24/11/2026 (merge do PR #244), que já contém a `dev` `1ebbcd7`. Era a última versão commitada do repositório em 30/11/2026.
- **Como foi copiada:**

  ```bash
  git -C TermoLOG -c core.autocrlf=false archive 8b1ad35 | tar -x -C TermoStats/termolog
  ```

  A pasta `.github` ficou de fora, porque os workflows não rodam dentro de uma subpasta.
- **Por que uma cópia:** decisão de 30/11/2026 (DP-16). O repositório do TermoLOG não muda mais por causa da AP3: nada de branch, issue ou PR lá. Tudo o que a AP3 muda fica no TermoStats, e as mudanças de contrato ficam na wiki do TermoStats.

## O que mudou em relação ao `8b1ad35`

| O quê | Onde | Registro |
|---|---|---|
| **Filtro do nó de borda:** mediana de 5 amostras em rajada (DP-15) | `firmware/termolog/no_borda/`, `README.md` | patch `0001` em `../firmware/termolog-adaptacoes/` |
| **Log estruturado** `[C]`/`[E]`/`[R]`, com `boot` na NVS | `firmware/termolog/no_borda/`, `firmware/termolog/no_central/`, `README.md` | patch `0002` |
| **Previsão da temperatura** (DP-17): módulo, tabela, rotas e tarefa de fundo | `backend/previsoes/`, `backend/migrations/versions/0022_cria_previsoes.py`, `backend/tests/test_previsoes_*.py`, `backend/main.py`, `backend/models.py` | wiki do TermoStats: Contrato-de-API-AP3 e Modelo-de-Previsao |
| **Chronos-Bolt opcional na imagem** e variáveis `PREVISAO_*` | `Dockerfile`, `docker-compose.yml`, `.env.example`, `requirements-previsao.txt` | README, seção "Previsão da temperatura (AP3)" |

Os patches foram aplicados com `git apply --directory=termolog`, um de cada vez e em ordem, a partir da raiz do TermoStats. Para ver tudo o que mudou em relação à origem:

```bash
mkdir /tmp/origem && git -C ../TermoLOG -c core.autocrlf=false archive 8b1ad35 | tar -x -C /tmp/origem
diff -r --exclude=.venv --exclude=__pycache__ --exclude=.github /tmp/origem termolog
```

## O que não mudou

- **Climatização (ar-condicionado por infravermelho):** rotas, tabela, telas do painel e código do LED IR no nó de borda (GPIO17) ficam como vieram do TermoLOG e continuam funcionando. A previsão não aciona nem altera o controle do AC, e o modelo usa só a temperatura (DP-17).
- **Frontend:** copiado sem mudança. As telas da AP3 entram depois.
