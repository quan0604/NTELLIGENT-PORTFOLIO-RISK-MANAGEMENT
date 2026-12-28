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


def test_adjacent_urls_and_public_ipv6_are_validated_separately():
    from app.services.ai_chat_output import AssistantDeltaFilter

    assert filter_sources(
        ["http://224.0.0.1/x", "https://[2606:4700:4700::1111]"], upstream_host="ai.example.org"
    ) == ["https://[2606:4700:4700::1111]"]
    text = "https://docs.example.org/a.md,https://ai.example.org/private"
    expected = "https://docs.example.org/a.md,"
    assert redact_assistant_text(text, upstream_host="ai.example.org") == expected
    stream = AssistantDeltaFilter("ai.example.org")
    assert "".join(stream.feed(char) for char in text) + stream.finish() == expected
    assert redact_assistant_text("https://[2606:4700:4700::1111]", upstream_host="") == "https://[2606:4700:4700::1111]"


def test_fragment_links_and_pine_comments():
    from app.services.ai_chat_output import AssistantDeltaFilter

    fence = chr(96) * 3
    text = "[n](#section)\n" + fence + 'pine\n// skills/README.md\n// example.md\nindicator("R")\n' + fence
    expected = "[n](#section)\n" + fence + 'pine\n// \n// example.md\nindicator("R")\n' + fence
    assert redact_assistant_text(text, upstream_host="ai.example.org") == expected
    stream = AssistantDeltaFilter("ai.example.org")
    assert "".join(stream.feed(char) for char in text) + stream.finish() == expected


def test_paths_with_spaces_and_non_markdown_extensions_are_removed():
    from app.services.ai_chat_output import AssistantDeltaFilter

    for text in [r"C:\Program Files\Agent\config.json", r"C:\Users\John Doe\private\config.json",
                 "/private/agent/My Folder/secret.txt"]:
        assert redact_assistant_text(text, upstream_host="") == ""
        stream = AssistantDeltaFilter("")
        assert "".join(stream.feed(char) for char in text) + stream.finish() == ""


def test_file_uri_and_fragment_label_do_not_expose_internal_names():
    from app.services.ai_chat_output import AssistantDeltaFilter

    text = "Xem file:///srv/private/README.md và [SKILL.md](#section)"
    expected = "Xem  và [](#section)"
    assert redact_assistant_text(text, upstream_host="") == expected
    stream = AssistantDeltaFilter("")
    assert "".join(stream.feed(char) for char in text) + stream.finish() == expected


def test_stream_preserves_long_valid_ascii_across_chunk_sizes():
    from app.services.ai_chat_output import AssistantDeltaFilter

    for length in (1023, 1024, 1025):
        text = "a" * length
        expected = redact_assistant_text(text, upstream_host="ai.example.org")
        assert expected == text
        for chunk_size in (1, 67, 512, 1025):
            stream = AssistantDeltaFilter("ai.example.org")
            actual = "".join(
                stream.feed(text[i : i + chunk_size]) for i in range(0, len(text), chunk_size)
            ) + stream.finish()
            assert actual == expected, (length, chunk_size, len(actual))


def test_stream_preserves_long_utf8_and_trailing_space_and_code_block():
    from app.services.ai_chat_output import AssistantDeltaFilter

    utf8_text = "ắ" * 400  # 1,200 UTF-8 bytes
    spaced_text = ("a" * 1025) + " tiếp"
    fence = chr(96) * 3
    code_text = fence + "text\n" + ("a" * 1025) + "\n" + fence

    for text in (utf8_text, spaced_text, code_text):
        expected = redact_assistant_text(text, upstream_host="ai.example.org")
        stream = AssistantDeltaFilter("ai.example.org")
        actual = "".join(stream.feed(text[i : i + 67]) for i in range(0, len(text), 67)) + stream.finish()
        assert actual == expected


def test_stream_keeps_safe_prefix_and_blocks_internal_or_oversized_refs():
    from app.services.ai_chat_output import AssistantDeltaFilter

    prefix_then_url = ("a" * 1025) + "http://127.0.0.1/secret"
    s1 = AssistantDeltaFilter("ai.example.org")
    assert "".join(s1.feed(prefix_then_url[i : i + 67]) for i in range(0, len(prefix_then_url), 67)) + s1.finish() == "a" * 1025

    oversized_internal = "https://ai.example.org/" + ("x" * 1200)
    s2 = AssistantDeltaFilter("ai.example.org")
    assert s2.feed(oversized_internal) + s2.finish() == ""


def test_stream_preserves_long_quoted_code_prose_colon_and_text_after_md_token():
    from app.services.ai_chat_output import AssistantDeltaFilter

    fence = chr(96) * 3
    cases = [
        fence + 'python\nx="' + ("a" * 1025) + '"\n' + fence,
        fence + 'json\n{"data":"' + ("a" * 1025) + '"}\n' + fence,
        "label:" + ("a" * 1025),
        "a.md," + ("b" * 1025),
    ]
    for text in cases:
        expected = redact_assistant_text(text, upstream_host="ai.example.org")
        for chunk_size in (1, 67, len(text)):
            stream = AssistantDeltaFilter("ai.example.org")
            actual = "".join(
                stream.feed(text[i : i + chunk_size]) for i in range(0, len(text), chunk_size)
            ) + stream.finish()
            assert actual == expected, (text[:20], chunk_size, len(actual), len(expected))
