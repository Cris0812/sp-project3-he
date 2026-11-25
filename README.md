# SP 2026/2027 — Phase 3: Privacy Through Homomorphic Encryption

Segurança e Privacidade (Security and Privacy) 2026/2027 — Phase 3 project.

**Group**
- Cristiana Mortágua — 2023212004
- Pedro Oliveira — 2026199250
- Tiago Vital — 2026183671

**Deadline:** 13 December 2026 (final report + defense with live demo)

---

## 1. Overview

This project demonstrates computation on encrypted data using Fully Homomorphic Encryption (FHE), with two roles:

- **Data Holder** — owns the data, generates the keys, encrypts and decrypts. It is the only party with the secret key.
- **Data Analyzer** — receives only the ciphertexts and the public context, computes on the encrypted data and returns an encrypted result. It never sees plaintext.

Each group member implements the same scenario with a different FHE scheme, and the schemes are compared in terms of efficiency (time, size, accuracy).

## 2. Scenario

A company (Data Holder) outsources salary statistics to an external cloud provider (Data Analyzer) without revealing individual salaries. The Analyzer computes, over encrypted values:

- sum and mean of `monthly_income`
- sum of squares (used by the Holder to obtain the variance)

## 3. Dataset

`data/employee_attrition_hr_2026.csv` — 5000 rows, 29 columns, no missing values (same dataset used in Phase 2).
Column used: `monthly_income` (integer, 1500–21609).

## 4. Schemes and responsibilities

| Scheme | Library | Member | Status |
|--------|---------|--------|--------|
| CKKS | TenSEAL | Cristiana | TODO |
| BFV  | TenSEAL | Pedro     | TODO |
| BGV  | Pyfhel  | Tiago     | TODO |

*(Update the status column as work progresses; assignments can be adjusted by the group.)*

## 5. Repository structure

```
.
├── README.md
├── .gitignore
├── data/                 # dataset
├── common/               # shared helpers (I/O, dataset loading)
├── ckks/                 # holder.py, analyzer.py, run_demo.py
├── bfv/                  # holder.py, analyzer.py, run_demo.py
├── bgv/                  # holder.py, analyzer.py, run_demo.py
├── benchmark/            # benchmark scripts, CSV results, plots
└── report/               # final report (PDF is not tracked by git)
```

## 6. Requirements

- Python 3.10+ (TenSEAL also works on 3.8+)
- `tenseal`, `pandas`, `numpy`, `matplotlib`
- `Pyfhel` (BGV only; compiled from source, needs a C++17 compiler and CMake)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install tenseal pandas numpy matplotlib
pip install Pyfhel                 # only for BGV
```

On Windows, WSL or Docker is recommended.

## 7. How to run

Each scheme folder is self-contained. Example (to be completed per scheme):

```bash
cd ckks
PYTHONPATH=.. python3 run_demo.py
```

The demo performs the full flow:

1. **Holder:** generate context/keys, encrypt the data → `enc_data.bin`, `public.ctx`
2. **Analyzer:** load only `public.ctx` and `enc_data.bin`, compute on ciphertexts → `enc_result.bin`
3. **Holder:** decrypt `enc_result.bin` and compare with plaintext results

## 8. Benchmark

Metrics per scheme: key generation time, encryption time, analysis time, decryption time, ciphertext/context sizes, and accuracy (absolute/relative error vs. plaintext).
Methodology: several dataset sizes, 10 repetitions each, mean / standard deviation / median, results saved as CSV in `benchmark/`.

## 9. Security notes

- The secret key (`holder_secret.ctx`) must **never** be committed or shared with the Analyzer. It is excluded in `.gitignore`.
- Ciphertext files (`enc_*.bin`) are generated artifacts and are not tracked.
- Only `public.ctx` (no secret key) is given to the Analyzer.

## 10. Team workflow

- `git pull` before starting work; small commits with clear messages; `git push` when done.
- Each member works in their own scheme folder to avoid merge conflicts.

## 11. Use of AI

AI assistance (Claude) was used for planning and code review. All code was run, tested and understood by the team. Details are in the report.
