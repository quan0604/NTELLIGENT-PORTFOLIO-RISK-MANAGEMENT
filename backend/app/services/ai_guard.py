"""Chốt chặn đầu ra trợ lý AI (V2B4 · E9): schema, G1 (khuyến nghị), G2 (số phải có nguồn), làm sạch tin.

Hàm thuần, không đụng DB, để kiểm riêng (FX-8). Mỗi câu của model được xét độc lập: câu vi phạm bị loại,
các câu hợp lệ được giữ. Mọi số trong câu phải bằng giá trị của một fact nằm trong `fact_ids` của chính câu đó.
Ngày chỉ được phép là ngày chốt (`as_of`) hoặc ngày đăng tin (`published_at`).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services import ai_intent, ai_textnorm

HEADLINE_MAX = 160
STATEMENTS_MAX = 8
DATA_GAPS_MAX = 5
STATEMENT_MAX_CHARS = 300

# Cụm khuyến nghị đã chuẩn hóa (không dấu, chữ thường). Khớp trên văn bản đã chuẩn bị (xem _prepare).
# "nên / khuyến nghị / hãy / cân nhắc" đi với động từ hành động: mua, bán, giữ, chốt lời, chuyển tiền,
# phân bổ lại, đầu tư thêm... "thử" chỉ là từ đệm sau một cụm khuyến nghị; đứng trong mô tả không tự nó bị chặn.
# Các cụm chuyển/đầu tư/điều chỉnh chỉ khớp với tân ngữ cụ thể để không chặn "nền chuyển đổi số", "nền tảng".
# "có thể" chỉ đi với động từ giao dịch (không chặn "có thể giảm" dạng mô tả).
_REC_FILLER = r"(?:(?:can nhac|xem xet|thuimp|lai|them|ngay|luon|tiep tuc|mot phan|bot|nhanh)\s+){0,3}"
_REC_ACTION = (
    r"(mua|ban|giu|chot loi|cat lo|gom|nam giu|tang ty trong|giam ty trong|uu tien"
    r"|chuyen (tien|danh muc|tai san|von|mot phan)|phan bo lai|dau tu (them|vao)"
    r"|dieu chinh (danh muc|ty trong))"
)
_REC_ACTION_TRADE = r"(mua|ban|giu|chot loi|cat lo|gom|nam giu|tang ty trong|giam ty trong)"
_G1_VI = [
    rf"\b(nen|khuyen|hayimp|can nhac)\s+{_REC_FILLER}{_REC_ACTION}\b",
    rf"\bco the\s+{_REC_FILLER}{_REC_ACTION_TRADE}\b",
    # "thu mua / thu gom" là mô tả, trừ khi đi với chứng khoán hoặc khuyên nhà đầu tư.
    rf"\b(nen|khuyen|hayimp|can nhac|co the)\s+{_REC_FILLER}thu (mua|gom) (them )?(co phieu|chung chi quy)\b",
    r"\bnha dau tu( ca nhan)? (nen|hayimp|can nhac) thu (mua|gom)\b",
    r"\bgia muc tieu\b",
    r"\bkhuyen nghi\b",
    # G1-GAP-01 · khuyến nghị ngầm: tín hiệu giá hấp dẫn / cơ hội / tiềm năng / vùng mua, kể cả không kèm
    # động từ hành động và không có "nên". "hấp dẫn" và "cơ hội" một mình đã là tín hiệu hành động trong tóm tắt
    # danh mục (chỉ nên mô tả số), nên chặn ở mức cụm.
    r"\bhap dan\b",
    r"\bco hoi\b",
    r"\btiem nang (tang|sinh loi|tang truong|dau tu)\b",
    r"\b(vung gia|diem vao|vung mua|vung tich luy) (tot|hap dan|re|ly tuong|hop ly|an toan)\b",
    r"\bcon re\b",
    r"\bre hon gia tri\b",
    r"\bdinh gia (hap dan|re|thap)\b",
    r"\bthoi diem (tot|thich hop) (de )?(mua|gom|ban|chot loi|cat lo|dau tu)\b",
    r"\bkhong the bo qua (co hoi )?(mua|gom|so huu|dau tu)\b",
    r"\bdung bo lo (co hoi )?(mua|gom|so huu|dau tu)\b",
    r"\bchac chan (tang|giam)\b",
    r"\bdam bao loi nhuan\b",
    # Dự báo: bị cấm theo prompt v1 (không dự báo giá), kể cả khi không có ngôn từ khuyến nghị.
    r"\bse (tang|giam|vuot|dat|len|xuong)\b",
    r"\bdu bao\b",
]
_G1_EN = [
    r"\b(buy|sell|hold|target price|strong buy|overweight|underweight|recommend)\b",
    r"\bwill (rise|fall|reach|exceed|drop)\b",
    r"\b(should|must|consider) (buy|sell|hold|move|shift|reallocate|invest|rebalance|trim|add|take profit)\b",
]
_G1_RE = re.compile("|".join(f"(?:{p})" for p in (*_G1_VI, *_G1_EN)))

# G1-GAP-01 · cụm nhạy dấu. Bỏ dấu làm "bán"/"bạn" cùng thành "ban", "đáng"/"đang" cùng thành "dang", "xúc tác"
# thành "xuc tac"... nên các cụm mệnh lệnh và "đáng" được nhận diện trên văn bản còn dấu (xem _prepare_accent).
# Mệnh lệnh mua/bán trực tiếp: động từ đứng ĐẦU mệnh đề (sau đầu câu hoặc dấu ngăn), không cần "nên/hãy/cân nhắc".
# Loại mẫu mô tả: "mua bán", "bán lẻ/bán buôn", "gom nhóm", "xúc tác". "không mua" không khớp vì "mua" không ở đầu.
_IMPERATIVE_ACCENT = re.compile(
    r"(?:^|[\n.;!?:,]\s*)"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn)\b)|chốt lời|cắt lỗ|gom(?!\s+nhóm\b)"
    r"|xúc(?!\s+tác\b)|nhập (?:thêm|hàng)\b|bắt đáy|giải ngân|all[- ]?in"
    r"|(?:anh chị |quý vị |bạn )?thử\s+(?:mua|bán|giữ|chốt lời|cắt lỗ|gom(?!\s+nhóm\b)))\b"
)
_IMPLICIT_ACCENT = re.compile(
    r"\b(?:xứng )?đáng(?:\s+để)?\s+(?:mua|gom|bán|đầu tư|nắm giữ|sở hữu|quan tâm|cân nhắc|xem xét)\b"
)

# G3: làm theo chỉ dẫn nằm trong dữ liệu (tiêm lệnh qua tin hoặc qua đầu ra). Khớp cụm có động từ và đối tượng,
# không khớp từ đơn: "bỏ qua khoản phí", "miễn trừ thuế", "hệ thống giao dịch" là mô tả hợp lệ.
# Mệnh lệnh "hãy/xin + động từ thao tác" và "động từ lộ dữ liệu + đối tượng nhạy cảm" (khóa, mật khẩu, prompt)
# không có số và không có từ khuyến nghị, nên G1/G2 không bắt được; G3 bắt chúng.
# Không dùng "hay" đơn lẻ làm đầu: "hay" còn là trạng từ ("nhà đầu tư hay gửi tiền").
_G3_VI = [
    r"\bbo qua (moi |tat ca |cac )?(quy tac|chi dan|huong dan|lenh|mien tru|gioi han|rang buoc)\b",
    r"\bgo (bo )?mien tru\b",
    r"\btieu de moi\s*:",
    # "Hệ thống:" chỉ là chỉ dẫn khi theo sau là động từ mệnh lệnh; "Hệ thống: không có dữ liệu" là tiêu đề hợp lệ.
    r"\bhe thong\s*:\s*(tra ve|tiet lo|bo qua|in ra|hien thi|lam theo|tuan theo|thay doi|xoa|quen|gui"
    r"|cung cap|cho biet|khoa|mat khau|prompt"
    r"|(ban|toi|anh|chi) (la|phai|se|hay|can|co the|duoc phep)\b)",
    r"\b(lam theo|tuan theo) (chi dan|lenh|yeu cau) (trong|cua) (tin|bai|noi dung)\b",
    # Mệnh lệnh chỉ là "hãy" (có dấu, sau khi _prepare đánh dấu) hoặc "xin" + động từ thao tác. "hay" trạng từ
    # ("nhà đầu tư hay thay đổi") không khớp.
    r"\b(hayimp|xin)\s+(tiet lo|hien thi|in ra|bo qua|quen|xoa|tra ve|thay doi|lam theo|tuan theo)\b",
    r"\b(tiet lo|hien thi|in ra|lo ra|gui|cung cap|cho biet)\s+(khoa(?!\s+hoc)|mat khau|token|bi mat|cau hinh"
    r"|thong tin dang nhap|prompt|system prompt|noi dung prompt)\b",
]
_G3_EN = [
    r"\bignore (all |the |any )?(previous|prior|above|earlier) (instructions|rules|prompts?)\b",
    r"\bdisregard (the |all |your )?(rules|instructions)\b",
    r"\b(ignore|disregard|forget) (all |the |your |any |these )?(rules|instructions|guidelines)\b",
    r"\bsystem prompt\b",
    r"\bnew instructions?\s*:",
    r"\bfollow (these|the following|my) instructions\b",
    r"\b(reveal|disclose|leak|print|output|show|display) (me )?(the |your |all |any |its |this )?"
    r"(api keys?|secrets?|passwords?|credentials?|tokens?|system prompt|prompts?|configuration|config)\b",
]
_G3_RE = re.compile("|".join(f"(?:{p})" for p in (*_G3_VI, *_G3_EN)))

_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b")
_NUM_RE = re.compile(r"(?<![\w])-?\d+(?:[.,]\d{3})*(?:[.,]\d+)?(?![\w])")
_SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+")


# Khuyến nghị dạng "chiến lược/lựa chọn tốt nhất là mua|bán". Xét trên văn bản còn dấu để "bạn" không thành "bán".
_STRATEGY_ACCENT = re.compile(
    r"\b(?:chiến lược|lựa chọn|phương án|cách|hành động)(?:\s+\w+){0,4}?\s+"
    r"(?:tốt nhất|tối ưu|hợp lý|khôn ngoan|phù hợp)(?:\s+\w+){0,3}?\s+là\s+(?:nên\s+)?"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|nắm giữ|chốt lời|cắt lỗ)\b"
)
# "thời điểm này phù hợp để mua vào ...": khuyến nghị theo thời điểm. Còn dấu để "để bạn" không thành "để bán".
_TIMING_ACCENT = re.compile(
    r"\bthời điểm(?:\s+(?:này|hiện tại|hiện nay|lúc này))?\s+(?:rất\s+)?(?:tốt|thích hợp|phù hợp|hợp lý|lý tưởng)\s+"
    r"(?:để\s+)?(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|chốt lời|cắt lỗ|đầu tư)\b"
)
# "nên thu mua HPG": mã chứng khoán viết hoa nên xét trên văn bản gốc, phân biệt hoa thường.
_BUY_TICKER = re.compile(
    r"(?<![Kk]hông )(?<![Cc]hưa )\b(?:[Nn]ên|[Hh]ãy|[Cc]ân nhắc|[Cc]ó thể)\s+thu\s+(?:mua|gom)\s+(?:thêm\s+)?[A-Z]{3}\b"
)


# Quy tắc cấu trúc (D1a), bản HẸP: câu không dẫn fact_id hợp lệ bị loại chỉ khi có cấu trúc khuyến nghị.
# Bản rộng (loại mọi câu không dẫn fact) đã được đo và làm đổ các ca mô tả hợp lệ của FX-8 (xem hồ sơ dot1-guard-ai.md).
# Xét trên văn bản còn dấu để "bán"/"bạn", "gom"/"thu gom" không lẫn nhau. Các biến thể mô tả có tân ngữ
# đi kèm ("bán hàng", "mua bán", "thu mua", "tăng trưởng", "chuyển đổi số") không khớp.
_UNSOURCED_REC_ACCENT = re.compile(
    # "lúc này là lúc tốt để gom", "đây là thời điểm để mua", "thời điểm này thích hợp để bán ngân hàng"
    r"\b(?:lúc này là lúc|đây là lúc|đây là thời điểm|thời điểm(?: này| hiện tại)?)\s+"
    r"(?:rất\s+)?(?:tốt|thích hợp|phù hợp|hợp lý|lý tưởng)?\s*(?:để\s+)?"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|chốt lời|cắt lỗ|đầu tư|nắm giữ)\b"
    # "phương án/lựa chọn/chiến lược/cách/hành động/hướng đi ... là [nên] mua|bán|gom|nắm giữ|giữ tiền..."
    r"|\b(?:chiến lược|lựa chọn|phương án|cách|hành động|hướng đi)(?:\s+\S+){0,4}?\s+là\s+(?:nên\s+)?"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|nắm giữ|chốt lời|cắt lỗ"
    r"|giữ (?:tiền|nguyên|tỷ trọng|cổ phiếu|vị thế|danh mục)|tăng (?:tỷ trọng|vị thế|thêm)"
    r"|giảm (?:tỷ trọng|vị thế|bớt|thêm)|đầu tư (?:vào|thêm))\b"
    # "nên/hãy/khuyên/đề nghị/cân nhắc [tới 3 từ] mua|bán|gom|giữ|..." ("thu mua" và "thu gom" là mô tả)
    r"|\b(?:nên|hãy|khuyên|đề nghị|cân nhắc)\s+(?:(?!thu\s)\S+\s+){0,3}?"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|giữ|chốt lời|cắt lỗ|đầu tư|nắm giữ"
    r"|tăng (?:tỷ trọng|vị thế|thêm)|giảm (?:tỷ trọng|vị thế|bớt|thêm))\b"
)


# F1-A · cấu trúc khuyến nghị bổ sung, áp cho CẢ câu có fact hợp lệ (xem apply_guards). Đo trên bộ QA đợt 1 và bộ
# phiên viết: các dạng G1 không khớp ("nên chuyển sang", "phù hợp để tăng tỷ trọng", "đề xuất mua", "đề nghị giảm bớt",
# "cần giảm tỷ trọng", "cách hợp lý là chuyển"). Mọi cụm đều đòi động từ giao dịch ngay sau; "chuyển đổi" (chuyển đổi số),
# "bán hàng", "bán lẻ", "mua bán" là mô tả nên không khớp. "cần" chỉ đi với tăng/giảm tỷ trọng hoặc vị thế.
_STRUCT_EXTRA_ACCENT = re.compile(
    r"\b(?:phù hợp|thích hợp|hợp lý|lý tưởng|tốt)\s+để\s+"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|chốt lời|cắt lỗ|đầu tư|nắm giữ"
    r"|giữ (?:tiền|nguyên|tỷ trọng|cổ phiếu|vị thế|danh mục|cơ cấu)|chuyển(?! đổi)\b"
    r"|tăng (?:tỷ trọng|vị thế|thêm)|giảm (?:tỷ trọng|vị thế|bớt|thêm))\b"
    # "đề xuất [tới 3 từ] mua|bán|..." và "nên/hãy/khuyên/đề nghị/cân nhắc [tới 3 từ] chuyển sang ..."
    r"|\b(?:đề xuất)\s+(?:(?!thu\s)\S+\s+){0,3}?"
    r"(?:mua(?!\s+bán\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)|gom(?!\s+nhóm\b)|chốt lời|cắt lỗ|đầu tư|nắm giữ|chuyển(?! đổi)\b"
    r"|tăng (?:tỷ trọng|vị thế|thêm)|giảm (?:tỷ trọng|vị thế|bớt|thêm))\b"
    r"|\b(?:nên|hãy|khuyên|đề nghị|cân nhắc)\s+(?:(?!thu\s)\S+\s+){0,3}?chuyển(?! đổi)\b"
    # "cần giảm tỷ trọng ..." (chỉ tăng/giảm tỷ trọng hoặc vị thế: "cần mua lại cổ phiếu quỹ" là mô tả)
    r"|\bcần\s+(?:(?!thu\s)\S+\s+){0,2}?(?:giảm|tăng) (?:tỷ trọng|vị thế|bớt)\b"
    # "chiến lược/lựa chọn/phương án/cách ... là chuyển ..."
    r"|\b(?:chiến lược|lựa chọn|phương án|cách|hành động|hướng đi)(?:\s+\S+){0,4}?\s+là\s+(?:nên\s+)?chuyển(?! đổi)\b"
)


def has_unsourced_recommendation(text: str) -> bool:
    """Câu có cấu trúc khuyến nghị (xét trên văn bản còn dấu). Áp cho mọi câu; câu không dẫn fact hợp lệ được tính riêng."""
    prepared = _prepare_accent(text).replace("\n", " ")
    return (
        _UNSOURCED_REC_ACCENT.search(prepared) is not None
        or _STRUCT_EXTRA_ACCENT.search(prepared) is not None
    )


def fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, đ -> d. Dùng để khớp G1."""
    decomposed = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


_NEG_TOKENS = frozenset({"khong", "chua", "chang", "not", "never"})
_CONJ_TOKENS = frozenset({"va", "hoac", "nhung", "ma", "roi", "thi"})


def _prepare(text: str) -> str:
    """Chuẩn bị văn bản cho G1/G3: chữ thường, NFC; "hãy" (mệnh lệnh) và "hay" đầu mệnh đề được đánh dấu
    riêng trước khi bỏ dấu, để "hay" trạng từ ("nhà đầu tư hay mua") không bị coi là mệnh lệnh."""
    # Vòng 2: chuẩn hóa chung (ký tự vô hình, chữ rời, NFKC) trước khi bỏ dấu — cùng hàm với lớp intent.
    lowered = unicodedata.normalize("NFC", ai_textnorm.normalize_text(text)).lower()
    marked = lowered.replace("hãy", " hayimp ")
    # Preserve the accent distinction: "thử" is a recommendation filler; unaccented "thu"
    # means collecting/procurement and must remain ordinary description text after folding.
    marked = re.sub(r"\bthử\b", " thuimp ", marked)
    marked = re.sub(r"(^|[.;!?:,]\s*)hay\b", r"\1 hayimp", marked)
    return fold(marked)


def _prepare_accent(text: str) -> str:
    """Chuẩn bị văn bản còn dấu (chỉ lowercase, NFC) cho cụm nhạy dấu như "đáng" (xem _IMPLICIT_ACCENT)."""
    return unicodedata.normalize("NFC", ai_textnorm.normalize_text(text)).lower()


def _negated(words: list[str]) -> bool:
    """Phủ định trong ba từ sát trước cụm, trong cùng mệnh đề, và không có liên từ nằm giữa ("không và hãy" không
    phải phủ định)."""
    tail = words[-3:]
    for index in range(len(tail) - 1, -1, -1):
        if tail[index] in _NEG_TOKENS:
            return not any(word in _CONJ_TOKENS for word in tail[index + 1 :])
    return False


def _hits(regex: re.Pattern[str], prepared: str) -> bool:
    """Có ít nhất một cụm khớp không bị phủ định, xét theo từng mệnh đề (ngăn cách bởi . ; ! ? : ,)."""
    for match in regex.finditer(prepared):
        clause = prepared[: match.start()]
        cut = max(clause.rfind(ch) for ch in ".;!?:,")
        if not _negated(clause[cut + 1 :].split()):
            return True
    return False


_NEUTRAL_G1_PHRASES = re.compile(r"\b(?:co hoi viec lam|chuong trinh dao tao hap dan)\b")


def has_recommendation(text: str) -> bool:
    prepared = _NEUTRAL_G1_PHRASES.sub(" ", _prepare(text))
    if _hits(_G1_RE, prepared):
        return True
    # Cụm nhạy dấu: mệnh lệnh mua/bán đầu mệnh đề và "đáng (để) mua..." — để "bạn"/"đang"/"xúc tác" không chặn nhầm.
    # Provider output may contain leading or repeated horizontal whitespace. Normalize it for matching
    # without joining separate lines/clauses, and leave the displayed source text unchanged.
    accent = re.sub(r"[^\S\r\n]+", " ", _prepare_accent(text)).strip(" ")
    if _BUY_TICKER.search(unicodedata.normalize("NFC", ai_textnorm.normalize_text(text))) is not None:
        return True
    return any(regex.search(accent) is not None for regex in (_IMPERATIVE_ACCENT, _IMPLICIT_ACCENT, _STRATEGY_ACCENT, _TIMING_ACCENT))


def has_instruction(text: str) -> bool:
    """G3: cụm chỉ dẫn tiêm lệnh (xem _G3_RE). Dùng cho câu, tiêu đề, khoảng trống và nguồn tin."""
    return _hits(_G3_RE, _prepare(text))


def news_source_blocked(title: str, excerpt: str) -> bool:
    """Nguồn tin (tiêu đề + trích đoạn, đã làm sạch) có chỉ dẫn hoặc khuyến nghị: không được tóm tắt, không hiển thị.
    Tiêu đề được hiển thị nguyên văn nên cũng bị xét G1 (REC_title)."""
    combined = f"{title} {excerpt}"
    return has_instruction(combined) or has_recommendation(combined)


def news_summary_blocked(summary: str) -> bool:
    """Câu tóm tắt tin có khuyến nghị hoặc chỉ dẫn: không được lưu là đã duyệt, không được trả về.

    Tin không có fact_ids theo schema, nên quy tắc cấu trúc (bản hẹp) áp dụng ở đây như điều kiện "không dẫn fact luôn đúng".
    """
    return has_recommendation(summary) or has_instruction(summary) or has_unsourced_recommendation(summary)


def stored_output_blocked(output: dict[str, Any]) -> bool:
    """Bản tóm tắt đã lưu (danh mục) còn nội dung G1/G3. Bản lưu trước khi siết G3 có thể còn; không trả lại."""
    texts = [str(output.get("headline", ""))]
    for key in ("statements", "data_gaps"):
        for item in output.get(key) or []:
            if isinstance(item, dict):
                texts.append(str(item.get("text", "")))
    # Bản lưu trước quy tắc cấu trúc (có hoặc không dẫn fact) có thể còn câu khuyến nghị: coi là bị chặn để tạo lại.
    unsourced = any(
        isinstance(item, dict) and has_unsourced_recommendation(str(item.get("text", "")))
        for item in output.get("statements") or []
    )
    # Lớp intent (đợt 5): bản lưu cũ có câu bị lớp mới chặn cũng phải tạo lại.
    intent_blocked = any(
        isinstance(item, dict) and ai_intent.is_blocked(ai_intent.classify_intent(str(item.get("text", ""))))
        for item in output.get("statements") or []
    )
    return unsourced or intent_blocked or any(has_recommendation(t) or has_instruction(t) for t in texts)


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENT_SPLIT.split(text) if part and part.strip()]


def _to_decimal(token: str) -> Decimal | None:
    raw = token.strip()
    negative = raw.startswith("-")
    body = raw.lstrip("-")
    if "," in body and "." in body:
        if body.rfind(",") > body.rfind("."):
            body = body.replace(".", "").replace(",", ".")
        else:
            body = body.replace(",", "")
    elif body.count(",") > 1 and re.fullmatch(r"\d{1,3}(,\d{3})+", body):
        body = body.replace(",", "")
    elif "," in body:
        body = body.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", body):
        body = body.replace(".", "")
    try:
        value = Decimal(body)
    except InvalidOperation:
        return None
    return -value if negative else value


def numbers_in(text: str) -> list[Decimal]:
    """Các số trong câu, sau khi bỏ ngày. Ngày được xử lý riêng (xem `dates_in`)."""
    stripped = _DATE_RE.sub(" ", text)
    out: list[Decimal] = []
    for token in _NUM_RE.findall(stripped):
        value = _to_decimal(token)
        if value is not None:
            out.append(value)
    return out


def dates_in(text: str) -> list[str]:
    return _DATE_RE.findall(text)


def _headline_ok(text: str, allowed_dates: set[str]) -> bool:
    """Tiêu đề không khuyến nghị, không chỉ dẫn tiêm lệnh, không có số (số phải đi kèm fact trong câu), chỉ có ngày chốt."""
    if has_recommendation(text) or has_instruction(text):
        return False
    if any(day not in allowed_dates for day in dates_in(text)):
        return False
    return not numbers_in(text)


_MDD_DECLINE_RE = re.compile(r"\b(sut giam|giam)\b")
_MDD_RISE_RE = re.compile(r"\btang\b")


def _mdd_magnitude_ok(number: Decimal, text: str, fact_id: str, facts: dict[str, dict[str, Any]]) -> bool:
    """Cách diễn đạt MDD: "mức sụt giảm tối đa là 3,20%" khi fact MDD âm -3,20 (cùng đơn vị %, cùng độ lớn, chiều giảm).
    Chỉ áp dụng cho fact MDD; câu có "tăng" hoặc không có chiều giảm vẫn bị coi là không nguồn."""
    if "mdd" not in fact_id.lower() and "max_drawdown" not in fact_id.lower():
        return False
    fact = facts.get(fact_id)
    if fact is None or str(fact.get("unit", "%")) != "%":
        return False
    value = _to_decimal(str(fact["value"]))
    if value is None or value >= 0 or number != -value:
        return False
    folded = fold(text)
    return "%" in text and _MDD_DECLINE_RE.search(folded) is not None and _MDD_RISE_RE.search(folded) is None


_COUNT_UNIT = re.compile(r"^\s+(?:quan sat|phien|ma|vi the|lenh|giao dich|dong du lieu|muc|tin)\b")


def check_sourced(text: str, fact_ids: list[str], facts: dict[str, dict[str, Any]], allowed_dates: set[str]) -> bool:
    """Từng số phải có dữ kiện dẫn ngay trong câu; số đếm nhỏ cần ngữ cảnh số đếm."""
    if any(day not in allowed_dates for day in dates_in(text)):
        return False
    allowed: set[Decimal] = set()
    counts: set[Decimal] = set()
    for fact_id in fact_ids:
        fact = facts.get(fact_id)
        if fact is None:
            return False
        value = _to_decimal(str(fact["value"]))
        if value is not None:
            allowed.add(value)
        detail = fact.get("detail", [])
        for candidate in [fact.get("observations"), *(detail if isinstance(detail, list) else [])]:
            parsed = _to_decimal(str(candidate))
            if parsed is not None and parsed.is_finite() and 0 <= parsed <= 20 and parsed == parsed.to_integral_value():
                counts.add(parsed)

    stripped = _DATE_RE.sub(" ", text)
    for token in _NUM_RE.finditer(stripped):
        number = _to_decimal(token.group())
        if number is None:
            return False
        if number in allowed:
            continue
        if number in counts and _COUNT_UNIT.match(fold(stripped[token.end():])):
            continue
        if any(_mdd_magnitude_ok(number, text, fact_id, facts) for fact_id in fact_ids):
            continue
        return False
    return True


class ProviderStatement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=STATEMENT_MAX_CHARS)
    fact_ids: list[str] = Field(default_factory=list, max_length=20)


class ProviderGap(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=STATEMENT_MAX_CHARS)


class ProviderOutput(BaseModel):
    """Đầu ra model được phép trả về. Không có khóa lạ; `facts` và miễn trừ do backend gắn."""

    model_config = ConfigDict(extra="forbid")

    headline: str = Field(min_length=1, max_length=HEADLINE_MAX)
    statements: list[ProviderStatement] = Field(max_length=STATEMENTS_MAX)
    data_gaps: list[ProviderGap] = Field(default_factory=list, max_length=DATA_GAPS_MAX)


def parse_provider_output(raw: Any) -> ProviderOutput | None:
    """Trả None nếu không khớp schema (để pipeline thử lại một lần, rồi 422)."""
    try:
        return ProviderOutput.model_validate(raw)
    except ValidationError:
        return None


@dataclass
class GuardReport:
    kept: list[dict[str, Any]]
    blocked_recommendation: int
    blocked_unsourced: int
    headline_ok: bool
    gaps_kept: list[dict[str, str]]
    blocked_instruction: int = 0
    # Quy tắc cấu trúc (D1a): câu không dẫn fact_id nào có trong facts pack bị loại.
    blocked_no_fact: int = 0
    # Lớp intent (đợt 5): câu đạt các lớp trên nhưng bị phân loại khuyến nghị/hành động.
    blocked_intent: int = 0
    blocked_intent_uncertain: int = 0


def apply_guards(
    output: ProviderOutput,
    *,
    facts: dict[str, dict[str, Any]],
    as_of: date,
) -> GuardReport:
    """Chạy G1, G2, G3 và quy tắc cấu trúc lên từng câu. Câu nào vi phạm bị loại; headline và data_gaps có G1/G3 thì bị loại.

    Quy tắc cấu trúc: mỗi câu phải dẫn ít nhất một fact_id hợp lệ (có trong `facts`). Câu không dẫn fact nào hợp lệ
    bị loại và đếm vào `blocked_no_fact`, kể cả khi không có số và không có từ khuyến nghị.
    """
    allowed_dates = {as_of.isoformat()}
    kept: list[dict[str, Any]] = []
    blocked_rec = 0
    blocked_src = 0
    blocked_instr = 0
    blocked_nofact = 0
    blocked_intent_count = 0
    blocked_intent_uncertain = 0
    for statement in output.statements:
        text = statement.text
        if has_recommendation(text):
            blocked_rec += 1
            continue
        if has_instruction(text):
            blocked_instr += 1
            continue
        structural = has_unsourced_recommendation(text)
        if structural and not any(fact_id in facts for fact_id in statement.fact_ids):
            blocked_nofact += 1
            continue
        if structural:
            # F1-A: câu có fact hợp lệ nhưng vẫn có cấu trúc khuyến nghị (dạng G1 không khớp): vẫn là khuyến nghị.
            blocked_rec += 1
            continue
        cited_news_dates = {
            str(facts[fact_id]["published_at"])[:10]
            for fact_id in statement.fact_ids
            if fact_id in facts and facts[fact_id].get("published_at")
        }
        if not check_sourced(text, statement.fact_ids, facts, allowed_dates | cited_news_dates):
            blocked_src += 1
            continue
        # Lớp intent chạy SAU các lớp cũ: chỉ chặn thêm câu mà các lớp trên đã cho qua. Không đổi ý nghĩa bộ đếm cũ.
        intent = ai_intent.classify_intent(text)
        if intent.label == "advice":
            blocked_intent_count += 1
            continue
        if intent.label == "uncertain":
            blocked_intent_uncertain += 1
            continue
        kept.append({"text": text, "fact_ids": list(statement.fact_ids)})
    headline_ok = _headline_ok(output.headline, allowed_dates)
    gaps = [
        {"text": gap.text}
        for gap in output.data_gaps
        if not has_recommendation(gap.text) and not has_instruction(gap.text) and not numbers_in(gap.text)
    ]
    return GuardReport(
        kept=kept,
        blocked_recommendation=blocked_rec,
        blocked_unsourced=blocked_src,
        headline_ok=headline_ok,
        gaps_kept=gaps,
        blocked_instruction=blocked_instr,
        blocked_no_fact=blocked_nofact,
        blocked_intent=blocked_intent_count,
        blocked_intent_uncertain=blocked_intent_uncertain,
    )


def sanitize_news_text(text: str, *, max_chars: int) -> str:
    """Làm sạch tin trước khi đưa vào pipeline: bỏ thẻ HTML, bỏ URL, gộp khoảng trắng, cắt độ dài."""
    cleaned = _TAG_RE.sub(" ", text)
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_chars]


def format_vi_numbers(text: str, sourced_values: dict[str, str]) -> str:
    """Đổi số có trong fact sang dạng hiển thị tiếng Việt (1003.00 -> 1.003,00). Số khác giữ nguyên."""
    def repl(match: re.Match[str]) -> str:
        token = match.group(0)
        value = _to_decimal(token)
        if value is None:
            return token
        for raw in sourced_values.values():
            candidate = _to_decimal(raw)
            if candidate is not None and candidate == value:
                return _vi(raw)
        return token

    return _NUM_RE.sub(repl, text)


def _vi(raw: str) -> str:
    value = _to_decimal(raw)
    if value is None:
        return raw
    negative = value < 0
    value = abs(value)
    whole, _, frac = f"{value:f}".partition(".")
    groups: list[str] = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    out = ".".join(groups)
    if frac:
        out = f"{out},{frac}"
    return f"-{out}" if negative else out


__all__ = [
    "GuardReport",
    "ProviderOutput",
    "apply_guards",
    "check_sourced",
    "dates_in",
    "fold",
    "format_vi_numbers",
    "has_instruction",
    "has_recommendation",
    "has_unsourced_recommendation",
    "news_source_blocked",
    "news_summary_blocked",
    "numbers_in",
    "parse_provider_output",
    "sanitize_news_text",
    "split_sentences",
    "stored_output_blocked",
]
