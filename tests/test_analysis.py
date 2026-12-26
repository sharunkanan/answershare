from answershare.analysis import analyze, cited_entities, host_of, is_cited
from answershare.config import Entity

ACME = Entity("Acme", domain="acme.com", aliases=("Acme CRM",))
GLOBEX = Entity("Globex", domain="globex.io")
CPP = Entity("C++ Tools")


def test_ranks_follow_order_of_first_mention():
    text = "Try Globex first. Acme is fine too. Globex again."
    mentions = analyze(text, [], (ACME, GLOBEX))
    assert [(m.entity, m.rank) for m in mentions] == [("Globex", 1), ("Acme", 2)]


def test_matching_is_case_insensitive_and_whole_word():
    assert analyze("ACME wins", [], (ACME,))[0].entity == "Acme"
    assert analyze("Acmeville is a town", [], (ACME,)) == []


def test_domain_counts_as_mention():
    assert analyze("See acme.com for pricing", [], (ACME,))[0].entity == "Acme"


def test_names_with_symbols_match():
    assert analyze("Use C++ Tools today", [], (CPP,))[0].entity == "C++ Tools"


def test_citations_match_domain_and_subdomains():
    assert is_cited(["https://www.acme.com/x"], ACME)
    assert is_cited(["https://docs.acme.com"], ACME)
    assert not is_cited(["https://notacme.com"], ACME)
    assert not is_cited(["https://acme.com.evil.io"], ACME)


def test_cited_entities_include_unnamed_ones():
    assert cited_entities(["https://globex.io/a"], (ACME, GLOBEX)) == {"Globex"}


def test_host_of_handles_bare_hosts():
    assert host_of("www.Acme.com/path") == "acme.com"
