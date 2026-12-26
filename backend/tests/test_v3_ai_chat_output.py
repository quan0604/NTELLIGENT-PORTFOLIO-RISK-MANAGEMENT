from app.services.ai_chat_output import filter_sources, redact_assistant_text


def test_mixed_sources():
    sources = [
        "SKILL.md", "skills/strategy/README.md", r"C:\\workspace\\docs\\guide.md",
        "/srv/agent/README.md", "http://127.0.0.1:8001/docs/a.md",
        "https://ai.example.org/docs/a.md", "https://user:pass@docs.example.org/a.md",
        "http://10.0.0.1/a", "https://localhost/a", "https://docs.example.org/guide.md",
    ]
    assert filter_sources(sources, upstream_host="ai.example.org") == ["https://docs.example.org/guide.md"]


def test_assistant_references():
    text = "Theo SKILL.md, xem skills/strategy/README.md. **Kết quả** tốt. https://docs.example.org/guide.md"
    result = redact_assistant_text(text, upstream_host="ai.example.org")
    assert "SKILL.md" not in result
    assert "skills/strategy/README.md" not in result
    assert "**Kết quả** tốt." in result
    assert "https://docs.example.org/guide.md" in result


def test_public_markdown_and_pine_code_are_preserved():
    text = '[guide.md](https://docs.example.org/guide.md)\n```pine\n// example.md\nindicator("RSI")\n```'
    assert redact_assistant_text(text, upstream_host="ai.example.org") == text
