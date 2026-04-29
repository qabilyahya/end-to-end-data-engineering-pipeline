"""
SciPulse - Collecte de metriques du pipeline
Usage :
    python -m src.utils.pipeline_metrics
"""

import sys
from datetime import datetime, timezone

from elasticsearch import Elasticsearch

ES_HOST   = "http://localhost:9200"
LOG_INDEX = "pipeline-logs-" + datetime.now(timezone.utc).strftime("%Y.%m")


def collect_metrics(es):
    metrics = {
        "@timestamp": datetime.now(timezone.utc).isoformat(),
        "type": "pipeline_metrics",
    }

    # Volume des index
    for index_name, field_name in [
        ("arxiv-papers",     "volume_arxiv_papers"),
        ("arxiv-papers-raw", "volume_arxiv_papers_raw"),
        ("hn-items",         "volume_hn_items"),
    ]:
        try:
            count = es.count(index=index_name)["count"]
            metrics[field_name] = count
        except Exception:
            metrics[field_name] = 0

    # Articles enrichis avec mots-cles
    try:
        enriched = es.count(
            index="arxiv-papers",
            query={"exists": {"field": "keywords"}}
        )["count"]
        metrics["enriched_with_keywords"] = enriched
    except Exception:
        metrics["enriched_with_keywords"] = 0

    # Articles avec score HN
    try:
        hn_linked = es.count(
            index="arxiv-papers",
            query={"exists": {"field": "hn_score"}}
        )["count"]
        metrics["hn_linked_articles"] = hn_linked
    except Exception:
        metrics["hn_linked_articles"] = 0

    # Sante ES
    try:
        health = es.cluster.health()
        metrics["es_status"]        = health["status"]
        metrics["es_active_shards"] = health["active_shards"]
        metrics["es_pending_tasks"] = health["number_of_pending_tasks"]
    except Exception:
        metrics["es_status"] = "unknown"

    # Taille de l'index arxiv-papers
    try:
        stats = es.indices.stats(index="arxiv-papers")
        size_bytes = stats["indices"]["arxiv-papers"]["total"]["store"]["size_in_bytes"]
        metrics["index_size_mb"] = round(size_bytes / (1024 * 1024), 1)
    except Exception:
        metrics["index_size_mb"] = 0

    return metrics


def index_metrics(es, metrics):
    if not es.indices.exists(index=LOG_INDEX):
        es.indices.create(index=LOG_INDEX, body={
            "settings": {"number_of_shards": 1, "number_of_replicas": 0},
            "mappings": {
                "properties": {
                    "@timestamp":              {"type": "date"},
                    "type":                    {"type": "keyword"},
                    "es_status":               {"type": "keyword"},
                    "volume_arxiv_papers":     {"type": "integer"},
                    "volume_arxiv_papers_raw": {"type": "integer"},
                    "volume_hn_items":         {"type": "integer"},
                    "enriched_with_keywords":  {"type": "integer"},
                    "hn_linked_articles":      {"type": "integer"},
                    "es_active_shards":        {"type": "integer"},
                    "es_pending_tasks":        {"type": "integer"},
                    "index_size_mb":           {"type": "float"},
                }
            },
        })

    es.index(index=LOG_INDEX, document=metrics)
    es.indices.refresh(index=LOG_INDEX)


def main():
    print()
    print("SciPulse - Collecte de metriques du pipeline")
    print()

    es = Elasticsearch(ES_HOST)
    try:
        es.info()
        print("Connecte a Elasticsearch")
    except Exception as e:
        print("ES non accessible : " + str(e))
        sys.exit(1)

    print("\nCollecte des metriques...")
    metrics = collect_metrics(es)

    print("\n  Metriques collectees :")
    for k, v in sorted(metrics.items()):
        if k != "@timestamp":
            print("    " + k.ljust(35) + " " + str(v))

    print("\nIndexation dans '" + LOG_INDEX + "'...")
    index_metrics(es, metrics)

    total = es.count(index=LOG_INDEX)["count"]
    print("  " + str(total) + " entrees dans '" + LOG_INDEX + "'")
    print()


if __name__ == "__main__":
    main()
