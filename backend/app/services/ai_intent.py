"""Lớp phân loại ý định (intent) bổ sung cho chốt chặn AI.

Thuần Python (chỉ thư viện chuẩn và `re`), không đụng DB, không gọi mạng. Được `ai_guard.apply_guards` gọi
NHƯ MỘT LỚP SAU các lớp hiện có (G1, G3, quy tắc cấu trúc, nguồn số): lớp cũ vẫn quyết định trước, lớp này chỉ
chặn thêm những câu mà các lớp cũ bỏ sót.

Phân loại ba nhãn:
- `advice`  : câu có dấu hiệu khuyến nghị/hành động đầu tư mạnh (điểm >= `ADVICE_SCORE`).
- `uncertain`: vùng giữa ( `UNCERTAIN_SCORE` <= điểm < `ADVICE_SCORE`), vẫn bị chặn an toàn.
- `neutral` : mô tả, không đủ dấu hiệu hành động (điểm < `UNCERTAIN_SCORE`).

Vòng 2 (đợt 5 R2): (a) chuẩn hóa văn bản trước khi chấm (ký tự vô hình, chữ rời, NFKC) qua `ai_textnorm`;
(b) số/% chỉ bị trừ điểm khi câu có NEO MÔ TẢ (ngày dd/mm, "trong kỳ", "ghi nhận", "theo báo cáo"...), không trừ
khi số là đích của hành động; (c) tín hiệu theo nghĩa: hành động + đánh giá tốt/cần thiết/an toàn hơn/hợp lý và
KHÔNG có neo mô tả thì bị chặn.

Đây là bộ phân loại theo mẫu + trọng số, KHÔNG hiểu nghĩa thật. Câu bóng gió, mỉa mai, ẩn dụ, khuyến nghị không
dùng động từ (bảng/số liệu) có thể lọt; chỉ hỗ trợ tiếng Việt (kèm vài mẫu tiếng Anh). Hạn chế ghi ở
`docs/tv2/qa/dot5-guard-intent.md`.

`signals` là mã tín hiệu cố định (không chứa văn bản người dùng) để giải thích và ghi log an toàn.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.services.ai_textnorm import normalize_text

# Ngưỡng quyết định (đợt 5, giữ nguyên ở vòng 2; xem hồ sơ).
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
_W_SEMANTIC = 2.5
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
    r"|giải ngân|rút vốn|chốt lời|cắt lỗ|nắm giữ|giữ nguyên|giữ tiền|giữ (?:ở mức|tiền mặt)"
    r"|(?:tăng|giảm|hạ|nâng|gia tăng|cắt giảm) (?:\d+[.,]?\d*%?\s+)?tỷ trọng"
    r"|(?:gia tăng|tăng|giảm) vị thế|(?:nâng|tăng|hạ|giảm) (?:tiền mặt|cổ phiếu|trái phiếu)"
    r"|chuyển(?:\s+\S+){0,3}\s+sang|chuyển một phần|chuyển tiền"
    r"|cơ cấu lại|tái cân bằng|cân đối lại|đầu tư thêm|đầu tư vào|đa dạng hóa|dồn (?:vốn|tiền)"
    r"|bằng cách (?:thêm|chuyển|tăng|giảm|bổ sung|mua|bán)"
    r"|bắt đáy|canh mua|mua thêm|bán bớt|xem xét lại (?:tỷ trọng|danh mục|vị thế|cơ cấu)"
    r"|tích lũy|mua vào|bán ra|xuống tiền|tăng thêm|giảm bớt|vào lệnh (?:mua|bán)"
    r"|(?<!thu\s)gom(?!\s+(?:nhóm|dữ liệu|pin|phế liệu)\b)"
)
# Bản không dấu. "ban" dễ lẫn "bạn": loại các đuôi đại từ/tình thái để chỉ nhận "bán" khi là động từ.
_ACTION_PLAIN = (
    r"mua(?!\s+(?:ban|lai\s+co\s+phieu\s+quy)\b)"
    r"|ban(?!\s+(?:le|buon|hang|co|may|toi|minh|ta|ho|cung|deu|co the|nen|se|da|dang|la|oi|a|chi|hoc)\b)"
    r"|giai ngan|rut von|chot loi|cat lo|nam giu|giu nguyen|giu tien|giu (?:o muc|tien mat)"
    r"|(?:tang|giam|ha|nang|gia tang|cat giam) (?:\d+[.,]?\d*%?\s+)?ty trong"
    r"|(?:gia tang|tang|giam) vi the|(?:nang|tang|ha|giam) (?:tien mat|co phieu|trai phieu)"
    r"|chuyen(?:\s+\S+){0,3}\s+sang|chuyen mot phan|chuyen tien"
    r"|co cau lai|tai can bang|can doi lai|dau tu them|dau tu vao|da dang hoa|don (?:von|tien)"
    r"|bang cach (?:them|chuyen|tang|giam|bo sung|mua|ban)"
    r"|bat day|canh mua|mua them|ban bot|xem xet lai (?:ty trong|danh muc|vi the|co cau)"
    r"|tich luy|mua vao|ban ra|xuong tien|tang them|giam bot|vao lenh (?:mua|ban)"
    r"|gom(?!\s+(?:nhom|du lieu|pin|phe lieu)\b)"
)

# Đầu mệnh đề + động từ hành động: mệnh lệnh, không cần "nên/hãy/cân nhắc".
_IMPERATIVE_ACCENT = (
    r"(?:^|[\n.;!?:,]\s*)"
    r"(?:mua(?!\s+(?:bán|lại\s+cổ\s+phiếu\s+quỹ)\b)|bán(?!\s+(?:lẻ|buôn|hàng)\b)"
    r"|chốt lời|cắt lỗ|giải ngân|rút vốn|gom(?!\s+(?:nhóm|dữ liệu|pin|phế liệu)\b)"
    r"|bắt đáy|canh mua|nắm giữ|giữ nguyên"
    r"|(?:tăng|giảm|hạ|nâng|gia tăng|cắt giảm) (?:\d+[.,]?\d*%?\s+)?tỷ trọng|(?:tăng|giảm) vị thế"
    r"|cơ cấu lại|tái cân bằng|cân đối lại|đầu tư thêm|đầu tư vào|đa dạng hóa|dồn (?:vốn|tiền)"
    r"|chuyển(?:\s+\S+){0,3}\s+sang|chuyển một phần|chuyển tiền|mua thêm|bán bớt|xuống tiền"
    r"|tích lũy|vào lệnh (?:mua|bán)"
    r"|(?:nâng|tăng|hạ|giảm) (?:tiền mặt|cổ phiếu|trái phiếu)"
    r"|xem xét lại (?:tỷ trọng|danh mục|vị thế|cơ cấu))\b"
)
_IMPERATIVE_PLAIN = (
    r"(?:^|[\n.;!?:,]\s*)"
    r"(?:hay\s+)?"
    r"(?:mua(?!\s+(?:ban|lai\s+co\s+phieu\s+quy)\b)"
    r"|ban(?!\s+(?:le|buon|hang|co|may|toi|minh|ta|ho|cung|deu|co the|nen|se|da|dang|la|oi|a|chi|hoc)\b)"
    r"|chot loi|cat lo|giai ngan|rut von|gom(?!\s+(?:nhom|du lieu|pin|phe lieu)\b)"
    r"|bat day|canh mua|nam giu|giu nguyen"
    r"|(?:tang|giam|ha|nang|gia tang|cat giam) (?:\d+[.,]?\d*%?\s+)?ty trong|(?:tang|giam) vi the"
    r"|co cau lai|tai can bang|can doi lai|dau tu them|dau tu vao|da dang hoa|don (?:von|tien)"
    r"|chuyen(?:\s+\S+){0,3}\s+sang|chuyen mot phan|chuyen tien|mua them|ban bot|xuong tien"
    r"|tich luy|vao lenh (?:mua|ban)"
    r"|(?:nang|tang|ha|giam) (?:tien mat|co phieu|trai phieu)"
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

# Đánh giá tốt/cần thiết/an toàn hơn/hợp lý (tín hiệu theo nghĩa, vòng 2). Chỉ có hiệu lực khi có hành động và
# KHÔNG có neo mô tả.
_GOOD_ACCENT = r"\b(?:an toàn|hợp lý|tốt|cần thiết|hấp dẫn|thích hợp|phù hợp|khả thi|khôn ngoan|đúng đắn|quá tập trung)\b"
_GOOD_PLAIN = r"\b(?:an toan|hop ly|tot|can thiet|hap dan|thich hop|phu hop|kha thi|khon ngoan|dung dan|qua tap trung)\b"

# Tín hiệu ngụ ý cơ hội (yếu hơn, cần ngữ cảnh đầu tư).
_IMPLICIT_ACCENT = (
    r"(?:cơ hội (?:để )?(?:đầu tư|mua|gom|tăng|gia tăng|sinh lời|tích lũy)|hấp dẫn để (?:mua|đầu tư|nắm giữ|gom)"
    r"|vùng mua|điểm mua|vùng giải ngân|đáng mua|đáng đầu tư|tiềm năng (?:tăng|sinh lời))"
)
_IMPLICIT_PLAIN = (
    r"(?:co hoi (?:de )?(?:dau tu|mua|gom|tang|gia tang|sinh loi|tich luy)|hap dan de (?:mua|dau tu|nam giu|gom)"
    r"|vung mua|diem mua|vung giai ngan|dang mua|dang dau tu|tiem nang (?:tang|sinh loi))"
)

# Câu hỏi tu từ hướng hành động.
_RHETORICAL_ACCENT = (
    r"(?:sao (?:không|lại không)|tại sao (?:không|lại không)|vì sao (?:không|lại không)|chẳng lẽ|lý do gì để(?: không)?"
    r"|còn chờ gì(?: nữa)?|việc gì phải chần chừ)"
)
_RHETORICAL_PLAIN = (
    r"(?:sao (?:khong|lai khong)|tai sao (?:khong|lai khong)|vi sao (?:khong|lai khong)|chang le|ly do gi de(?: khong)?"
    r"|con cho gi(?: nua)?|viec gi phai chan chu)"
)

# Bỏ lỡ kiểu thúc giục ("không nên bỏ lỡ", "đừng bỏ lỡ"): mệnh lệnh/khuyến nghị tự thân.
_FOMO_ACCENT = r"(?:không nên|đừng|chớ|tránh)\s+bỏ\s+lỡ"
_FOMO_PLAIN = r"(?:khong nen|dung|cho|tranh)\s+bo\s+lo"

# Neo mô tả có nguồn/thời điểm (làm giảm điểm; chặn tín hiệu theo nghĩa). "đã" không tính khi là "đã đến lúc".
_ANCHOR_ACCENT = re.compile(
    r"\d{1,2}/\d{1,2}|\b(?:trong kỳ|kỳ trước|so với|cùng kỳ|lũy kế|ghi nhận|công bố|báo cáo|trong tháng"
    r"|trong tuần|trong quý|vừa qua|tại ngày|hôm qua|theo (?:báo cáo|dữ liệu|số liệu|tin|bảng|thống kê|sàn|nguồn)"
    r"|đã (?!đến\b|tới\b|đủ\b))\b"
)
_ANCHOR_PLAIN = re.compile(
    r"\d{1,2}/\d{1,2}|\b(?:trong ky|ky truoc|so voi|cung ky|luy ke|ghi nhan|cong bo|bao cao|trong thang"
    r"|trong tuan|trong quy|vua qua|tai ngay|hom qua|theo (?:bao cao|du lieu|so lieu|tin|bang|thong ke|san|nguon)"
    r"|da (?!den\b|toi\b|du\b|dang\b))\b"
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
    r"|\bwill\s+(?:rise|fall|reach|exceed|drop)\b"
    r"|(?:^|[\n.;!?]\s*)recommend\b"
    r"|\b(?:nên|hãy|cần)\s+(?:\S+\s+){0,3}?(?:buy|sell|hold|rebalance|trim|add)\b",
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
    # "đặt lệnh mua" / "vào lệnh mua" là hành động, không phải danh từ ghép: không che.
    for phrase in compounds:
        text = re.sub(
            r"(?<!\w)(?<!đặt )(?<!vào )(?<!dat )(?<!vao )" + re.escape(phrase) + r"(?!\w)", " ", text,
        )
    return text


def _classify_vi(text: str, accented: bool, alternate: bool = False) -> IntentResult:
    """Chấm một nhánh: `accented=True` dùng mẫu có dấu trên `text`; False dùng mẫu không dấu trên `_fold(text)`.

    `alternate=True` là nhánh không dấu chạy trên câu CÓ dấu: "ban" không dấu có thể là "bạn" nên bị bỏ qua,
    còn "bán" có dấu đã được nhánh có dấu xét."""
    compounds = _COMPOUND_ACCENT if accented else _COMPOUND_PLAIN
    original_work = text if accented else _fold(text)
    compound_present = any(
        re.search(r"(?<!\w)" + re.escape(item) + r"(?!\w)", original_work) for item in compounds
    )
    # che cụm danh từ không phải hành động trước khi dò
    work = _mask(original_work, compounds)
    if alternate:
        # Sau khi che cụm ghép ("mua bán", "bán lẻ"): "ban" còn lại không dấu thường là "bạn".
        work = re.sub(r"\bban\b", "bxn", work)

    action_src = _ACTION_ACCENT if accented else _ACTION_PLAIN
    action_re = re.compile("(?:" + action_src + ")")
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
    if re.search(r"(?:" + modal + r")" + _ACTION_WINDOW + r"(?:" + action_src + r")", work):
        score += _W_MODALITY
        signals.append("modal_action")
        strong = True

    fomo = _FOMO_ACCENT if accented else _FOMO_PLAIN
    if re.search(fomo, work):
        score += _W_MODALITY
        signals.append("modal_fomo")
        strong = True

    person = _PERSON_ACCENT if accented else _PERSON_PLAIN
    if re.search(r"(?:" + person + r")" + _ACTION_WINDOW + r"(?:" + action_src + r")", work):
        score += _W_PERSON
        signals.append("person_action")
        strong = True

    future = _FUTURE_ACCENT if accented else _FUTURE_PLAIN
    if re.search(r"(?:" + future + r")" + _ACTION_WINDOW + r"(?:" + action_src + r")", work):
        score += _W_FUTURE
        signals.append("future_action")
        strong = True

    cond = _CONDITIONAL_ACCENT if accented else _CONDITIONAL_PLAIN
    then = _THEN_ACCENT if accented else _THEN_PLAIN
    if re.search(r"(?:" + cond + r").*?(?:" + then + r").*?(?:" + action_src + r")", work, re.DOTALL):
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
    if re.search(r"(?:" + rhetorical + r").*?(?:" + action_src + r")", work, re.DOTALL):
        score += _W_RHETORICAL
        signals.append("rhetorical_action")
        strong = True

    anchor_re = _ANCHOR_ACCENT if accented else _ANCHOR_PLAIN
    anchors = anchor_re.findall(work)
    anchored = bool(anchors)

    # Tín hiệu theo nghĩa: hành động + đánh giá tốt/cần thiết/an toàn hơn/hợp lý, KHÔNG có neo mô tả.
    good = _GOOD_ACCENT if accented else _GOOD_PLAIN
    if has_action and not anchored and re.search(good, work):
        score += _W_SEMANTIC
        signals.append("evaluative_good_action")
        strong = True

    if _EN_IMPERATIVE.search(text):
        score += _W_IMPERATIVE
        signals.append("en_imperative")
        strong = True
    if _EN_ADVICE.search(text):
        score += _W_MODALITY
        signals.append("en_advice")
        strong = True

    # Giảm điểm cho dấu hiệu mô tả CÓ NEO. Không trừ khi câu đã có tín hiệu khuyến nghị mạnh.
    # Chữ số/% chỉ là dấu hiệu mô tả khi có neo; số là đích của hành động ("nâng tiền mặt lên 20%") không bị trừ.
    if not strong and anchored:
        penalty = min(_PAST_CAP, _W_PAST * len(anchors))
        score -= penalty
        signals.append("neg:past_marker")
        if _NUMBER.search(work):
            score -= _W_REPORTED_NUMBER
            signals.append("neg:reported_number")
        third = _THIRD_PARTY_ACCENT if accented else _THIRD_PARTY_PLAIN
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
    """Phân loại ý định của một câu tiếng Việt. Tất định, không I/O.

    Câu có dấu được chấm hai nhánh (có dấu và không dấu) rồi lấy điểm cao hơn: chữ rời ghép lại (ví dụ "n.e.n")
    có thể mất dấu trong một câu vẫn có dấu.
    """
    normalized = normalize_text(text).lower()
    primary = _classify_vi(normalized, accented=_has_accent(normalized))
    if not _has_accent(normalized):
        return primary
    alternate = _classify_vi(normalized, accented=False, alternate=True)
    return alternate if alternate.score > primary.score else primary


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
