# SP 2026/2027 — Fase 3: Privacidade com Encriptação Homomórfica

Projeto da Fase 3 de Segurança e Privacidade 2026/2027.

**Grupo**
- Três estudantes do grupo do projeto

**Prazo:** 13 de dezembro de 2026 (relatório final + defesa com demonstração ao vivo)

---

## 1. Visão geral

O projeto mostra como calcular sobre dados **cifrados** usando Encriptação Totalmente Homomórfica (FHE). Existem dois papéis:

- **Data Holder** (detentor dos dados) — tem os dados, gera as chaves, cifra os dados e decifra o resultado final. É o **único** que possui a chave secreta.
- **Data Analyzer** (analisador) — recebe apenas os dados cifrados e o material *público*, faz os cálculos sobre os dados cifrados e devolve um resultado cifrado. Nunca vê dados em claro e não consegue decifrar nada.

Cada elemento do grupo implementa o mesmo cenário com um **esquema FHE diferente**, e os três esquemas são depois comparados em termos de eficiência (tempo, tamanho e precisão).

## 2. Cenário

Uma empresa (Data Holder) subcontrata estatísticas salariais a um fornecedor cloud externo (Data Analyzer) sem revelar os salários individuais. Sobre a coluna cifrada `monthly_income`, o Analyzer calcula:

- a **soma** de todos os salários (adições)
- a **soma dos quadrados** (uma multiplicação seguida de adições)

O Holder decifra os dois resultados e obtém as estatísticas finais em claro:

- média = soma / n
- variância = (soma dos quadrados / n) − média²

(No CKKS, o Analyzer multiplica ainda pela constante 1/n e devolve diretamente E[x] e E[x²].)

## 3. Dataset

`data/employee_attrition_hr_2026.csv` — 5000 linhas, 29 colunas, sem valores em falta (o mesmo dataset da Fase 2).
Coluna usada: `monthly_income` (inteiro, 1500–21609).
Valores de referência em claro: soma = 34 953 599 · média = 6990,7198 · variância = 7 298 800,097.

## 4. Esquemas

| | CKKS | BFV | BGV |
|---|---|---|---|
| Biblioteca | TenSEAL | TenSEAL | Pyfhel (backend SEAL) |
| Tipo de dados | números reais aproximados | inteiros exatos (mod t) | inteiros exatos (mod t) |
| Resultado | pequeno erro de aproximação | exato | exato |
| Divisão por n | pelo Analyzer (× 1/n) | pelo Holder após decifrar | pelo Holder após decifrar |
| Variância | pelo Holder (E[x²] − média²) | pelo Holder | pelo Holder |
| Parâmetros principais | N = 16384, módulos 60-50-50-60, escala 2⁵⁰ | N = 16384, t ≈ 2⁴⁴ (primo) | N = 2¹⁴, t ≈ 2⁴⁴ |

---

## 5. Estrutura do repositório

```
.
├── README.md
├── .gitignore
├── data/
│   └── employee_attrition_hr_2026.csv
├── common/
│   ├── dataset.py          # lê a coluna do CSV
│   └── io_utils.py         # guarda/lê listas de cifras em ficheiros binários
├── ckks/
│   ├── holder.py           # Data Holder (CKKS)
│   ├── analyzer.py         # Data Analyzer (CKKS)
│   ├── run_demo.py         # corre o fluxo completo
│   ├── holder/             # (gerada) chave secreta  → NUNCA partilhar, NUNCA no git
│   └── shared/             # (gerada) material público + dados cifrados → o que o Analyzer recebe
├── bfv/                    # mesma estrutura de ckks/
├── bgv/                    # mesma estrutura de ckks/
├── benchmark/
│   ├── benchmark.py        # benchmark de eficiência/precisão de um esquema
│   ├── results/            # resultados atuais, organizados por esquema
│   ├── ckks_precision_experiment.py # experiência adicional sobre precisão CKKS
│   ├── precision_experiment.csv    # resultados dessa experiência
│   └── work/               # (gerada) ficheiros temporários do benchmark
├── plot_results.py         # gera gráficos a partir dos CSV de resultados
├── plots/                  # gráficos comparativos gerados
└── resultados.txt          # resultados das demos de cada esquema (notas nossas)
```

As pastas `holder/`, `shared/` e `benchmark/work/` são criadas automaticamente quando os scripts correm e estão excluídas pelo `.gitignore`.

---

## 6. O que faz cada ficheiro

### `common/dataset.py`
- **Objetivo:** ser o único sítio que sabe onde está o dataset e como o ler.
- **O que faz:** `load_column(csv_path=<data/...csv>, column="monthly_income")` lê o CSV com o pandas e devolve a coluna como lista de inteiros Python. O caminho é calculado a partir da localização do ficheiro, por isso funciona a partir de qualquer pasta.
- **Cria:** nada.
- **Usado por:** todos os `run_demo.py` e o `benchmark.py`.

### `common/io_utils.py`
- **Objetivo:** o Holder e o Analyzer trocam dados através de **ficheiros** e não de variáveis, para provar que são partes separadas.
- **O que faz:** `write_blobs(path, blobs)` escreve uma lista de sequências de bytes (cifras serializadas) num único ficheiro binário; `read_blobs(path)` lê-as de volta.
- **Cria:** os ficheiros `.bin` (`enc_data.bin`, `enc_result.bin`) quando é chamado pelos outros scripts.

### `<esquema>/holder.py` — o Data Holder
- **Objetivo:** tudo o que precisa da chave secreta.
- **Funções:**
  - `make_context()` — escolhe os parâmetros de encriptação e gera as chaves (pública, de relinearização/Galois/rotação e secreta).
  - `save_keys(...)` — guarda a **chave secreta** em `holder/` e o **material público** (contexto e chaves pública/relin/rotate) em `shared/`.
  - `encrypt(values, ficheiro, ...)` — divide os salários em blocos (até 8192 valores por cifra), cifra cada bloco e escreve `shared/enc_data.bin`.
  - `load_secret(...)` — carrega o contexto juntamente com a chave secreta (necessário para decifrar).
  - `decrypt(...)` — decifra o ficheiro de resultados e imprime `n`, a média e a variância (e também a soma no BFV/BGV).
- **Cria:** `holder/` (chave secreta) e `shared/` (material público e `enc_data.bin`).
- **Nunca deve:** sair da máquina do Holder com a chave secreta.

### `<esquema>/analyzer.py` — o Data Analyzer
- **Objetivo:** calcular sobre os dados cifrados **sem** a chave secreta.
- **Função:** `analyze(in_file, out_file, ...)` carrega **apenas** o material público de `shared/`, lê `enc_data.bin` e calcula sobre as cifras:
  - a soma de todos os valores (rotações + adições)
  - a soma dos quadrados (multiplicação cifra × cifra, depois rotações + adições)
  - e escreve os resultados cifrados em `shared/enc_result.bin`.
- **Cria:** `shared/enc_result.bin`.
- **Ponto-chave:** consegue somar e multiplicar, mas não consegue ler nem decifrar os valores.

### `<esquema>/run_demo.py` — a demonstração completa
- **Objetivo:** corre o fluxo completo com um só comando; é isto que mostramos na demo ao vivo.
- **Passos:** (1) o Holder gera as chaves → (2) o Holder cifra → (3) o Analyzer calcula → (4) o Holder decifra e imprime os resultados. Cada passo imprime o seu tempo.
- **Cria:** `holder/holder_secret.ctx` (no BGV, `secret.key`) e, em `shared/`, `public.ctx` (no BGV: `context.ctx`, `public.key`, `relin.key`, `rotate.key`), `enc_data.bin` e `enc_result.bin`.

### `benchmark/benchmark.py`
- **Objetivo:** medir e comparar a eficiência de um esquema.
- **Utilização:** `python benchmark.py ckks` (ou `bfv` / `bgv`); o segundo argumento, opcional, é o número de repetições (por defeito, 10); `--sizes 100 1000` escolhe tamanhos. Cada execução reescreve os CSV desse esquema, por isso corre todos os tamanhos de uma vez.
- **O que faz:** para 100, 1000, 5000, 10 000 e 50 000 linhas (acima de 5000 as linhas do dataset são repetidas ciclicamente) repete o fluxo completo Holder → Analyzer → Holder e mede os tempos de geração de chaves, cifra, análise e decifra; os tamanhos da cifra, do resultado, do material público e da chave secreta; e o erro face à média e à variância em claro, calculadas a partir da soma e da soma dos quadrados em aritmética inteira.
- **Cria:** em `benchmark/new_results/` por defeito, ou na pasta indicada por `--out`, `results_<esquema>_raw.csv` (todas as repetições) e `results_<esquema>_summary.csv` (média, desvio padrão e mediana por tamanho), mais `skipped_<esquema>.csv` se algum tamanho for saltado. Os ficheiros temporários vão para `benchmark/work/` e são apagados no fim. A campanha usada no relatório está em `benchmark/results/`.
- **Nota:** BFV/BGV são exatos; o benchmark verifica diretamente os valores devolvidos por `decrypt()`, sem inferir a precisão a partir da saída arredondada impressa.

---

## 7. Requisitos

- Python 3.10+
- `tenseal`, `pandas`, `numpy`, `matplotlib`
- `Pyfhel` (só para o BGV; é compilado a partir do código-fonte e precisa de um compilador C++17 e do CMake)

```bash
python -m venv .venv
.venv\Scripts\activate             # Windows PowerShell (Linux/WSL: source .venv/bin/activate)
pip install tenseal pandas numpy matplotlib
pip install Pyfhel                 # só para o BGV (demora vários minutos)
```

Notas:
- No Windows usa `python` e não `python3`, com o ambiente virtual ativo.
- O `pip install Pyfhel` pode falhar no Windows se o caminho de compilação for longo ou tiver acentos; compilar com uma pasta temporária curta (`$env:TEMP="C:\t"; $env:TMP="C:\t"`) ou usar o WSL/Linux resolve.

## 8. Como correr

Corre a demo a partir da raiz do repositório. Cada execução gera e grava chaves novas.

```bash
python ckks/run_demo.py      # ou bfv/run_demo.py / bgv/run_demo.py
```

Resultado esperado (`monthly_income`, 5000 linhas):

| Esquema | Média | Variância | Nota |
|---|---|---|---|
| em claro (pandas) | 6990,7198 | 7298800,10 | referência |
| CKKS | ≈ 6990,72 | ≈ 7298800,16 | aproximado (erro relativo da variância ≈ 10⁻⁸ com escala 2⁵⁰) |
| BFV | 6990,72 | 7298800,10 | exato (soma = 34953599) |
| BGV | 6990,72 | 7298800,10 | exato (soma = 34953599) |

Benchmark:
```powershell
python benchmark/benchmark.py ckks     # ou bfv / bgv
```

### Resultados históricos da demo (máquina de desenvolvimento, uma execução)

Estes tempos vêm de `resultados.txt`. A execução CKKS desse ficheiro antecede a configuração final com escala 2⁵⁰.

| Esquema | geração de chaves | cifra | análise | decifra |
|--------|--------|---------|---------|---------|
| CKKS | – | 0,03 s | 1,5 s | 0,91 s |
| BFV  | – | 0,03 s | 6,83 s | 4,09 s |
| BGV  | 4,66 s | 0,03 s | 5,43 s | 1,89 s |

Os resultados completos do benchmark (10 repetições, média / desvio padrão / mediana) estão em `benchmark/results/results_<esquema>/results_<esquema>_summary.csv`. Na raiz do repositório, `python plot_report_figures.py` regenera os gráficos do relatório em `plots/`. O script `plot_results.py` gera os gráficos em português na mesma pasta.

## 9. Escolha de parâmetros e armadilhas (importante para o relatório)

- **BFV e BGV calculam módulo `t`.** A partir de `t`, o resultado é reduzido módulo `t`. A soma dos quadrados é ≈ 2,8×10¹¹ para 5 000 salários e ≈ 2,8×10¹² para 50 000. O BFV usa o primo 17 592 186 175 489 (45 bits, próximo de 2⁴⁴). O BGV pede ao Pyfhel um primo de 44 bits, também próximo de 2⁴⁴. Ambos suportam os cinco tamanhos medidos. O benchmark verifica a soma dos quadrados face ao módulo do esquema e regista os tamanhos rejeitados em `skipped_<esquema>.csv`.
- **Batching:** os três fluxos usam blocos de até 8192 valores por cifra. Esta é a capacidade de CKKS com N = 16 384. BFV e BGV têm 16 384 slots no SEAL, organizados em duas linhas de 8192. A soma dos slots usa chaves de rotação (Galois). No BGV, o `cumul_add` soma um bloco de 8192 posições com preenchimento a zero.
- **BGV (Pyfhel):** usar `encryptBGV` / `decryptBGV`; o `encryptInt` pertence ao BFV.
- **O CKKS é aproximado** e cada multiplicação consome um "nível": o módulo de coeficientes `[60, 50, 50, 60]` com escala 2⁵⁰ dá níveis suficientes para x·x seguido de × 1/n. Os salários são divididos por 1000 antes de cifrar e o Analyzer divide por n antes de devolver, para os valores caberem no módulo final de 60 bits. Escala 2⁵⁰ reduz o erro relativo da variância de ≈ 1,6×10⁻⁵ (escala 2⁴⁰) para ≈ 8,5×10⁻⁹; escala 2⁶⁰ é rejeitada pelo SEAL (`scale out of bounds`). A comparação está em `benchmark/ckks_precision_experiment.py` e `benchmark/precision_experiment.csv`.
- **A variância é concluída pelo Holder** (E[x²] − média²) depois de decifrar, por isso o Analyzer nunca precisa de mais profundidade multiplicativa.
- **O material público é grande:** as chaves de Galois/relinearização que o Analyzer recebe ocupam ≈ 76 MB (CKKS) e ≈ 446 MB (BFV/BGV), muito mais do que as próprias cifras.

## 10. Notas de segurança

- A chave secreta (pasta `holder/`) **nunca** deve ser enviada para o git nem partilhada com o Analyzer. Está excluída no `.gitignore`.
- O código do Analyzer só carrega ficheiros de `shared/` e nunca toca em `holder/`.
- Os ficheiros cifrados (`*.bin`) são artefactos gerados e não são versionados.
- Assumimos um Analyzer *honest-but-curious* (honesto mas curioso): segue o protocolo mas gostaria de descobrir os dados; não consegue, porque não tem a chave secreta.

## 11. Fluxo de trabalho da equipa

- Fazer `git pull` antes de começar a trabalhar; commits pequenos e com mensagens claras; `git push` quando terminar.
- Cada elemento trabalha na pasta do seu próprio esquema para evitar conflitos de merge.
- Correr sempre `git status` antes de fazer commit e confirmar que `holder/`, `shared/` e `*.bin` não aparecem.

## 12. Uso de IA

Foi usada assistência de IA (Claude) no planeamento, na revisão de código e no apoio à escrita. Todo o código foi executado, testado e compreendido pela equipa. Os detalhes constam do relatório.

## 13. Referências

- Enunciado do projeto, Fase 3 (SP 2026/2027)
- Tutorial TenSEAL: https://sefiks.com/2023/04/10/a-step-by-step-fully-homomorphic-encryption-example-with-tenseal-in-python/
- TenSEAL: https://github.com/OpenMined/TenSEAL
- Documentação do Pyfhel: https://pyfhel.readthedocs.io/
- Microsoft SEAL: https://github.com/microsoft/SEAL