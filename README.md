# SP 2026/2027 — Fase 3: Privacidade com Encriptação Homomórfica

## 1. Visão geral

O projeto demonstra cálculos sobre dados cifrados através de encriptação homomórfica. Há dois papéis:

- **Data Holder** — possui os dados, gera as chaves, cifra os dados e decifra o resultado. É o único interveniente que possui a chave secreta.
- **Data Analyzer** — recebe apenas dados cifrados e material público, calcula sobre as cifras e devolve um resultado cifrado.

São comparados três esquemas: CKKS e BFV com TenSEAL, e BGV com Pyfhel.

## 2. Cenário e dataset

Uma empresa pede a um fornecedor externo estatísticas sobre a coluna `monthly_income` sem revelar salários individuais. O Analyzer calcula a soma e a soma dos quadrados; o Holder obtém a média e a variância depois da decifra.

O ficheiro `data/employee_attrition_hr_2026.csv` contém 5000 linhas. Para essas linhas, a soma de referência é `34953599`, a média é `6990,7198` e a variância populacional é aproximadamente `7298800,097`.

## 3. Esquemas

| | CKKS | BFV | BGV |
|---|---|---|---|
| Biblioteca | TenSEAL | TenSEAL | Pyfhel (backend SEAL) |
| Dados | reais aproximados | inteiros exatos módulo `t` | inteiros exatos módulo `t` |
| Resultado | aproximado | exato, sem overflow | exato, sem overflow |
| Divisão por `n` | Analyzer, por multiplicação por `1/n` | Holder | Holder |
| Parâmetros | `N=16384`, escala `2^50`, módulos `[60,50,50,60]` | `N=16384`, `t=1099511922689` | `N=2^14`, `t_bits=40` |

Os parâmetros CKKS foram escolhidos a partir da experiência de precisão; a matemática do fluxo permanece igual.

## 4. Estrutura

```text
.
├── README.md
├── requirements.txt
├── data/
│   └── employee_attrition_hr_2026.csv
├── common/
│   ├── dataset.py
│   └── io_utils.py
├── ckks/                     # Holder, Analyzer e demo CKKS
├── bfv/                      # Holder, Analyzer e demo BFV
├── bgv/                      # Holder, Analyzer e demo BGV
├── benchmark/
│   ├── benchmark.py
│   ├── initial_results/      # resultados iniciais preservados
│   ├── new_results/          # destino dos próximos benchmarks
│   └── work/                 # temporário e ignorado pelo Git
├── tests/                    # testes pytest rápidos
└── resultados.txt
```

As pastas `<esquema>/holder/` e `<esquema>/shared/` são geradas pelas demos. A primeira contém a chave secreta e metadados privados; a segunda contém apenas material público, dados cifrados e resultados cifrados. `holder/`, `shared/` e `benchmark/work/` estão no `.gitignore`; `initial_results/` e `new_results/` não estão ignoradas.

## 5. Componentes e interface

`common/dataset.py` localiza o CSV a partir da raiz do repositório. `common/io_utils.py` grava e lê listas de blobs binários, mantendo a troca Holder/Analyzer baseada em ficheiros.

Cada `holder.py` disponibiliza:

- `make_context()` para geração do contexto e chaves;
- `save_keys(...)` para separar a chave secreta do material público;
- `load_secret(...)` para carregar o contexto secreto;
- `encrypt(values, filename, ctx=None)`;
- `decrypt(filename, ctx=None, n=None)`.

Se `ctx` não for fornecido, o Holder usa caminhos calculados a partir do seu próprio ficheiro. Se ainda não houver chaves, cria-as. O número de valores é guardado em `holder/metadata.json`, nunca em `shared/`, num dicionário por nome de ficheiro, por exemplo `{"enc_data.bin": {"n": 5000}}`; cada cifra nova atualiza apenas a sua entrada. O formato antigo `{"n": 5000}` continua a ser aceite.

Sem o argumento `n`, `decrypt()` associa `<prefixo>_result.bin` a `<prefixo>_data.bin`; assim, `enc_result.bin` usa `enc_data.bin`. Para outros nomes, usa `enc_data.bin` como fallback. Se a entrada não existir, é levantado um erro que pede `n` explicitamente. A função continua a imprimir os resultados e devolve um dicionário não arredondado com `n`, `mean` e `variance`; BFV/BGV devolvem também `sum` e `sum_sq` como inteiros Python.

Cada `analyzer.py` separa `load_public(...)` de `analyze_with_context(...)`. O wrapper `analyze(...)` mantém a interface anterior. O Analyzer recebe apenas caminhos de material público e nunca lê a pasta `holder/`.

## 6. Instalação

Requer Python 3.10 ou superior.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No Ubuntu/WSL com Python 3.14, instala primeiro os headers usados para compilar o Pyfhel:

```bash
sudo apt install python3.14-dev
```

O Pyfhel só é necessário para BGV e pode demorar vários minutos a compilar, exigindo os headers de desenvolvimento do Python, CMake e um compilador C++17. Em Windows, WSL costuma evitar problemas com caminhos longos. Se não for instalado, os testes BGV são ignorados de forma limpa.

## 7. Como correr

Os scripts calculam a raiz através de `Path(__file__)`; não é necessário definir `PYTHONPATH` nem mudar para a pasta do esquema.

```bash
python ckks/run_demo.py
python bfv/run_demo.py
python bgv/run_demo.py
```

As demos mostram as mesmas fronteiras de medição nos três esquemas: `keygen`, `save_keys`, `encrypt`, `analyzer_load`, `analyzer_compute`, `holder_load_secret` e `decrypt`.

Testes:

```bash
pytest -q
```

## 8. Benchmark

Uso geral, a partir de qualquer diretório:

```bash
python benchmark/benchmark.py <ckks|bfv|bgv> [repeticoes] \
  [--sizes 100 1000 5000 10000 50000] [--out PASTA]
```

`python benchmark/benchmark.py ckks 10` mantém a compatibilidade anterior. Por defeito são usadas 10 repetições, os tamanhos `100 1000 5000 10000 50000` e o destino `benchmark/new_results/`, calculado a partir da localização do script.

Até 5000 linhas são usados dados reais pela ordem do CSV. Para tamanhos maiores, a coluna completa é repetida ciclicamente; o CSV regista `data_source=real|replicated`. As referências em claro são calculadas sobre o vetor efetivamente usado.

O raw CSV inclui:

- `n_chunks`, `true_sum`, `true_sum_sq`, `true_mean` e `true_var`;
- `keygen_s`, apenas para `make_context()`;
- `save_keys_s`, para serialização e escrita de chaves;
- `encrypt_s`;
- `analyzer_load_s` e `analyzer_compute_s`;
- `analyze_s`, igual a load + compute, por compatibilidade;
- `holder_load_secret_s` e `decrypt_s`;
- tamanhos de dados cifrados, resultado, material público e material secreto;
- erros de média/variância;
- `exact_sum_ok` e `exact_sumsq_ok` em BFV/BGV.

O summary CSV contém média, desvio padrão e mediana das métricas. A precisão é calculada diretamente a partir dos valores devolvidos por `decrypt()`, sem analisar texto impresso. Se algum tamanho for ignorado, o benchmark cria também `skipped_<esquema>.csv`, com as colunas `scheme`, `n_rows` e `reason`.

Com os dados atuais, a soma dos quadrados é `561689634190` para 10000 linhas e `2808448170950` para 50000. O último valor excede o módulo de 40 bits, por isso o benchmark executa 50000 apenas em CKKS e mostra um `SKIP` claro em BFV/BGV. No BGV também é verificado o módulo efetivamente criado pelo Pyfhel.

## 9. Resultados iniciais

A tabela seguinte contém **resultados iniciais**, preservados em `benchmark/initial_results/`. Deve ser substituída pelos resultados produzidos em `benchmark/new_results/` depois de correr o novo benchmark.

| Esquema | geração de chaves | cifra | análise | decifra |
|---|---:|---:|---:|---:|
| CKKS | — | 0,03 s | 1,50 s | 0,91 s |
| BFV | — | 0,03 s | 6,83 s | 4,09 s |
| BGV | 4,66 s | 0,03 s | 5,43 s | 1,89 s |

Para 5000 linhas, BFV e BGV mantêm exatamente `sum=34953599`; CKKS permanece aproximado. Os antigos erros reportados para BFV/BGV resultavam da leitura de valores arredondados no texto impresso, não de erro homomórfico. O benchmark atual compara os inteiros devolvidos diretamente.

## 10. Escolha de parâmetros e armadilhas

- BFV e BGV trabalham módulo `t`. Um resultado igual ou superior a `t` perde informação por overflow; por isso o benchmark não executa tamanhos inseguros.
- Cada cifra contém até 8192 valores nesta implementação. A soma de slots exige chaves de rotação e, no Pyfhel, `cumul_add` usa um número de elementos que é potência de dois.
- No BGV usam-se `encryptBGV` e `decryptBGV`; `encryptInt` pertence ao BFV.
- O CKKS é aproximado. A experiência em `benchmark/precision_experiment.csv` mostrou que `[60,50,50,60]` com escala `2^50` reduz o viés relativo da média de aproximadamente `1,43e-6` para `1,92e-9` e o da variância de `1,64e-5` para `8,54e-9`; a escala `2^60` foi rejeitada pelo TenSEAL. Os salários continuam a ser divididos por `SCALE_DIV=1000` para os valores caberem no módulo final de 60 bits, e a variância é concluída pelo Holder.
- O material público é grande: aproximadamente 76 MB em CKKS e 446 MB em BFV/BGV.
- **BFV e BGV usam wrappers diferentes:** BFV usa TenSEAL e BGV usa Pyfhel. Diferenças de tempo podem, portanto, incluir overhead das bibliotecas e não apenas diferenças entre os esquemas criptográficos.

## 11. Segurança

- A chave secreta fica exclusivamente em `<esquema>/holder/`, que não deve ser partilhada nem versionada.
- O Analyzer carrega apenas ficheiros em `shared/` ou num diretório público temporário equivalente.
- Os metadados com `n` são exclusivos do Holder.
- O modelo assumido é *honest-but-curious*: o Analyzer segue o protocolo, mas não consegue decifrar os dados.

## 12. Uso de IA e referências

Foi usada assistência de IA no planeamento, revisão e escrita; o código deve ser validado pela equipa.

- Enunciado do projeto, Fase 3 (SP 2026/2027)
- [Tutorial TenSEAL](https://sefiks.com/2023/04/10/a-step-by-step-fully-homomorphic-encryption-example-with-tenseal-in-python/)
- [TenSEAL](https://github.com/OpenMined/TenSEAL)
- [Pyfhel](https://pyfhel.readthedocs.io/)
- [Microsoft SEAL](https://github.com/microsoft/SEAL)
