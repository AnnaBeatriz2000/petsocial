import re


_CNPJ_PATTERN = re.compile(r"[A-Z0-9]{12}\d{2}\Z")
_CNPJ_FORMATTING = re.compile(r"[./\-\s]")


def normalizar_cnpj(value):
    return _CNPJ_FORMATTING.sub("", str(value or "").strip().upper())


def validar_cnpj(value):
    cnpj = normalizar_cnpj(value)
    if not _CNPJ_PATTERN.fullmatch(cnpj) or len(set(cnpj)) == 1:
        return False

    digits = [ord(character) - 48 for character in cnpj]
    for length, weights in (
        (12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)),
        (13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)),
    ):
        remainder = sum(
            digit * weight
            for digit, weight in zip(digits[:length], weights)
        ) % 11
        expected = 0 if remainder < 2 else 11 - remainder
        if digits[length] != expected:
            return False

    return True
