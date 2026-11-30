1. GLUE fine-tuning: The authors used a batch size of 32 and fine-tuned BERT for 3 epochs across all GLUE tasks.
"We use a batch size of 32 and fine-tune for 3 epochs over the data for all GLUE tasks." [bert-naacl2019.pdf, p. 6]

2. SWAG fine-tuning: The authors used 3 epochs, a learning rate of 2e-5 (0.00002), and a batch size of 16.
"We fine-tune the model for 3 epochs with a learning rate of 2e-5 and a batch size of 16." [bert-naacl2019.pdf, p. 7]

3. Effect of removing NSP: Removing the next sentence prediction task from pre-training significantly decreased performance on QNLI, MNLI, and SQuAD 1.1.
"In Table 5, we show that removing NSP hurts performance significantly on QNLI, MNLI, and SQuAD 1.1." [bert-naacl2019.pdf, p. 8]

4. Model-size ablation: Each reported Dev set accuracy was averaged across 5 random restarts of fine-tuning.
"In this table, we report the average Dev Set accuracy from 5 random restarts of fine-tuning." [bert-naacl2019.pdf, p. 8]

5. BERT pre-training duration: BERT was pre-trained for 1,000,000 steps, corresponding to approximately 40 epochs over the 3.3 billion word corpus.
"for 1,000,000 steps, which is approximately 40 epochs over the 3.3 billion word corpus." [bert-naacl2019.pdf, p. 13]
