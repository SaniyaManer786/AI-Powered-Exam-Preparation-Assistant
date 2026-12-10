# Deep Learning RAG Retrieval Quality Evaluation

Generated: `2026-12-04T17:33:54.578465+00:00`
Scope: `IT / BE / Sem-7 / Deep Learning`  |  Top-k: `5`  |  Queries: `19`

## Summary

| Metric | Count / Value |
| --- | ---: |
| Top-1 authoritative relevant | 17 / 19 |
| Top-1 content relevant | 17 / 19 |
| Any authoritative relevant @5 | 19 / 19 |
| Any content relevant @5 | 19 / 19 |
| Source hit @1 | 19 / 19 |
| Source hit @5 | 19 / 19 |
| MRR (authoritative) | 0.9342 |
| Average keyword coverage @5 | 0.8526 |
| Image-linked top-5 results | 13 |
| Missing image files | 0 |
| Duplicate pairs | 0 |
| Queries with same-page crowding | 3 |
| Queries with issues | 11 / 19 |

## Per-Query Results

| ID | Category | Top-1 source/page | Top-1 rel | First rel rank | Rel @5 | Images | Query |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| Q01 | fundamentals | deep-learning-interview-questions-geeksforgeeks-e99f889e6c.md p=None | yes | 1 | 5 | 3 | What is deep learning and how does it differ from machine learning? |
| Q02 | fundamentals | Deep Learning Book 3.pdf p=20 | yes | 1 | 5 | 0 | What are the main challenges of deep learning? |
| Q03 | fundamentals | Deep Learning Book 2.pdf p=5 | yes | 1 | 5 | 2 | What is representation learning? |
| Q04 | neural_networks | deep-learning-interview-questions-geeksforgeeks-e99f889e6c.md p=None | yes | 1 | 4 | 2 | How does a perceptron work and what are its limitations? |
| Q05 | neural_networks | Deep Learning Book 2.pdf p=15 | yes | 1 | 3 | 1 | Explain activation functions and their role in neural networks. |
| Q06 | backpropagation | Deep Learning Book 1.pdf p=220 | yes | 1 | 3 | 0 | How does backpropagation compute gradients in a neural network? |
| Q07 | backpropagation | Deep Learning Book 3.pdf p=187 | yes | 1 | 4 | 0 | What is the chain rule and how is it used in backpropagation? |
| Q08 | optimization | Deep Learning Book 3.pdf p=438 | no | 4 | 2 | 1 | Explain stochastic gradient descent and its variants. |
| Q09 | optimization | Deep Learning Book 1.pdf p=324 | yes | 1 | 5 | 0 | What are momentum, RMSProp, and Adam used for? |
| Q10 | optimization | deep-learning-interview-questions-geeksforgeeks-e99f889e6c.md p=None | yes | 1 | 5 | 0 | What are vanishing and exploding gradients? |
| Q11 | cnn | Deep Learning Book 1.pdf p=346 | yes | 1 | 5 | 0 | Explain convolution and pooling in convolutional neural networks. |
| Q12 | cnn | convolutional-neural-network-cnn-in-deep-learning-geeksforgeeks-c5fb783a0e.md p=None | no | 2 | 2 | 1 | How are feature maps produced in a CNN? |
| Q13 | rnn | Deep Learning Book 1.pdf p=389 | yes | 1 | 5 | 0 | How do recurrent neural networks process sequential data? |
| Q14 | lstm | Deep Learning Book 1.pdf p=427 | yes | 1 | 4 | 0 | What problem do LSTM gates solve in RNNs? |
| Q15 | regularization | Deep Learning Book 1.pdf p=245 | yes | 1 | 3 | 0 | What is regularization and why is it used? |
| Q16 | regularization | Deep Learning Book 1.pdf p=281 | yes | 1 | 3 | 0 | Explain dropout and weight decay. |
| Q17 | autoencoders | deep-learning-interview-questions-geeksforgeeks-e99f889e6c.md p=None | yes | 1 | 5 | 0 | What is an autoencoder used for? |
| Q18 | hyperparameters | Deep Learning Book 3.pdf p=111 | yes | 1 | 3 | 3 | What are hyperparameters and how are learning rate and batch size chosen? |
| Q19 | hyperparameters | Deep Learning Book 1.pdf p=268 | yes | 1 | 3 | 0 | How does early stopping work? |

## Issues

### Q04 - How does a perceptron work and what are its limitations?

- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `very_short_chunk`: Top-5 chunk is shorter than 80 characters and is likely a heading or fragment.

### Q05 - Explain activation functions and their role in neural networks.

- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q06 - How does backpropagation compute gradients in a neural network?

- `same_page_crowding`: 2 top-5 chunks come from Deep Learning Book 1.pdf, page 220.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q07 - What is the chain rule and how is it used in backpropagation?

- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q08 - Explain stochastic gradient descent and its variants.

- `top1_not_authoritative_relevant`: Top-1 chunk is not from an expected source with the required concepts.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `very_short_chunk`: Top-5 chunk is shorter than 80 characters and is likely a heading or fragment.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q12 - How are feature maps produced in a CNN?

- `top1_not_authoritative_relevant`: Top-1 chunk is not from an expected source with the required concepts.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q14 - What problem do LSTM gates solve in RNNs?

- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q15 - What is regularization and why is it used?

- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q16 - Explain dropout and weight decay.

- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q18 - What are hyperparameters and how are learning rate and batch size chosen?

- `same_page_crowding`: 3 top-5 chunks come from Deep Learning Book 2.pdf, page 11.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

### Q19 - How does early stopping work?

- `same_page_crowding`: 2 top-5 chunks come from Deep Learning Book 1.pdf, page 264.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.
- `source_hit_chunk_off_topic`: Expected source appeared, but the chunk did not satisfy the concept groups.

## Recommendations

- Prioritize the Q08 and Q12 top-1 misses before answer generation; both first-hit failures are ranking issues, not corpus gaps.
- Add a small section/title boost for exact technique names such as `SGD` and `feature map`; avoid a hard source filter.
- Down-rank heading-only fragments shorter than 80 characters at retrieval time.
- Cap same source/page results at two per top-5 list to reduce Q18 and Q19 crowding.
- Review Book 2 page 11 OCR/chunk boundaries, which contain fragmented words and compete with stronger Book 3/hyperparameter chunks.
- Keep image references as metadata-only until visual retrieval is explicitly in scope; all 13 referenced image files currently exist.
