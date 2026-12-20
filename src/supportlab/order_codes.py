"""Separate explicit demo order references from prices and other numbers."""
import re

# Keep the original message for intent and policy search. Never infer an ID
# just because a digit sequence happens to exist in the catalogue.
NON_ORDER = re.compile(
    r'(?:₺|TL\b|TRY\b|\$|€)\s*\d+(?:[.,]\d+)*'
    r'|\d+(?:[.,]\d+)*\s*(?:₺|TL\b|TRY\b|lira\w*|dolar\w*|euro\w*|\$|€)'
    r'|\b(?:\d{1,2}[./-]){2}\d{4}\b|\b\d{4}[-/]\d\d?[-/]\d\d?\b'
    r"|\b(?:19|20)\d{2}(?=\s+(?:yıl|yil|senesi)|['’](?:de|da|te|ta)\b)"
    r'|\b(?:son\s*(?:4|dört|dort)\s*(?:hane|rakam)\w*|(?:kart|takip|işlem|referans|kargo|doğrulama)'
    r'\w*\s*(?:no|numara\w*|kod\w*))\s*[:#-]?\s*\d+'
    r'|\b\d+(?:[.,]\d+)*\s+(?:ödedim|odedim|yatırdım|yatirdim|liralık|tutarında)\b', re.I)
REFERENCE = re.compile(
    r'(?<!\w)(?:demo[\s‐‑–—-]*|#\s*|sipari[şs]\w*\s+(?:no|numara\w*|kod\w*)\s*[:#-]?\s*)'
    r'(\d+)(?!\w)|(?<![\w-])(\d+)\s*(?:no\.?lu|numaral[ıi]|kodlu)\s+sipari[şs]\w*', re.I)
BARE = re.compile(r'(?<![\w-])(\d{4})(?!\w)')


def resolve(message, selected, catalogue):
    """Return (code, remaining question, error). Never guess between orders."""
    text = NON_ORDER.sub(' ', message).strip()
    explicit = {a or b for a, b in REFERENCE.findall(text)}
    rest = REFERENCE.sub(' ', text).strip(' .?!,#-')
    bare = set(BARE.findall(rest))
    codes = explicit | bare
    invalid = 'Bu numarayla bir sipariş bulamadım. Lütfen dört haneli sipariş kodunuzu kontrol edin.'
    if len(codes) > 1:
        return '', '', 'Hangi siparişe bakalım? Lütfen tek bir sipariş numarası yazın.'
    code = next(iter(codes), selected)
    if (code and code not in catalogue) or (selected and selected not in catalogue):
        return '', '', invalid
    if re.search(r'\bdemo\b|\b\w+[-_]\d{4}|\d{5,}|(?:kod\w*|numara\w*)\s*:?\s*\d{1,3}\b', rest, re.I):
        return '', '', invalid
    if bare and not BARE.fullmatch(rest) and code != selected:
        # A number inside a sentence cannot silently replace the active order.
        if selected or not BARE.match(rest):
            return selected, '', 'Lütfen ilgili siparişi listeden seçin veya sipariş kodunun başına # koyun.'
    question = BARE.sub(' ', rest).strip(' .?!,#-') if codes else message.strip()
    return code, question, ''
