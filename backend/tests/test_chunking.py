from app.chunking import split
from app.store import keywords


def test_each_chunk_keeps_its_heading():
    assert split("# Refunds\n\nIt takes 7 days.\n\n# Returns\nUp to 30 days.") == [
        "Refunds\nIt takes 7 days.",
        "Returns\nUp to 30 days.",
    ]


def test_long_text_is_cut_without_losing_words():
    text = " ".join(f"Sentence number {n}." for n in range(300))
    chunks = split(text, max_chars=200)
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert " ".join(chunks).split() == text.split()


def test_a_wall_of_text_is_cut_too():
    chunks = split("x" * 1500, max_chars=700)
    assert [len(chunk) for chunk in chunks] == [700, 700, 100]


def test_blank_text_has_no_chunks():
    assert split(" \n\n \n") == []


def test_word_search_ignores_filler_and_keeps_codes():
    assert keywords("What do I do with my order A7?") == "order A7"
