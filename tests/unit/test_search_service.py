"""
Tests unitaires pour SciPulseSearch
"""

import json
import pytest
from unittest.mock import patch


class TestSciPulseSearch:

    @pytest.fixture
    def mock_es(self):
        with patch("src.search.search_service.Elasticsearch") as MockES:
            instance = MockES.return_value
            yield instance

    @pytest.fixture
    def search(self, mock_es):
        from src.search.search_service import SciPulseSearch
        s = SciPulseSearch()
        s.es = mock_es
        return s

    def test_full_text_builds_multi_match(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}}
        search.full_text("transformer attention")
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "multi_match" in body_str
        assert "transformer attention" in body_str

    def test_full_text_includes_highlight(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}}
        search.full_text("deep learning")
        call_body = mock_es.search.call_args[1]["body"]
        assert "highlight" in call_body
        assert "abstract" in call_body["highlight"]["fields"]

    def test_full_text_with_hn_filter(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}}
        search.full_text("neural network", only_with_hn=True)
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "hn_score" in body_str

    def test_mlt_uses_correct_id(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}}
        search.more_like_this("2301.07041")
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "2301.07041" in body_str
        assert "more_like_this" in body_str

    def test_significant_terms_with_category(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}, "aggregations": {}}
        search.significant_terms("cs.AI")
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "cs.AI" in body_str
        assert "significant_terms" in body_str

    def test_suggest_sends_phrase_suggest(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}, "suggest": {}}
        search.suggest("convlutional nueral")
        call_body = mock_es.search.call_args[1]["body"]
        assert "suggest" in call_body

    def test_phrase_search_with_slop(self, search, mock_es):
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}}
        search.phrase_search("attention mechanism", slop=3)
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "match_phrase" in body_str
        assert "attention mechanism" in body_str


class TestCombinedSearch:

    @pytest.fixture
    def mock_es(self):
        with patch("src.search.search_service.Elasticsearch") as MockES:
            instance = MockES.return_value
            yield instance

    @pytest.fixture
    def search(self, mock_es):
        from src.search.search_service import SciPulseSearch
        s = SciPulseSearch()
        s.es = mock_es
        return s

    def test_combined_sends_multi_match(self, search, mock_es):
        mock_es.search.return_value = {
            "hits": {"hits": [], "total": {"value": 0}},
            "aggregations": {},
            "suggest": {},
        }
        search.combined_search("transformer attention")
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "multi_match" in body_str
        assert "transformer attention" in body_str

    def test_combined_includes_highlight(self, search, mock_es):
        mock_es.search.return_value = {
            "hits": {"hits": [], "total": {"value": 0}},
            "aggregations": {},
            "suggest": {},
        }
        search.combined_search("test query")
        call_body = mock_es.search.call_args[1]["body"]
        assert "highlight" in call_body
        assert "abstract" in call_body["highlight"]["fields"]

    def test_combined_includes_aggregations(self, search, mock_es):
        mock_es.search.return_value = {
            "hits": {"hits": [], "total": {"value": 0}},
            "aggregations": {},
            "suggest": {},
        }
        search.combined_search("test query")
        call_body = mock_es.search.call_args[1]["body"]
        assert "aggs" in call_body
        assert "termes_emergents" in call_body["aggs"]
        assert "par_categorie" in call_body["aggs"]

    def test_combined_includes_suggestion(self, search, mock_es):
        mock_es.search.return_value = {
            "hits": {"hits": [], "total": {"value": 0}},
            "aggregations": {},
            "suggest": {},
        }
        search.combined_search("some query")
        call_body = mock_es.search.call_args[1]["body"]
        assert "suggest" in call_body
        assert call_body["suggest"]["correction"]["text"] == "some query"

    def test_combined_with_category_filter(self, search, mock_es):
        mock_es.search.return_value = {
            "hits": {"hits": [], "total": {"value": 0}},
            "aggregations": {},
            "suggest": {},
        }
        search.combined_search("test", categories=["cs.AI", "cs.CL"])
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "cs.AI" in body_str
        assert "cs.CL" in body_str

    def test_combined_with_date_filter(self, search, mock_es):
        mock_es.search.return_value = {
            "hits": {"hits": [], "total": {"value": 0}},
            "aggregations": {},
            "suggest": {},
        }
        search.combined_search("test", date_from="2023-01-01")
        call_body = mock_es.search.call_args[1]["body"]
        body_str = json.dumps(call_body)
        assert "2023-01-01" in body_str
