"""
SciPulse - Extraction de donnees depuis Elasticsearch vers Pandas
Usage :
    python -m src.quality.extract_for_validation
"""

import pandas as pd
from elasticsearch import Elasticsearch, helpers

ES_HOST = "http://localhost:9200"


def extract_arxiv(es, index="arxiv-papers", max_docs=10000):
    docs = []
    query = {"query": {"match_all": {}}, "size": max_docs}

    for hit in helpers.scan(es, index=index, query=query, size=1000, preserve_order=False):
        source = hit["_source"]
        docs.append({
            "arxiv_id":         source.get("arxiv_id"),
            "title":            source.get("title"),
            "abstract":         source.get("abstract"),
            "authors_flat":     source.get("authors_flat"),
            "categories":       source.get("categories"),
            "primary_category": source.get("primary_category"),
            "date_published":   source.get("date_published"),
            "date_updated":     source.get("date_updated"),
            "doi":              source.get("doi"),
        })
        if len(docs) >= max_docs:
            break

    df = pd.DataFrame(docs)
    print(f"Extrait {len(df):,} articles ArXiv depuis '{index}'")
    print(f"Colonnes : {list(df.columns)}")
    return df


def extract_hn(es, index="hn-items", max_docs=5000):
    docs = []
    for hit in helpers.scan(es, index=index, query={"query": {"match_all": {}}}, size=500):
        source = hit["_source"]
        docs.append({
            "hn_id":           source.get("hn_id"),
            "type":            source.get("type"),
            "by":              source.get("by"),
            "time":            source.get("time"),
            "title":           source.get("title"),
            "url":             source.get("url"),
            "text":            source.get("text"),
            "score":           source.get("score"),
            "descendants":     source.get("descendants"),
            "arxiv_id_linked": source.get("arxiv_id_linked"),
        })
        if len(docs) >= max_docs:
            break

    df = pd.DataFrame(docs)
    print(f"Extrait {len(df):,} items HN depuis '{index}'")
    return df


if __name__ == "__main__":
    es = Elasticsearch(ES_HOST)
    print("\nExtraction des donnees pour validation\n")
    df_arxiv = extract_arxiv(es)
    print()
    print(df_arxiv.info())
    print()
    print(df_arxiv.head(3).to_string())
    print()
    df_hn = extract_hn(es)
    print()
    print(df_hn.info())