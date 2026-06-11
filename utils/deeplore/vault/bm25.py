import math
from typing import List

class SimpleBM25:
    def __init__(self, corpus: List[List[str]], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size = len(corpus)
        self.avg_doc_len = sum(len(doc) for doc in corpus) / self.corpus_size if self.corpus_size > 0 else 0
        self.doc_freqs = []
        self.idf = {}
        self.doc_len = []
        self._initialize(corpus)

    def _initialize(self, corpus):
        df = {}
        for document in corpus:
            self.doc_len.append(len(document))
            frequencies = {}
            for word in document:
                frequencies[word] = frequencies.get(word, 0) + 1
            self.doc_freqs.append(frequencies)
            for word in set(document):
                df[word] = df.get(word, 0) + 1
        for word, freq in df.items():
            self.idf[word] = math.log(1 + (self.corpus_size - freq + 0.5) / (freq + 0.5))

    def get_scores(self, query: List[str]) -> List[float]:
        scores = [0.0] * self.corpus_size
        for q in query:
            q_idf = self.idf.get(q, 0)
            if q_idf == 0:
                continue
            for i, doc_freq in enumerate(self.doc_freqs):
                f = doc_freq.get(q, 0)
                if f == 0:
                    continue
                norm = 1 - self.b + self.b * (self.doc_len[i] / self.avg_doc_len)
                score = q_idf * (f * (self.k1 + 1)) / (f + self.k1 * norm)
                scores[i] += score
        return scores
