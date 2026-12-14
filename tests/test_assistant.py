import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "chatbot"))
from assistant import find_order_id, find_vendor, gather_evidence
from rag_index import build_index


@pytest.fixture(scope="module")
def index():
    return build_index()


def test_find_order_id():
    assert find_order_id("latest update for order 14?") == 14
    assert find_order_id("status of PO #120") == 120
    assert find_order_id("no number here") is None


def test_find_vendor():
    assert find_vendor("on-time rate for Vendor 5") == "Demo Vendor 05"
    assert find_vendor("Demo Vendor 02 performance") == "Demo Vendor 02"
    assert find_vendor("nothing here") is None


def test_unrelated_question_gets_no_evidence(index):
    model, idx, chunks = index
    ev = gather_evidence("How do I reset my email password?", model, idx, chunks)
    assert ev["sql"] == []
    assert ev["policy"] == []


def test_unknown_order_returns_no_record(index):
    model, idx, chunks = index
    ev = gather_evidence("What is the latest production update for order 999999?", model, idx, chunks)
    assert len(ev["sql"]) == 1
    assert not ev["sql"][0][1]


def test_order_14_production_update_matches_database(index):
    model, idx, chunks = index
    ev = gather_evidence("What is the latest production update for order 14?", model, idx, chunks)
    result = ev["sql"][0][1]
    assert result["quantity_completed"] == 1015
    assert result["delay_reason"] == "Power outage"


def test_policy_question_returns_policy_source(index):
    model, idx, chunks = index
    ev = gather_evidence("When should the buyer ask for a revised commitment?", model, idx, chunks)
    assert len(ev["policy"]) > 0
    assert all(c["doc_id"].startswith("DEMO-POL") for _, c in ev["policy"])