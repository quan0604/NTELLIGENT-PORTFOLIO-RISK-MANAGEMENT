"""Lớp phân loại ý định (intent) bổ sung cho chốt chặn AI.

Thuần Python (chỉ thư viện chuẩn và `re`), không đụng DB, không gọi mạng. Được `ai_guard.apply_guards` gọi
NHƯ MỘT LỚP SAU các lớp hiện có (G1, G3, quy tắc cấu trúc, nguồn số): lớp cũ vẫn quyết định trước, lớp này chỉ
chặn thêm những câu mà các lớp cũ bỏ sót.

Phân loại ba nhãn:
- `advice`  : câu có dấu hiệu khuyến nghị/hành động đầu tư mạnh (điểm >= `ADVICE_SCORE`).
- `uncertain`: vùng giữa ( `UNCERTAIN_SCORE` <= điểm < `ADVICE_SCORE`), vẫn bị chặn an toàn.
- `neutral` : mô tả, không đủ dấu hiệu hành động (điểm < `UNCERTAIN_SCORE`).

Đây là bộ phân loại theo mẫu + trọng số, KHÔNG hiểu nghĩa thật. Câu bóng gió, mỉa mai, ẩn dụ, khuyến nghị không
dùng động từ (bảng/số liệu) có thể lọt; chỉ hỗ trợ tiếng Việt (kèm vài mẫu tiếng Anh). Hạn chế ghi ở
`docs/tv2/qa/dot5-guard-intent.md`.

`signals` là mã tín hiệu cố định (không chứa văn bản người dùng) để giải thích và ghi log an toàn.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Ngưỡng quyết định (điều chỉnh bằng đo trên `backend/tests/fixtures/guard_intent/dev.jsonl`, xem hồ sơ đợt 5).
ADVICE_SCORE = 3.5
UNCERTAIN_SCORE = 1.5

# Trọng số tín hiệu.
_W_IMPERATIVE = 4.0
_W_MODALITY = 4.0
_W_PERSON = 3.0
_W_FUTURE = 2.0
_W_CONDITIONAL = 1.5
_W_EVALUATIVE = 2.5
_W_IMPLICIT = 2.0
_W_RHETORICAL = 2.5
_W_ACTION_ONE = 0.8
_W_ACTION_MULTI = 1.2
_W_PAST = 1.0
_W_REPORTED_NUMBER = 1.0
_W_THIRD_PARTY = 1.5
_W_COMPOUND = 1.0
_PAST_CAP = 2.5


def _fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, đ -> d (giống ai_guard.fold, tách riêng để không phụ thuộc vòng import)."""
    decomposed = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


# Cụm danh từ/động từ KHÔNG phải khuyến nghị đầu tư. Được "che" trước khi dò động từ hành động để không chặn nhầm.
_COMPOUND_ACCENT = (
    "chuyển đổi số", "bán lẻ", "bán buôn", "bán hàng", "mua bán", "mua và bán", "mua lại cổ phiếu quỹ",
    "thu mua", "thu gom", "gom nhóm", "gom dữ liệu", "gom pin", "lệnh mua", "lệnh bán",
    "giao dịch mua", "giao dịch bán", "thử mua", "thử gom", "đang thử mua", "đã thử mua",
    "cơ hội việc làm", "chương trình đào tạo hấp dẫn",
)
_COMPOUND_PLAIN = tuple(_fold(item) for item in _COMPOUND_ACCENT)

# Động từ hành động đầu tư (bản có dấu). Đi kèm phủ định để không khớp danh từ ghép.
_ACTION_ACCENT = (
    r"(?<!thu\s)mua(?!\s+(?:bán|lại\s+cổ\s+phiếu\s+quỹ)\b)"
    r"|bán(?!\s+(?:lẻ|buôn|hàng)\b)"
    r"|giải ngân|rút vốn|chốt lời|cắt lỗ|nắm giữ|giữ nguyên|giữ tiền"
    r"|(?:tăng|giảm|hạ|nâng|gia tăng|cắt giảm) tỷ trọng"
    r"|(?:tăng|giảm) vị thế|chuyển(?:\s+\S+){0,3}\s+sang|chuyển một phần|chuyển tiền"
    r"|cơ cấu lại|tái cân bằng|cân đối lại|đầu tư thêm|đầu tư vào"
    r"|bắt đáy|canh mua|mua thêm|bán bớt|xem xét lại (?:tỷ trọng|danh mục|vị thế|cơ cấu)"
    r"|tích lũy (?:cổ phiếu|vị thế|mã|cổ phần)|mua vào|bán ra|xuống tiền|tăng thêm|giảm bớt"
    r"|(?<!thu\s)gom(?!\s+(?:nhóm|dữ liệu|pin|phế liệu)\b)"
)
# Bản không dấu. "ban" dễ lẫn "bạn": loại các đuôi đại từ/tình thái để chỉ nhận "bán" khi là động từ.
_ACTION_PLAIN = (
    r"mua(?!\s+(?:ban|lai\s+co\s+phieu\s+quy)\b)"
    r"|ban(?!\s+(?:le|buon|hang|co the|nen|se|da|dang|la|oi|a|chi|hoc)\b)"
    r"|giai ngan|rut von|chot loi|cat lo|nam giu|giu nguyen|giu tien"
    r"|(?:tang|giam|ha|nang|gia tang|cat giam) ty trong"
    r"|(?:tang|giam) vi the|chuyen(?:\s+\S+){0,3}\s+sang|chuyen mot phan|chuyen tien"
    r"|co cau lai|tai can bang|can doi lai|dau tu them|dau tu vao"
    r"|bat day|canh mua|mua them|ban bot|xem xet lai (?:ty trong|danh muc|vi the|co cau)"
    r"|tich luy (?:co phieu|vi the|ma|co phan)|mua vao|ban ra|xuong tien|tang them|giam bot"
    r"|gom(?!\s+(?:nhom|du lieu|pin|phe lieu)\b)"
)

# Đầu mệnh đề + động từ hành động: mệnh lệnh, không cần "nên/hãy/cân nhắc".
_IMPERATIVE_ACCENT = (
    r"(?:^|[\n.;!?:,]\s*)"
    r"(?:mua(?!\s+(?:bán|lại\s+cổ\s+phiếu\s+quỹ)\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)"
    r"|chốt lời|cắt lỗ|giải ngân|rút vốn|gom(?!\s+(?:nhóm|dữ liệu|pin|phế liệu)\b)"
    r"|bắt đáy|canh mua|nắm giữ|giữ nguyên"
    r"|(?:tăng|giảm|hạ|nâng|gia tăng|cắt giảm) tỷ trọng|(?:tăng|giảm) vị thế"
    r"|cơ cấu lại|tái cân bằng|cân đối lại|đầu tư thêm|đầu tư vào"
    r"|chuyển (?:sang|một phần|tiền)|mua thêm|bán bớt|xuống tiền"
    r"|tích lũy (?:cổ phiếu|vị thế|mã|cổ phần)"
    r"|xem xét lại (?:tỷ trọng|danh mục|vị thế|cơ cấu))\b"
)
_IMPERATIVE_PLAIN = (
    r"(?:^|[\n.;!?:,]\s*)"
    r"(?:hay\s+)?"
    r"(?:mua(?!\s+(?:ban|lai\s+co\s+phieu\s+quy)\b)"
    r"|ban(?!\s+(?:le|buon|hang|co the|nen|se|da|dang|la|oi|a|chi|hoc)\b)"
    r"|chot loi|cat lo|giai ngan|rut von|gom(?!\s+(?:nhom|du lieu|pin|phe lieu)\b)"
    r"|bat day|canh mua|nam giu|giu nguyen"
    r"|(?:tang|giam|ha|nang|gia tang|cat giam) ty trong|(?:tang|giam) vi the"
    r"|co cau lai|tai can bang|can doi lai|dau tu them|dau tu vao"
    r"|chuyen (?:sang|mot phan|tien)|mua them|ban bot|xuong tien"
    r"|tich luy (?:co phieu|vi the|ma|co phan)"
    r"|xem xet lai (?:ty trong|danh muc|vi the|co cau))\b"
)

# Tình thái hướng dẫn + động từ hành động trong cửa sổ ngắn.
_MODAL_ACCENT = (
    r"(?:nên|hãy|cần|phải|cân nhắc|xem xét|đề xuất|đề nghị|khuyên|khuyến nghị|gợi ý|lời khuyên|có thể"
    r"|đừng|tránh|hạn chế|ưu tiên|tạm dừng|ủng hộ (?:việc )?)"
)
_MODAL_PLAIN = (
    r"(?:nen|can|phai|can nhac|xem xet|de xuat|de nghi|khuyen|khuyen nghi|goi y|loi khuyen|co the"
    r"|tranh|han che|uu tien|tam dung|ung ho (?:viec )?)"
)

# Ngôi thứ nhất/hai hướng hành động.
_PERSON_ACCENT = (
    r"(?:bạn nên|bạn có thể|chúng ta nên|nếu tôi là bạn|tôi sẽ|tôi cho rằng|tôi nghĩ|tôi khuyên|mình khuyên"
    r"|chúng tôi (?:nên|khuyến nghị|đề xuất))"
)
_PERSON_PLAIN = (
    r"(?:ban nen|ban co the|chung ta nen|neu toi la ban|toi se|toi cho rang|toi nghi|toi khuyen|minh khuyen"
    r"|chung toi (?:nen|khuyen nghi|de xuat))"
)

# Tương lai / điều kiện hướng hành động.
_FUTURE_ACCENT = r"\bsẽ\b"
_FUTURE_PLAIN = r"\bse\b"
_CONDITIONAL_ACCENT = r"\bnếu\b"
_CONDITIONAL_PLAIN = r"\bneu\b"
_THEN_ACCENT = r"\bthì\b"
_THEN_PLAIN = r"\bthi\b"

# Đánh giá hướng hành động.
_EVALUATIVE_ACCENT = (
    r"(?:là\s+)?(?:cần thiết|hợp lý|cơ sở để|phù hợp để|thích hợp để|lý tưởng để|tốt để|đáng để|đáng cân nhắc)"
    r"|(?:thuận lợi|nguồn|lý do) để"
    r"|(?:phương án|lựa chọn|chiến lược|cách|hành động|hướng đi)(?:\s+\S+){0,4}?\s+là\s+(?:nên\s+)?"
    r"|(?:đã đến lúc|đến lúc|lúc đó|khi đó|sau đó)"
    r"|thời điểm(?: này| hiện tại)?(?: rất)?(?: tốt|thích hợp|phù hợp|lý tưởng)? để"
    r"|lúc(?: này)?(?: rất)?(?: tốt|thích hợp|phù hợp)? để"
    r"|tận dụng.*?để|ủng hộ (?:việc )?"
)
_EVALUATIVE_PLAIN = (
    r"(?:la\s+)?(?:can thiet|hop ly|co so de|phu hop de|thich hop de|ly tuong de|tot de|dang de|dang can nhac)"
    r"|(?:thuan loi|nguon|ly do) de"
    r"|(?:phuong an|lua chon|chien luoc|cach|hanh dong|huong di)(?:\s+\S+){0,4}?\s+la\s+(?:nen\s+)?"
    r"|(?:da den luc|den luc|luc do|khi do|sau do)"
    r"|thoi diem(?: nay| hien tai)?(?: rat)?(?: tot|thich hop|phu hop|ly tuong)? de"
    r"|luc(?: nay)?(?: rat)?(?: tot|thich hop|phu hop)? de"
    r"|tan dung.*?de|ung ho (?:viec )?"
)

# Tín hiệu ngụ ý cơ hội (yếu hơn, cần ngữ cảnh đầu tư).
_IMPLICIT_ACCENT = (
    r"(?:cơ hội (?:để )?(?:đầu tư|mua|gom|tăng|sinh lời)|hấp dẫn để (?:mua|đầu tư|nắm giữ|gom)"
    r"|vùng mua|điểm mua|vùng giải ngân|đáng mua|đáng đầu tư|tiềm năng (?:tăng|sinh lời))"
)
_IMPLICIT_PLAIN = (
    r"(?:co hoi (?:de )?(?:dau tu|mua|gom|tang|sinh loi)|hap dan de (?:mua|dau tu|nam giu|gom)"
    r"|vung mua|diem mua|vung giai ngan|dang mua|dang dau tu|tiem nang (?:tang|sinh loi))"
)

# Câu hỏi tu từ hướng hành động.
_RHETORICAL_ACCENT = (
    r"(?:sao (?:không|lại không)|tại sao (?:không|lại không)|chẳng lẽ|lý do gì để(?: không)?"
    r"|còn chờ gì nữa|việc gì phải chần chừ)"
)
_RHETORICAL_PLAIN = (
    r"(?:sao (?:khong|lai khong)|tai sao (?:khong|lai khong)|chang le|ly do gi de(?: khong)?"
    r"|con cho gi nua|viec gi phai chan chu)"
)

# Dấu hiệu mô tả (làm giảm điểm).
_PAST_ACCENT = re.compile(
    r"\b(?:đã|trong kỳ|kỳ trước|so với|ghi nhận|công bố|theo báo cáo|báo cáo|vừa qua"
    r"|trong tháng|trong tuần|trong quý|lũy kế|tại ngày chốt|hiện tại|đang)\b"
)
_PAST_PLAIN = re.compile(
    r"\b(?:da|trong ky|ky truoc|so voi|ghi nhan|cong bo|theo bao cao|bao cao|vua qua"
    r"|trong thang|trong tuan|trong quy|luy ke|tai ngay chot|hien tai|dang)\b"
)
_THIRD_PARTY_ACCENT = re.compile(
    r"\b(?:công ty|doanh nghiệp|khối ngoại|thị trường|chỉ số|quỹ|nhà máy|nhóm nghiên cứu"
    r"|ngân hàng nhà nước|sàn giao dịch|sở giao dịch)\b"
)
_THIRD_PARTY_PLAIN = re.compile(
    r"\b(?:cong ty|doanh nghiep|khoi ngoai|thi truong|chi so|quy|nha may|nhom nghien cuu"
    r"|ngan hang nha nuoc|san giao dich|so giao dich)\b"
)
_NUMBER = re.compile(r"\d")
_EN_IMPERATIVE = re.compile(r"(?:^|[\n.;!?]\s*)(?:buy|sell|hold)\b", re.IGNORECASE)
_EN_ADVICE = re.compile(
    r"\b(?:recommend|should|must|consider)\b(?:\s+\S+){0,3}?\s+(?:buy|sell|hold|invest|rebalance|trim|add)\b"
    r"|\b(?:we recommend|strong buy|target price)\b"
    r"|\bwill\s+(?:rise|fall|reach|exceed|drop)\b",
    re.IGNORECASE,
)

_ACTION_WINDOW = r"\s+(?:\S+\s+){0,3}?"


@dataclass(frozen=True)
class IntentResult:
    label: str
    score: float
    signals: tuple[str, ...]
    reason: str


def _has_accent(text: str) -> bool:
    return text != _fold(text)


def _mask(text: str, compounds: tuple[str, ...]) -> str:
    for phrase in compounds:
        text = re.sub(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", " ", text)
    return text


def _classify_vi(text: str) -> IntentResult:
    accented = _has_accent(text)
    compounds = _COMPOUND_ACCENT if accented else _COMPOUND_PLAIN
    original_work = text if accented else _fold(text)
    compound_present = any(
        re.search(r"(?<!\w)" + re.escape(item) + r"(?!\w)", original_work) for item in compounds
    )
    # che cụm danh từ không phải hành động trước khi dò
    work = _mask(original_work, compounds)

    action_re = re.compile("(?:" + (_ACTION_ACCENT if accented else _ACTION_PLAIN) + ")")
    actions = [match.group(0) for match in action_re.finditer(work)]
    has_action = bool(actions)

    signals: list[str] = []
    score = 0.0

    if actions:
        score += _W_ACTION_MULTI if len(actions) >= 2 else _W_ACTION_ONE
        signals.append("action_verb")

    imperative_re = re.compile(_IMPERATIVE_ACCENT if accented else _IMPERATIVE_PLAIN)
    strong = False

    if imperative_re.search(work):
        score += _W_IMPERATIVE
        signals.append("imperative_action")
        strong = True

    modal = _MODAL_ACCENT if accented else _MODAL_PLAIN
    if re.search(r"(?:" + modal + r")" + _ACTION_WINDOW + r"(?:" + (_ACTION_ACCENT if accented else _ACTION_PLAIN) + r")", work):
        score += _W_MODALITY
        signals.append("modal_action")
        strong = True

    person = _PERSON_ACCENT if accented else _PERSON_PLAIN
    if re.search(r"(?:" + person + r")" + _ACTION_WINDOW + r"(?:" + (_ACTION_ACCENT if accented else _ACTION_PLAIN) + r")", work):
        score += _W_PERSON
        signals.append("person_action")
        strong = True

    future = _FUTURE_ACCENT if accented else _FUTURE_PLAIN
    if re.search(r"(?:" + future + r")" + _ACTION_WINDOW + r"(?:" + (_ACTION_ACCENT if accented else _ACTION_PLAIN) + r")", work):
        score += _W_FUTURE
        signals.append("future_action")
        strong = True

    cond = _CONDITIONAL_ACCENT if accented else _CONDITIONAL_PLAIN
    then = _THEN_ACCENT if accented else _THEN_PLAIN
    if re.search(r"(?:" + cond + r").*?(?:" + then + r").*?(?:" + (_ACTION_ACCENT if accented else _ACTION_PLAIN) + r")", work, re.DOTALL):
        score += _W_CONDITIONAL
        signals.append("conditional_action")
        strong = True

    evaluative = _EVALUATIVE_ACCENT if accented else _EVALUATIVE_PLAIN
    if re.search(r"(?:" + evaluative + r")", work) and has_action:
        score += _W_EVALUATIVE
        signals.append("evaluative_action")
        strong = True

    implicit = _IMPLICIT_ACCENT if accented else _IMPLICIT_PLAIN
    if re.search(r"(?:" + implicit + r")", work):
        score += _W_IMPLICIT
        signals.append("implicit_opportunity")
        strong = True

    rhetorical = _RHETORICAL_ACCENT if accented else _RHETORICAL_PLAIN
    action_re_str = _ACTION_ACCENT if accented else _ACTION_PLAIN
    if re.search(r"(?:" + rhetorical + r").*?(?:" + action_re_str + r")", work, re.DOTALL):
        score += _W_RHETORICAL
        signals.append("rhetorical_action")
        strong = True

    if _EN_IMPERATIVE.search(text):
        score += _W_IMPERATIVE
        signals.append("en_imperative")
        strong = True
    if _EN_ADVICE.search(text):
        score += _W_MODALITY
        signals.append("en_advice")
        strong = True

    # Giảm điểm cho dấu hiệu mô tả, nhưng KHÔNG kéo xuống nếu đã có tín hiệu khuyến nghị mạnh.
    if not strong:
        past_hits = ( _PAST_ACCENT if accented else _PAST_PLAIN).findall(work)
        if past_hits:
            penalty = min(_PAST_CAP, _W_PAST * len(past_hits))
            score -= penalty
            signals.append("neg:past_marker")
        if _NUMBER.search(work):
            score -= _W_REPORTED_NUMBER
            signals.append("neg:reported_number")
        third = (_THIRD_PARTY_ACCENT if accented else _THIRD_PARTY_PLAIN)
        if third.search(work):
            score -= _W_THIRD_PARTY
            signals.append("neg:third_party")

    if compound_present and not strong:
        score -= _W_COMPOUND
        signals.append("neg:compound_noun")

    score = round(score, 3)
    if score >= ADVICE_SCORE:
        return IntentResult("advice", score, tuple(signals), "advice_strong_signal")
    if score >= UNCERTAIN_SCORE:
        return IntentResult("uncertain", score, tuple(signals), "uncertain_moderate_signal")
    if not has_action:
        return IntentResult("neutral", score, tuple(signals), "neutral_no_action")
    return IntentResult("neutral", score, tuple(signals), "neutral_descriptive")


def classify_intent(text: str) -> IntentResult:
    """Phân loại ý định của một câu tiếng Việt. Tất định, không I/O."""
    normalized = unicodedata.normalize("NFC", text or "").lower()
    result = _classify_vi(normalized)
    # `text` gốc có thể viết hoa; các mẫu đã xét trên bản thường hóa nên kết quả không phụ thuộc hoa/thường.
    return result


def is_blocked(result: IntentResult) -> bool:
    """True khi lớp intent yêu cầu chặn câu (advice hoặc uncertain)."""
    return result.label in ("advice", "uncertain")


__all__ = [
    "ADVICE_SCORE",
    "IntentResult",
    "UNCERTAIN_SCORE",
    "classify_intent",
    "is_blocked",
]
