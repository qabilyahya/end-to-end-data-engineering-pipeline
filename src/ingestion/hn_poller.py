"""
SciPulse - Hacker News Poller
Usage :
    python -m src.ingestion.hn_poller
"""

import re
import sys
import time
import logging

import requests
from elasticsearch import Elasticsearch, helpers

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger(__name__)

ES_HOST    = "http://localhost:9200"
HN_INDEX   = "hn-items"
HN_API     = "https://hacker-news.firebaseio.com/v0"
BATCH_SIZE = 50

ARXIV_URL_PATTERN = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5}(?:v\d+)?)")


def fetch_new_story_ids():
    resp = requests.get(f"{HN_API}/newstories.json", timeout=10)
    resp.raise_for_status()
    return resp.json()


def fetch_item(item_id):
    resp = requests.get(f"{HN_API}/item/{item_id}.json", timeout=10)
    resp.raise_for_status()
    return resp.json()


def extract_arxiv_id(url):
    if not url:
        return None
    match = ARXIV_URL_PATTERN.search(url)
    return match.group(1) if match else None


def item_exists(es, item_id):
    return es.exists(index=HN_INDEX, id=str(item_id))


def prepare_hn_doc(item):
    if not item:
        return None

    arxiv_id = extract_arxiv_id(item.get("url", ""))

    if item.get("type") == "comment" and item.get("parent"):
        relation = {"name": "comment", "parent": str(item["parent"])}
    else:
        relation = {"name": "story"}

    doc = {
        "hn_id":       str(item.get("id")),
        "type":        item.get("type"),
        "title":       item.get("title"),
        "url":         item.get("url"),
        "text":        item.get("text"),
        "score":       item.get("score", 0),
        "by":          item.get("by"),
        "time":        item.get("time"),
        "descendants": item.get("descendants", 0),
        "relation":    relation,
    }

    if arxiv_id:
        doc["arxiv_id_linked"] = arxiv_id

    return doc


def run_cycle(es):
    log.info("Recuperation des story IDs depuis l'API HN...")
    story_ids = fetch_new_story_ids()
    log.info(f"{len(story_ids)} story IDs recuperes")

    new_items = []
    for sid in story_ids:
        if not item_exists(es, sid):
            new_items.append(sid)

    log.info(f"{len(new_items)} nouveaux items a indexer")

    if not new_items:
        log.info("Rien a indexer.")
        return 0

    actions = []
    for item_id in new_items:
        try:
            item = fetch_item(item_id)
            doc = prepare_hn_doc(item)
            if doc:
                actions.append({
                    "_index": HN_INDEX,
                    "_id":    str(item_id),
                    "_source": doc,
                })
        except Exception as e:
            log.warning(f"Erreur pour item {item_id} : {e}")

        if len(actions) >= BATCH_SIZE:
            success, _ = helpers.bulk(es, actions, raise_on_error=False)
            log.info(f"Batch indexe : {success} documents")
            actions = []

    if actions:
        success, _ = helpers.bulk(es, actions, raise_on_error=False)
        log.info(f"Batch final indexe : {success} documents")

    total = es.count(index=HN_INDEX)["count"]
    log.info(f"Total dans l'index : {total} documents")
    return total


if __name__ == "__main__":
    es = Elasticsearch(ES_HOST)

    try:
        es.info()
        log.info("Connecte a Elasticsearch")
    except Exception as e:
        log.error(f"Connexion impossible : {e}")
        sys.exit(1)

    if not es.indices.exists(index=HN_INDEX):
        log.error(f"Index '{HN_INDEX}' introuvable. Lance d'abord : python -m src.utils.mappings")
        sys.exit(1)

    run_cycle(es)