import pytest

from app.answers import Statement, get_writer
from app.main import app


class FakeWriter:
    def __init__(self, write):
        self.write = lambda question, passages: write(passages)


def use_writer(write):
    app.dependency_overrides[get_writer] = lambda: FakeWriter(write)


def ask(client, text):
    return client.post("/ask", json={"text": text}).json()


def test_answer_cites_the_right_document(client, samples):
    answer = ask(client, "Refund the original payment method")
    assert answer["found"]
    assert answer["sources"][0]["document"] == "returns.md"
    assert "7 business days" in answer["sources"][0]["content"]


def test_exact_codes_are_found(client, samples):
    answer = ask(client, "código de seguimiento TRK00000001")
    assert "TRK" in answer["sources"][0]["content"]


@pytest.mark.parametrize("question", ["zebra quantum violin", "¿¿??", "a b c"])
def test_unrelated_questions_never_reach_the_model(client, samples, question):
    def explode(_):
        raise AssertionError("the model should not be called")

    use_writer(explode)
    assert ask(client, question)["found"] is False


def test_empty_library(client):
    assert ask(client, "Anything at all")["found"] is False


def test_invented_sources_are_dropped(client, samples):
    use_writer(
        lambda passages: [
            Statement("Supported", [passages[0].id, 999_999]),
            Statement("Invented", [999_999]),
            Statement("No source", []),
        ]
    )
    answer = ask(client, "Refund the original payment method")
    assert [s["text"] for s in answer["statements"]] == ["Supported"]
    assert len(answer["statements"][0]["sources"]) == 1


def test_an_answer_with_no_valid_source_is_not_shown(client, samples):
    use_writer(lambda _: [Statement("Invented", [999_999])])
    assert ask(client, "Refund the original payment method")["found"] is False


def test_uploading_again_replaces_the_document(client, upload):
    upload("policy.txt", b"Warranty lasts twelve months.")
    upload("policy.txt", b"Warranty lasts twenty months.")
    assert client.get("/documents").json() == ["policy.txt"]
    answer = ask(client, "How long does the warranty last in months?")
    assert "twenty" in answer["statements"][0]["text"]


@pytest.mark.parametrize(
    ("name", "data", "status"),
    [
        ("virus.exe", b"x", 415),
        ("empty.txt", b"  \n ", 422),
        ("latin.txt", "año".encode("latin-1"), 422),
        ("broken.pdf", b"not a pdf", 422),
        ("nul.txt", b"Warranty\x00 text", 201),
        ("big.txt", b"x" * 5_000_001, 413),
    ],
)
def test_uploads(upload, name, data, status):
    assert upload(name, data).status_code == status
