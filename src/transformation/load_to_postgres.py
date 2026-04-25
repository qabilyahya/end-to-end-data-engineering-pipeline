"""
SciPulse - Chargement des donnees ArXiv depuis Elasticsearch vers PostgreSQL
Usage :
    python -m src.transformation.load_to_postgres
"""

import sys
import time

import pandas as pd
import psycopg2 as psycopg
from elasticsearch import Elasticsearch, helpers

ES_HOST = "http://localhost:9200"
PG_DSN  = "host=localhost port=5432 dbname=scipulse user=scipulse password=scipulse"


def extract_from_es(es, max_docs=200000):
    docs = []
    print("Extraction depuis Elasticsearch...")

    for hit in helpers.scan(es, index="arxiv-papers", size=1000):
        src = hit["_source"]
        docs.append({
            "arxiv_id":         src.get("arxiv_id"),
            "title":            src.get("title"),
            "abstract":         src.get("abstract"),
            "authors_flat":     src.get("authors_flat"),
            "categories":       ",".join(src.get("categories", [])) if src.get("categories") else None,
            "primary_category": src.get("primary_category"),
            "date_published":   src.get("date_published"),
            "date_updated":     src.get("date_updated"),
            "doi":              src.get("doi"),
        })

        if len(docs) % 25000 == 0 and len(docs) > 0:
            print("  " + str(len(docs)) + " extraits...")

        if len(docs) >= max_docs:
            break

    df = pd.DataFrame(docs)
    print("  " + str(len(df)) + " articles extraits depuis Elasticsearch")
    return df


def load_to_postgres(df):
    print("\nChargement dans PostgreSQL...")

    conn = psycopg.connect(PG_DSN)
    cur = conn.cursor()

    cur.execute("DROP TABLE IF EXISTS public.arxiv_papers_raw;")
    cur.execute("""
        CREATE TABLE public.arxiv_papers_raw (
            arxiv_id         TEXT PRIMARY KEY,
            title            TEXT,
            abstract         TEXT,
            authors_flat     TEXT,
            categories       TEXT,
            primary_category TEXT,
            date_published   TEXT,
            date_updated     TEXT,
            doi              TEXT
        );
    """)
    conn.commit()
    print("  Table arxiv_papers_raw creee")

    columns = [
        "arxiv_id", "title", "abstract", "authors_flat",
        "categories", "primary_category", "date_published",
        "date_updated", "doi",
    ]

    df = df[columns].where(pd.notnull(df[columns]), None)
    rows = [tuple(row) for row in df.itertuples(index=False, name=None)]

    start = time.time()
    batch_size = 5000
    total = 0

    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        cur.executemany(
            """INSERT INTO public.arxiv_papers_raw
               (arxiv_id, title, abstract, authors_flat, categories,
                primary_category, date_published, date_updated, doi)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (arxiv_id) DO NOTHING""",
            batch
        )
        conn.commit()
        total += len(batch)
        print("  " + str(total) + " lignes inserees...")

    elapsed = time.time() - start

    cur.execute("SELECT COUNT(*) FROM public.arxiv_papers_raw;")
    count = cur.fetchone()[0]
    print("  " + str(count) + " lignes inserees en " + f"{elapsed:.1f}" + "s")

    cur.close()
    conn.close()


if __name__ == "__main__":
    print()
    print("SciPulse - Chargement ArXiv vers PostgreSQL")
    print()

    es = Elasticsearch(ES_HOST)
    try:
        es.info()
        print("Connecte a Elasticsearch")
    except Exception as e:
        print("Connexion impossible : " + str(e))
        sys.exit(1)

    df = extract_from_es(es)
    load_to_postgres(df)

    print()
    print("Donnees pretes pour dbt !")
    print()
