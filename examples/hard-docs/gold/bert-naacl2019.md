## 1. What batch size and how many epochs did the authors use when fine-tuning BERT on the GLUE tasks?
Batch size 32 and 3 epochs. "We use a batch size of 32 and ﬁne-tune for 3 epochs over the data for all GLUE tasks." [bert-naacl2019.pdf, p. 6]

## 2. What fine-tuning hyperparameters (epochs, learning rate, batch size) were used for the SWAG task?
3 epochs, learning rate 2e-5, batch size 16. "We ﬁne-tune the model for 3 epochs with a learning rate of 2e-5 and a batch size of 16." [bert-naacl2019.pdf, p. 7]

## 3. What happened to performance on QNLI, MNLI and SQuAD 1.1 when the next sentence prediction (NSP) task was removed from pre-training?
It hurt significantly. "In Table 5, we show that removing NSP hurts performance signiﬁcantly on QNLI, MNLI, and SQuAD 1.1." [bert-naacl2019.pdf, p. 8]

## 4. In the model-size ablation, how many random restarts of fine-tuning were averaged for each reported Dev set accuracy?
Five. "In this table, we report the average Dev Set accuracy from 5 random restarts of ﬁne-tuning." [bert-naacl2019.pdf, p. 8]

## 5. For how many steps, and approximately how many epochs over the corpus, was BERT pre-trained?
1,000,000 steps, about 40 epochs. "for 1,000,000 steps, which is approximately 40 epochs over the 3.3 billion word corpus." [bert-naacl2019.pdf, p. 13]
