"""Chuẩn hóa văn bản dùng chung cho lớp intent và lớp guard AI (thuần Python, chỉ thư viện chuẩn, không I/O).

Áp TRƯỚC khi chấm điểm/so khớp mẫu:
1. NFKC (gộp ký tự tương thích: chữ toàn chiều rộng, NBSP -> khoảng trắng, ligature).
2. Bỏ ký tự vô hình/định dạng: soft hyphen U+00AD, U+200B–U+200F, U+202A–U+202E, U+2060–U+206F, U+FEFF;
   bỏ ký tự điều khiển (trừ tab/xuống dòng).
3. Ghép chữ bị tách bằng dấu gạch/chấm: "N-ê-n", "m.u.a" -> "Nên", "mua".
4. Ghép chuỗi chữ đơn bị tách bằng khoảng trắng (>= 3 chữ): "n ê n" -> "nên", "c ắ t l ỗ" -> "cắtlỗ".
5. Khôi phục cụm hành động đã bị dính (chỉ với khóa trong `_PHRASES`): "cắtlỗ" -> "cắt lỗ", "catlo" -> "cat lo".
6. Gộp khoảng trắng, giữ xuống dòng.

Hàm không đổi nghĩa câu thường: văn bản không có ký tự lách thì kết quả chỉ khác ở khoảng trắng thừa.
"""

from __future__ import annotations

import re
import unicodedata

_INVISIBLE = re.compile("[­​-‏‪-‮⁠-⁯﻿]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Chữ đơn nối bằng dấu gạch/chấm/nhân: "N-ê-n", "m.u.a" (>= 2 dấu nối -> ghép thành một từ).
_DASHED = re.compile(r"(?<![^\W\d_])[^\W\d_](?:[-.·][^\W\d_](?![^\W\d_]))+")
# Chuỗi >= 3 chữ đơn cách nhau bằng khoảng trắng/tab: "n ê n", "c ắ t l ỗ".
_SPACED = re.compile(r"(?<![^\W\d_])[^\W\d_](?![^\W\d_])(?:[ \t]+[^\W\d_](?![^\W\d_])){2,}")
_WORD = re.compile(r"[^\W\d_]+")

# Cụm hành động nhiều chữ có thể bị ghép khi bị tách chữ. Khóa là dạng ghép (bỏ khoảng trắng), chữ thường.
_PHRASES = (
    "giải ngân", "chốt lời", "cắt lỗ", "rút vốn", "bắt đáy", "nắm giữ", "giữ nguyên", "mua thêm", "bán bớt",
    "mua vào", "bán ra", "tăng thêm", "giảm bớt", "đầu tư thêm", "đầu tư vào", "tích lũy", "dồn vốn",
    "đa dạng hóa", "cơ cấu lại", "tái cân bằng", "cân đối lại", "xuống tiền", "vào lệnh", "đặt lệnh",
    "bỏ lỡ", "giữ tiền", "canh mua", "xem xét lại",
)


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def _build_compact() -> dict[str, str]:
    table: dict[str, str] = {}
    for phrase in _PHRASES:
        accented = phrase.lower()
        table[accented.replace(" ", "")] = accented
        plain = _fold(phrase)
        table[plain.replace(" ", "")] = plain
    return table


_COMPACT = _build_compact()


def _restore(match: re.Match[str]) -> str:
    word = match.group(0)
    return _COMPACT.get(word.lower(), word)


def normalize_text(text: str) -> str:
    """Chuẩn hóa văn bản để so khớp. Tất định, không I/O, không đổi chữ hoa/thường (người gọi tự lower)."""
    out = unicodedata.normalize("NFKC", text or "")
    out = _INVISIBLE.sub("", out)
    out = _CONTROL.sub(" ", out)
    out = out.replace("\r", "\n")
    out = _DASHED.sub(lambda m: re.sub(r"[-.·]", "", m.group(0)), out)
    out = _SPACED.sub(lambda m: re.sub(r"[ \t]+", "", m.group(0)), out)
    out = _WORD.sub(_restore, out)
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r" *\n *", "\n", out)
    return out.strip()


__all__ = ["normalize_text"]
