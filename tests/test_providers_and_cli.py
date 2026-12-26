import json
from types import SimpleNamespace

from answershare.cli import main
from answershare.config import ProviderConfig
from answershare.providers import OpenAIProvider, citations_from_response, urls_in


def test_citations_from_responses_payload():
    response = {
        "output": [
            {"type": "web_search_call"},
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "annotations": [
                            {"type": "url_citation", "url": "https://acme.com/a"},
                            {"type": "file_citation"},
                        ],
                    }
                ],
            },
        ]
    }
    assert citations_from_response(response) == ["https://acme.com/a"]


def test_openai_provider_sends_web_search_tool():
    seen = {}

    def create(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(output_text="Acme, see https://acme.com.", output=[])

    client = SimpleNamespace(responses=SimpleNamespace(create=create))
    provider = OpenAIProvider(ProviderConfig("openai", "m", web_search=True), client=client)
    answer = provider.ask("best crm?", 0)
    assert seen["tools"] == [{"type": "web_search"}]
    assert answer.citations == ["https://acme.com"]  # falls back to URLs in text


def test_urls_in_strips_trailing_punctuation():
    assert urls_in("go to https://a.io/x, then (https://b.io).") == ["https://a.io/x", "https://b.io"]


def test_demo_end_to_end(tmp_path):
    code = main(["demo", "--out-dir", str(tmp_path), "-q"])
    assert code == 0
    data = json.loads((tmp_path / "report.json").read_text())
    assert data["brand"] == "Northwind Desk"
    assert data["answers"] == 10
    assert (tmp_path / "report.md").read_text().startswith("# AI answer visibility")


def test_fail_under_sets_exit_code(tmp_path):
    assert main(["demo", "--out-dir", str(tmp_path), "-q", "--fail-under", "99"]) == 3


def test_missing_api_key_is_a_clean_error(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    path = tmp_path / "answershare.yaml"
    main(["init", str(path)])
    assert main(["run", str(path), "--out-dir", str(tmp_path), "-q"]) == 1


def test_init_writes_starter(tmp_path):
    path = tmp_path / "answershare.yaml"
    assert main(["init", str(path)]) == 0
    assert "providers:" in path.read_text()
    assert main(["init", str(path)]) == 1
