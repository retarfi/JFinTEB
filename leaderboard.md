# Leaderboard
This leaderboard shows the results of JFinTEB evaluations. The scores are all multiplied by 100.

## Summary

The summary shows the average scores within each task. The average score is the average of scores by dataset.

| Model                             | Avg.      | Classification   | Retrieval   | Clustering   |
|:----------------------------------|:----------|:-----------------|:------------|:-------------|
| sarashina-embedding-v1-1b         | **80.89** | **81.85**        | 93.47       | 24.87        |
| ruri-v3-310m                      | 79.33     | 79.23            | 92.71       | 26.39        |
| ruri-v3-130m                      | 79.12     | 79.28            | 92.24       | 25.67        |
| text-embedding-3-large            | 78.92     | 77.92            | 92.88       | **29.12**    |
| GLuCoSE-base-ja-v2                | 78.70     | 79.10            | 91.37       | 25.67        |
| ruri-v3-30m                       | 77.98     | 78.56            | 90.45       | 24.64        |
| ruri-v3-70m                       | 77.97     | 78.49            | 90.68       | 23.94        |
| jina-embeddings-v3                | 77.96     | 75.40            | **94.05**   | 28.91        |
| multilingual-e5-large             | 77.19     | 76.05            | 91.67       | 26.08        |
| multilingual-e5-small             | 75.09     | 73.20            | 89.72       | 27.98        |
| multilingual-e5-base              | 74.71     | 73.60            | 88.42       | 26.58        |
| text-embedding-3-small            | 74.63     | 74.21            | 87.05       | 27.49        |
| bert-base-japanese-fin-additional | 59.27     | 78.96            | 39.93       | 18.51        |
| bert-base-japanese                | 56.84     | 77.50            | 35.48       | 18.32        |

## Classification
| Model                             | Avg.      | chABSA    | Domain    | Horizon   | Sentiment   | Wikinews   | Industry17   |
|:----------------------------------|:----------|:----------|:----------|:----------|:------------|:-----------|:-------------|
| sarashina-embedding-v1-1b         | **81.85** | **96.03** | 78.20     | 82.40     | 55.67       | **96.69**  | **82.10**    |
| ruri-v3-130m                      | 79.28     | 90.34     | 76.88     | 83.14     | 55.02       | 94.48      | 75.79        |
| ruri-v3-310m                      | 79.23     | 95.09     | 76.57     | 83.09     | 53.51       | 92.71      | 74.40        |
| GLuCoSE-base-ja-v2                | 79.10     | 92.76     | 76.26     | 80.60     | 50.36       | 95.50      | 79.13        |
| bert-base-japanese-fin-additional | 78.96     | 94.88     | 75.12     | 81.55     | 50.98       | 93.37      | 77.83        |
| ruri-v3-30m                       | 78.56     | 90.85     | 76.69     | 80.18     | 51.19       | 95.02      | 77.45        |
| ruri-v3-70m                       | 78.49     | 92.60     | 76.76     | 81.34     | 52.76       | 94.48      | 73.03        |
| text-embedding-3-large            | 77.92     | 93.40     | **80.63** | **84.43** | **57.38**   | 93.33      | 58.32        |
| bert-base-japanese                | 77.50     | 92.05     | 74.16     | 81.65     | 49.95       | 93.91      | 73.30        |
| multilingual-e5-large             | 76.05     | 93.16     | 79.34     | 82.63     | 55.63       | 94.98      | 50.56        |
| jina-embeddings-v3                | 75.40     | 91.29     | 79.69     | 82.28     | 55.23       | 93.83      | 50.10        |
| text-embedding-3-small            | 74.21     | 87.46     | 78.72     | 80.83     | 52.07       | 94.41      | 51.76        |
| multilingual-e5-base              | 73.60     | 89.85     | 78.01     | 81.52     | 52.46       | 85.84      | 53.88        |
| multilingual-e5-small             | 73.20     | 87.41     | 79.02     | 77.00     | 49.07       | 94.41      | 52.27        |

## Retrieval
| Model                             | Avg.      | JaFIn     | PFMT      | Wikinews   | Wikipedia   |
|:----------------------------------|:----------|:----------|:----------|:-----------|:------------|
| jina-embeddings-v3                | **94.05** | **86.42** | **97.47** | **93.53**  | **98.78**   |
| sarashina-embedding-v1-1b         | 93.47     | 86.34     | 95.49     | 93.29      | 98.76       |
| text-embedding-3-large            | 92.88     | 84.74     | 95.84     | 93.26      | 97.66       |
| ruri-v3-310m                      | 92.71     | 85.30     | 95.67     | 93.14      | 96.75       |
| ruri-v3-130m                      | 92.24     | 84.12     | 95.37     | 93.47      | 96.01       |
| multilingual-e5-large             | 91.67     | 83.40     | 93.29     | 92.18      | 97.83       |
| GLuCoSE-base-ja-v2                | 91.37     | 81.07     | 94.13     | 92.40      | 97.89       |
| ruri-v3-70m                       | 90.68     | 82.51     | 95.14     | 93.14      | 91.94       |
| ruri-v3-30m                       | 90.45     | 81.14     | 93.69     | 92.88      | 94.09       |
| multilingual-e5-small             | 89.72     | 77.68     | 92.51     | 90.72      | 97.97       |
| multilingual-e5-base              | 88.42     | 76.88     | 90.55     | 90.39      | 95.86       |
| text-embedding-3-small            | 87.05     | 76.35     | 93.74     | 90.17      | 87.95       |
| bert-base-japanese-fin-additional | 39.93     | 35.29     | 49.96     | 52.65      | 21.82       |
| bert-base-japanese                | 35.48     | 29.66     | 40.42     | 55.66      | 16.19       |

## Clustering
| Model                             | Avg.      | Reason    |
|:----------------------------------|:----------|:----------|
| text-embedding-3-large            | **29.12** | **29.12** |
| jina-embeddings-v3                | 28.91     | 28.91     |
| multilingual-e5-small             | 27.98     | 27.98     |
| text-embedding-3-small            | 27.49     | 27.49     |
| multilingual-e5-base              | 26.58     | 26.58     |
| ruri-v3-310m                      | 26.39     | 26.39     |
| multilingual-e5-large             | 26.08     | 26.08     |
| ruri-v3-130m                      | 25.67     | 25.67     |
| GLuCoSE-base-ja-v2                | 25.67     | 25.67     |
| sarashina-embedding-v1-1b         | 24.87     | 24.87     |
| ruri-v3-30m                       | 24.64     | 24.64     |
| ruri-v3-70m                       | 23.94     | 23.94     |
| bert-base-japanese-fin-additional | 18.51     | 18.51     |
| bert-base-japanese                | 18.32     | 18.32     |

