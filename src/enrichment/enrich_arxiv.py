"""
SciPulse - Enrichissement ArXiv : TF-IDF + croisement Hacker News
Usage :
    python -m src.enrichment.enrich_arxiv --max 10000
    python -m src.enrichment.enrich_arxiv
"""

import argparse
import sys
import time

from elasticsearch import Elasticsearch, helpers
from sklearn.feature_extraction.text import TfidfVectorizer
import numpy as np

ES_HOST = "http://localhost:9200"


def extract_keywords_tfidf(es, max_docs=50000, top_n=8):
    print("  Extraction des abstracts (max " + str(max_docs) + ")...")

    arxiv_ids = []
    abstracts = []

    for hit in helpers.scan(es, index="arxiv-papers", size=1000,
                             query={"query": {"exists": {"field": "abstract"}}}):
        src = hit["_source"]
        abstract = src.get("abstract", "")
        if abstract and len(abstract.strip()) > 50:
            arxiv_ids.append(src.get("arxiv_id"))
            abstracts.append(abstract)
        if len(abstracts) >= max_docs:
            break

    print("  " + str(len(abstracts)) + " articles avec abstract valide")

    print("  Calcul TF-IDF...")
    start = time.time()
    vectorizer = TfidfVectorizer(
        max_features=5000,
        stop_words="english",
        ngram_range=(1, 2),
        min_df=3,
        max_df=0.85,
    )
    tfidf_matrix = vectorizer.fit_transform(abstracts)
    elapsed = time.time() - start
    print("  Matrice " + str(tfidf_matrix.shape[0]) + " docs x " + str(tfidf_matrix.shape[1]) + " termes (" + f"{elapsed:.1f}" + "s)")

    feature_names = vectorizer.get_feature_names_out()

    print("  Extraction des top " + str(top_n) + " mots-cles par article...")
    keywords_map = {}

    for i, arxiv_id in enumerate(arxiv_ids):
        row = tfidf_matrix[i]
        scores = np.array(row.todense()).flatten()
        top_indices = scores.argsort()[-top_n:][::-1]
        keywords = [feature_names[idx] for idx in top_indices if scores[idx] > 0]
        if keywords:
            keywords_map[arxiv_id] = keywords

    print("  " + str(len(keywords_map)) + " articles ont des mots-cles")
    return keywords_map


def load_hn_scores(es):
    print("  Chargement des liens ArXiv <-> HN...")

    hn_scores = {}

    for hit in helpers.scan(es, index="hn-items", size=500,
                             query={"query": {"exists": {"field": "arxiv_id_linked"}}}):
        src = hit["_source"]
        arxiv_id = src.get("arxiv_id_linked")
        if not arxiv_id:
            continue

        score = src.get("score", 0) or 0
        descendants = src.get("descendants", 0) or 0
        hn_id = src.get("hn_id")

        if arxiv_id not in hn_scores:
            hn_scores[arxiv_id] = {
                "hn_score": score,
                "hn_comments_count": descendants,
                "hn_item_ids": [hn_id] if hn_id else [],
            }
        else:
            hn_scores[arxiv_id]["hn_score"] += score
            hn_scores[arxiv_id]["hn_comments_count"] += descendants
            if hn_id:
                hn_scores[arxiv_id]["hn_item_ids"].append(hn_id)

    print("  " + str(len(hn_scores)) + " articles ArXiv lies a des posts HN")
    return hn_scores


def update_index(es, keywords_map, hn_scores, index="arxiv-papers"):
    all_ids = set(list(keywords_map.keys()) + list(hn_scores.keys()))
    print("  Mise a jour de " + str(len(all_ids)) + " articles dans '" + index + "'...")

    def generate_update_actions():
        for arxiv_id in all_ids:
            doc_update = {}

            kw = keywords_map.get(arxiv_id)
            if kw:
                doc_update["keywords"] = kw

            hn = hn_scores.get(arxiv_id)
            if hn:
                doc_update["hn_score"] = hn["hn_score"]
                doc_update["hn_comments_count"] = hn["hn_comments_count"]
                doc_update["hn_item_ids"] = hn["hn_item_ids"]

            if doc_update:
                yield {
                    "_op_type": "update",
                    "_index": index,
                    "_id": arxiv_id,
                    "doc": doc_update,
                    "doc_as_upsert": False,
                }

    start = time.time()
    success = 0
    errors = 0

    for ok, result in helpers.streaming_bulk(
        es,
        generate_update_actions(),
        chunk_size=500,
        raise_on_error=False,
    ):
        if ok:
            success += 1
        else:
            errors += 1

        total = success + errors
        if total % 10000 == 0 and total > 0:
            print("  " + str(total) + " mis a jour...")

    elapsed = time.time() - start
    es.indices.refresh(index=index)
    print("  " + str(success) + " articles mis a jour en " + f"{elapsed:.1f}" + "s")
    if errors > 0:
        print("  " + str(errors) + " erreurs")


def main():
    parser = argparse.ArgumentParser(description="SciPulse - Enrichissement ArXiv")
    parser.add_argument("--max", type=int, default=50000)
    parser.add_argument("--top-keywords", type=int, default=8)
    args = parser.parse_args()

    print()
    print("SciPulse - Enrichissement ArXiv")
    print("TF-IDF + croisement Hacker News")
    print()

    es = Elasticsearch(ES_HOST)
    try:
        es.info()
    except Exception as e:
        print("Elasticsearch non accessible : " + str(e))
        sys.exit(1)

    print("ETAPE 1 - Extraction de mots-cles par TF-IDF\n")
    keywords_map = extract_keywords_tfidf(es, max_docs=args.max, top_n=args.top_keywords)

    if keywords_map:
        sample_id = list(keywords_map.keys())[0]
        print("\n  Exemple - " + sample_id + " :")
        print("  Mots-cles : " + str(keywords_map[sample_id]))

    print("\nETAPE 2 - Croisement ArXiv x Hacker News\n")
    hn_scores = load_hn_scores(es)

    print("\nETAPE 3 - Mise a jour de l'index Elasticsearch\n")
    update_index(es, keywords_map, hn_scores)

    print("\nVerification...")
    sample = es.search(
        index="arxiv-papers",
        query={"exists": {"field": "keywords"}},
        size=1,
        source=["arxiv_id", "title", "keywords", "hn_score"],
    )
    if sample["hits"]["hits"]:
        hit = sample["hits"]["hits"][0]["_source"]
        print("  Exemple d'article enrichi :")
        print("    ID       : " + str(hit.get("arxiv_id")))
        print("    Titre    : " + str(hit.get("title", ""))[:60])
        print("    Mots-cles: " + str(hit.get("keywords", [])))
        print("    Score HN : " + str(hit.get("hn_score", "N/A")))

    kw_count = es.count(index="arxiv-papers", query={"exists": {"field": "keywords"}})["count"]
    hn_count = es.count(index="arxiv-papers", query={"exists": {"field": "hn_score"}})["count"]
    print("\n  Articles avec mots-cles : " + str(kw_count))
    print("  Articles avec score HN  : " + str(hn_count))
    print("\nEnrichissement termine !")
    print()


if __name__ == "__main__":
    main()
