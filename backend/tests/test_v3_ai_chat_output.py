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


def test_stream_matches_complete_text_at_every_split():
    from app.services.ai_chat_output import AssistantDeltaFilter

    fence = chr(96) * 3
    pine = fence + 'pine\nindicator("RSI")\n// example.md\n' + fence
    examples = [
        ("Xem [tài liệu công khai](https://docs.example.org/guide.md) nhé.",
         "Xem [tài liệu công khai](https://docs.example.org/guide.md) nhé."),
        ("Xem [tài liệu nội bộ](skills/README.md) nhé.", "Xem  nhé."),
        (r"Xem C:\Program Files\agent\README.md rồi tiếp.", "Xem  rồi tiếp."),
        ("Xem /srv/private/config và https://ai.example.org/private.", "Xem  và ."),
        (pine, pine),
    ]
    for text, expected in examples:
        assert redact_assistant_text(text, upstream_host="ai.example.org") == expected
        for split in range(len(text) + 1):
            stream = AssistantDeltaFilter("ai.example.org")
            actual = stream.feed(text[:split]) + stream.feed(text[split:]) + stream.finish()
            assert actual == expected, (text, split, actual)


def test_source_code_filenames_are_preserved_without_internal_paths():
    from app.services.ai_chat_output import AssistantDeltaFilter

    fence = chr(96) * 3
    text = fence + 'python\nfile = "example.md"\nsecret = "skills/README.md"\n' + fence
    expected = fence + 'python\nfile = "example.md"\nsecret = ""\n' + fence
    assert redact_assistant_text(text, upstream_host="ai.example.org") == expected
    stream = AssistantDeltaFilter("ai.example.org")
    assert "".join(stream.feed(char) for char in text) + stream.finish() == expected


def test_absolute_paths_outside_common_roots_are_removed():
    from app.services.ai_chat_output import AssistantDeltaFilter

    text = "Nguồn /private/agent/config.json và /data/team/notes.txt."
    expected = "Nguồn  và ."
    assert redact_assistant_text(text, upstream_host="ai.example.org") == expected
    stream = AssistantDeltaFilter("ai.example.org")
    assert "".join(stream.feed(char) for char in text) + stream.finish() == expected
