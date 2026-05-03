from __future__ import annotations


class SymbolFormatError(ValueError):
    """股票代码无法归一化时抛出。"""


def normalize_cn_symbol(symbol: str) -> str:
    """将常见 A股代码输入格式归一化为六位数字代码。"""
    cleaned = symbol.strip().upper()
    for prefix in ("SH", "SZ", "BJ"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    if "." in cleaned:
        left, right = cleaned.split(".", 1)
        cleaned = left if left.isdigit() else right

    if not (len(cleaned) == 6 and cleaned.isdigit()):
        raise SymbolFormatError(f"无效的 A股代码：{symbol}")
    return cleaned


def infer_cn_exchange(symbol: str) -> str:
    code = normalize_cn_symbol(symbol)
    if code.startswith(("600", "601", "603", "605", "688", "900")):
        return "SH"
    if code.startswith(("000", "001", "002", "003", "200", "300", "301")):
        return "SZ"
    if code.startswith(("430", "830", "831", "832", "833", "834", "835", "836", "837", "838", "839", "870", "871", "872", "873", "889")):
        return "BJ"
    return "CN"
