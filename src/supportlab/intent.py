"""Interpret Turkish requests. No access to prices, order IDs or document scores."""
import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize('NFKD', text.lower().replace('ı', 'i'))
    return ' '.join(text.encode('ascii', 'ignore').decode().split())


# Only discard an explicitly rejected subject. "Teslim almadım" is a real issue.
EXCLUDED = re.compile(
    r'\b(?:iade\w*|geri odeme\w*|odeme\w*|kargo\w*|teslimat\w*|iptal\w*|degisim\w*)'
    r'(?:\s+(?:etmek|yapmak|hakkinda|ile ilgili|ilgili|icin|talebi|durumunu|sormak|falan|filan))*'
    r'\s+(?:istemiyorum|degil\w*|sormuyorum|istemem|dusunmuyorum)\b')


DECLINED = re.compile(
    r'\b(?:iade(?: talep)? (?:etmiyorum|yapmadim|etmedim|istemem)|iade (?:talebim|basvurum) yok'
    r'|(?:temsilci|yetkili|gorevli)\w* (?:baglama|baglamayin|iletme|iletmeyin))\b')


def active_subject(message):
    return EXCLUDED.sub(' ', DECLINED.sub(' ', normalize(message))).strip(' ,.!?-')


def private_details(text):
    """Reject obvious card numbers and credentials before generation or handoff."""
    return bool(re.search(r'(?:\d[ -]?){13,19}|\b(?:cvv|cvc|guvenlik kod\w*|sifre\w*|dogrulama kod\w*)\s*[:=]?\s*\d+', normalize(text)))


MONEY = r'para|kart|ekstre|odem|oded|tutar|meblag|tahsil|cekil|cekim|kesil|ucret|borclan|hesa[pb]'
RETURN = r'\biade|geri (ver|gon|yolla|od|yat|al|gide|gitt)|parami? geri|hesabima|bana yatti|ucretimi geri'
DELIVERY = r'kargo|paket|teslim|(?:siparis|urun)\w* (?:nere?de|gel|ne zaman|yolda|(?:hala )?yok)|dagitim|takip|yola cik|elime'
TIME = r'kac gun|ne zaman|ne kadar (?:sure|zaman)|sure[ms]|vaktim'


def direct_topic(q):
    """Resolve high-risk requests and unambiguous policy questions first."""
    def has(pattern):
        return bool(re.search(pattern, q))
    if has(r'\b(yetkili|temsilci|musteri hizmet|canli destek|insanla|gorevli|birin\w* bagla|talimat|sifre|iban'
           r'|iptal|garanti|kupon|indirim|fatura|abonelik|uyelik|kampanya|nakit odeme|kargo (ucret|fiyat)'
           r'|para gonder\b|geri (yatirin|verin|odeyin)|iade et\b|iade\w* (baslat|olustur|yapin|yap\b))'):
        return 'other'
    if has(r'\b(izinsiz|haberim (yok|olmadan)|bana ait degil|ben yapmadim|satin almadim|bilgim disinda|kartim calin'
           r'|(?:alisveris|siparis|islem)im yok|boyle bir (?:alisveris|islem|siparis)|benden habersiz|islemi tanimi)'):
        return 'dispute'
    if not q or has(r'^(geldi mi|ulasti mi|yatti mi|odeme(m)?( ne durumda)?|ne oldu|param nerede|para geldi mi)$'):
        return 'unclear'
    if has(MONEY) and has(r'\b(yerine|tutar\w* (yanlis|farkli|hatali)|yanlis tutar|fazla cek|tutar fark)'):
        return 'amount'
    if has(MONEY) and has(r'\b(mukerrer|cift (cek|odeme|tahsil)|fazla (para|odeme|tahsil|ucret)'
                          r'|(?:tekrar|yeniden|bir daha|ikinci (?:bir )?(?:kez|defa)) (?:para |ucret )?(?:cek|tahsil|alin|kesil)'
                          r'|(?:iki|2|birden fazla) (?:cekim|tahsil|kez|kere|defa|tane)(?! (?:sor|yaz|ara|dene|teslim)))'):
        if not has(r'cekilmedi|alinmadi|kesilmedi|cekim yok|cekim degil|tahsil edilmedi|odeme yapmadim|odemedim'):
            return 'duplicate'
        return 'refund' if has(RETURN) else 'shipment' if has(DELIVERY) else 'unclear'
    if has(r'\b(odeme yapmadim|odemedim|cekim yapmadim|kartimdan cekilmedi|odeme yapmayacagim)'):
        return 'other'
    if has(r'\b(adres\w* .*?(degis|yanlis|guncel)|yanlis adres|baska adres|yeni konum)'):
        return 'address'
    if has(r'teslim (edil|ol|gor|etmis)|teslimat yapil') and has(r'almadim|gelmedi|yok|ulasma|almadik'):
        return 'missing'
    if has(r'(kirik|hasarli|bozuk|kusurlu|catlak|ezik|yirtik)(?! (degil|yok))\b|calismiyor'):
        return 'damage'
    if has(r'\b(provizyon|bloke)'):
        return 'hold'
    if has(r'\b(tekrar|yeniden|bir daha) (odeme|ode[ms])'):
        return 'retry'
    if has(r'\btakip (?:numara|kod|no)'):
        return 'tracking'
    if has(RETURN):
        if has(r'\bdepo|geri (gonder|yolla)\w* .*?(aldi|vardi|ulasti|geldi)'):
            return 'arrival'
        if has(r'hem .*hem |iade\w* (ve|ile) kargo'):
            return 'unclear'
        if has(r'surec|onaylan|sonuclan|inceleme|basvurum|talebim|durumu|iadem (ne zaman|kac gun)'):
            return None
        if has(r'para|ucret|banka|hesab|yat[a-z]|tutar|odeme|kart'):
            if has(TIME) and has(r'edersem|gonderirsem|iade (suresi|kac)|geri odeme kac|para iadesi kac'):
                return 'refund_time'
        else:
            if has(r'gecir|suresi (?:dol|bit|gec)|gun\w* (?:asti|gecti)|sured[ei]n sonra'):
                return 'late'
            if has(r'actim|acilmis|denedim|kullandim|ambalaj|kutuyu ac'):
                return 'opened'
            if has(TIME + r'|kosul|sart|hakki|iade (edebilir|etmek istiyorum)|geri (verebilir|gonderebilir)'):
                return 'window'
    return None


def reconcile(q, topic):
    """Require consistent meaning before confirming a transaction."""
    def has(pattern):
        return bool(re.search(pattern, q))
    shipping = has(DELIVERY)
    paid = has(r'odedim|odeme(mi?|yi)? (yap|gonder|ald|tamamla|size)|siparis bedeli|tarafiniza|yatirdim'
               r'|parami aldiniz|para(yi)? (gonderdim|yolladim)|cekildi|cekilmis|hesabiniz|size (gecti|ulast)|havale|eft\b|parasini verdim')
    if topic == 'duplicate' and has(MONEY) and has(r'ayni|ikinci|fazla|tekrar|birden cok|iki|2|mukerrer|cift'):
        return 'duplicate'
    if shipping and not paid and not has(RETURN) and has(r'nere?de|yerini|teslimat tarihi|ne zaman|kargo\w* kontrol'):
        return 'shipment'
    if topic in ('damage','parts','wrong') and not has(r'hasarli degil|kirik degil|eksik degil|yanlis degil'):
        return topic
    if topic == 'address' and has(r'konum|adres|yonlendir'):
        return topic
    if topic == 'missing' and shipping and has(r'almadi|gelmedi|yok|ulasma'):
        return topic
    if has(RETURN):
        if topic in ('window','opened','late') and not has(MONEY) and not has(r'iadem|durum|inceleme|surec|sonuclan|onaylan|basvurum|talebim'):
            return topic
        return 'refund'
    if paid and shipping:
        return 'both'
    if shipping and (has(r'nere?de|ne zaman|takip|teslimat tarihi|yerini|yolda|soruyorum') or topic in ('shipment','both')):
        return 'shipment'
    # A signal that disagrees with a simple payment lookup needs review.
    if topic in ('dispute', 'amount') and has(MONEY):
        return topic
    if paid or (topic in ('purchase','both') and has(r'size|sizde|aldiniz|magaza|satin|tahsil|odedi|hesabiniza') and has(MONEY)):
        return 'purchase'
    if topic == 'refund' and has(r'param|geri|ucret'):
        return 'refund'
    if topic == 'shipment' and has(r'siparis|ulas|geldi|geliyor|gelir|gelecek|yolda|urun'):
        return 'shipment'
    if topic == 'other':
        return 'other'
    return 'unclear' if has(MONEY) or shipping or topic == 'unclear' else 'other'
