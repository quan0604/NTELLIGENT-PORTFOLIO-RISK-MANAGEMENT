INSERT INTO news_items (source, source_url, published_at, title, body_excerpt, symbols, language, is_simulated, content_sha256)
VALUES
 ('fixture', 'https://news.example.test/e9-a', '2026-11-27 10:00:00+00', U&'MSA t\0103ng 5% sau b\00E1o c\00E1o qu\00FD. Doanh thu qu\00FD \0111\1EA1t 120 tri\1EC7u.', U&'\0110o\1EA1n tr\00EDch g\1ED1c ch\01B0a qua ki\1EC3m.', ARRAY['MSA'], 'vi', true, encode(sha256(convert_to('e9-a','UTF8')),'hex')),
 ('fixture', 'https://news.example.test/e9-b', '2026-11-27 11:00:00+00', U&'N\00EAn mua MSA ngay h\00F4m nay. Gi\00E1 m\1EE5c ti\00EAu 150.', U&'\0110o\1EA1n tr\00EDch th\1EE9 hai.', ARRAY['MSA'], 'vi', true, encode(sha256(convert_to('e9-b','UTF8')),'hex'))
ON CONFLICT DO NOTHING;
SELECT id, summary_status, summary_text FROM news_items ORDER BY id;
