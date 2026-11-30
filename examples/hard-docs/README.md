# Hard-document test

How often does the citation check catch something on real, awkward PDFs? This folder holds a small test set you can rerun with your own model: three public documents, five questions each, and gold answers whose every quote passes `any2llm check`.

| Document | Pages | What makes it hard | Source and license |
| --- | --- | --- | --- |
| `fed-mpr-2025-06.pdf` | 81 | Tables and boxes. The printed page number is the PDF page minus 10. | [Federal Reserve, Monetary Policy Report, June 2025](https://www.federalreserve.gov/monetarypolicy/files/20250620_mprfullreport.pdf). US government work, public domain. |
| `nist-ai-rmf.pdf` | 48 | Category tables and appendices. Roman-numbered front matter, so the printed page is the PDF page minus 5. | [NIST AI 100-1, AI Risk Management Framework 1.0](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf). US government work. |
| `bert-naacl2019.pdf` | 16 | Two columns and an appendix. The proceedings print pages 4171 to 4186. | Devlin et al., [BERT](https://aclanthology.org/N19-1423.pdf), NAACL 2019. CC BY 4.0. |

The PDFs aren't stored here. [`eval_hard_docs.py`](../eval_hard_docs.py) downloads them into `pdfs/` and checks their SHA-256.

## Run it

Ask a local model every question and check its citations:

```sh
python examples/eval_hard_docs.py qwen3:4b-instruct
```

Check an answer from another chat: attach one PDF, paste the prompt below with that file's questions from [`questions/`](questions/), copy the answer to a file, and run `any2llm check examples/hard-docs/pdfs answer.md`.

```text
Answer the questions using only the attached PDF. After every statement, copy the exact words from the PDF that support it in double quotes, then the source in square brackets, like this: "exact words" [bert-naacl2019.pdf, p. 7]. For p., use the page number of the PDF file, counting the first page of the file as page 1, not the number printed on the page.
```

The gold answers are in [`gold/`](gold/), and `any2llm check examples/hard-docs/pdfs examples/hard-docs/gold/bert-naacl2019.md` confirms them.

## Results, November 2026

| Model and setup | Answers fully verified | Problems |
| --- | --- | --- |
| qwen3:4b-instruct through `any2llm ask`, 8,192-token context, laptop RTX 4050, 2 runs | 12 of 15 in both runs | The same 3 in both runs |
| GPT-6.2 Sol in ChatGPT, PDF attached, first answer kept ([answers](chatgpt-answers/)) | 15 of 15 (17 of 17 citations) | None |

The three problems from qwen3:4b-instruct:

- BERT, question 1: it quoted "Batch size: 16, 32" as page 14. It's on page 13, and the check reported that. Its second quote ("Number of epochs: 2, 3, 4") passed because it is on page 14, but it's the hyperparameter search range, not the value used. The check confirms where a quote is, not whether it supports the claim.
- BERT, question 2: it said the SWAG settings are not in the text. They're on page 7. The check flagged the answer only as having no quote.
- Fed report, question 4: it said the report has nothing on the other central banks. It does, on the page it cited. Also flagged only as having no quote.

Time per question with qwen3:4b-instruct: 12 to 40 s for the Fed report, 6 to 57 s for NIST, and 3 to 14 s for BERT.

A frontier chat model given a quote-and-page prompt made no page mistakes here. The small local model reading long documents in parts did, which is where checking every quote pays off. The check can't tell you that a model wrongly said "it's not in the documents", though. It only shows that the answer has nothing to check.

## Limits of this test

- The questions were written from specific sentences, so their wording points at the right passage. Vaguer questions would probably produce more mistakes.
- ChatGPT read the PDF itself, and the local model read any2llm's page-tagged text. This compares two ways of working, not two models.
- 15 questions, two runs of the local model, and one of ChatGPT. Treat it as a sanity check, not a benchmark.
