"""Ordered checks for a figure answer and its cited page."""

from decimal import Decimal, InvalidOperation
import math
import re

NUMBER = r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
FORMATTED = re.compile(rf'(?:[+\-−]?\$?{NUMBER}|\(\$?{NUMBER}\))\Z')
TOKEN = re.compile(
    rf'\(\$?{NUMBER}\)|(?:(?<!\S)|(?<=[(\[:=]))[+\-−]\$?{NUMBER}(?!\w|[.,]\d)|(?<![\w.,+\-−$])\$?{NUMBER}(?!\w|[.,]\d)'
)
SCALE = re.compile(r'\b(thousands|millions|billions)\b', re.IGNORECASE)


def decimal_number(text: str) -> Decimal:
    """Convert a valid formatted number to an exact decimal."""
    negative = text.startswith('(')
    cleaned = text.strip('()').replace('$', '').replace(',', '').replace('−', '-')
    result = Decimal(cleaned)
    return result.copy_negate() if negative else result


def tokens(text: str) -> list[Decimal]:
    return [decimal_number(match.group()) for match in TOKEN.finditer(text)]


def normalized(text: str) -> str:
    return ' '.join(text.split())


def normalized_with_offsets(text: str) -> tuple[str, list[int]]:
    """Normalize whitespace while preserving original end offsets."""
    parts = list(re.finditer(r'\S+', text))
    offsets: list[int] = []
    for index, part in enumerate(parts):
        if index:
            offsets.append(part.start())
        offsets.extend(range(part.start() + 1, part.end() + 1))
    return ' '.join(part.group() for part in parts), offsets


def is_percentage(text: str, end: int) -> bool:
    return bool(re.match(r'[^\S\r\n]*(?:[%％]|percent\b|percentage[^\S\r\n]+points?\b)',
                         text[end:], re.IGNORECASE))


def check(answer: object, pages: dict[str, str]) -> str:
    if answer == 'not_found':
        return 'pass'
    if not isinstance(answer, dict):
        return 'fail:parse'
    if answer.get('status') == 'not_found' or answer.get('not_found') is True:
        return 'pass'
    if not {'value', 'scale', 'page', 'quote', 'units_quote', 'column_quote'} <= answer.keys():
        return 'fail:parse'
    value, scale, page = answer['value'], answer['scale'], answer['page']
    quote, units, column = answer['quote'], answer['units_quote'], answer['column_quote']
    if isinstance(value, bool):
        return 'fail:parse'
    try:
        if isinstance(value, Decimal) and value.is_finite():
            number = value
        elif isinstance(value, int):
            number = Decimal(value)
        elif isinstance(value, float) and math.isfinite(value):
            number = Decimal(str(value))
        elif isinstance(value, str) and FORMATTED.fullmatch(value):
            number = decimal_number(value)
        else:
            return 'fail:parse'
    except (InvalidOperation, ValueError):
        return 'fail:parse'
    if (not isinstance(scale, str) or scale.lower() not in {'thousands', 'millions', 'billions'}
            or isinstance(page, bool) or not isinstance(page, (int, str))
            or (isinstance(page, str) and not page.strip())
            or not isinstance(quote, str) or not quote.strip()
            or (units is not None and not isinstance(units, str))
            or (column is not None and not isinstance(column, str))):
        return 'fail:parse'
    page_text = pages.get(str(page))
    if page_text is None:
        return 'fail:page_shown'
    page_normal, page_offsets = normalized_with_offsets(page_text)
    quote_normal = normalized(quote)
    if quote_normal not in page_normal:
        return 'fail:quote_verbatim'
    quote_matches = list(TOKEN.finditer(quote_normal))
    page_spans = {match.span() for match in TOKEN.finditer(page_normal)}
    positions = (match.start() for match in re.finditer(f'(?={re.escape(quote_normal)})', page_normal))
    aligned_positions = [pos for pos in positions
                         if all((pos + match.start(), pos + match.end()) in page_spans
                                for match in quote_matches)]
    if not aligned_positions:
        return 'fail:value_in_quote'
    numbers = [decimal_number(match.group()) for match in quote_matches]
    if not any(decimal_number(match.group()) == number
               and not is_percentage(page_text, page_offsets[pos + match.end() - 1])
               for pos in aligned_positions for match in quote_matches):
        return 'fail:value_in_quote'
    if not SCALE.search(page_text):
        return 'ambiguous:units_unstated'
    if not units or not normalized(units) or normalized(units) not in page_normal:
        return 'fail:units_not_on_page'
    if {word.lower() for word in SCALE.findall(units)} != {scale.lower()}:
        return 'fail:units_mismatch'
    if len(numbers) > 1:
        if not column or not normalized(column):
            return 'ambiguous:column'
        if normalized(column) not in page_normal:
            return 'fail:column_not_on_page'
    return 'pass'
