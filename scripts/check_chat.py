"""Replay only fictional messages locally. Run from project root. CSV on stdout."""
import csv
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import run_presentation as app


def main():
    orders = app.customer.fixtures(app.load_archive()[0])
    out = csv.writer(sys.stdout)
    out.writerow(['No','Seçili','Mesaj','Dönen kod','Yanıt','Kaynak','Destek düğmesi','Saniye','Kontrol'])
    failures = 0
    with (ROOT/'evaluation/chat_cases.csv').open(encoding='utf-8-sig',newline='') as f:
        for i, case in enumerate(csv.DictReader(f), 1):
            start = time.monotonic()
            raw = app.customer.chat(case['message'], case['selected'], orders)
            reply = app.customer.public_reply(raw)
            source = raw.get('rag',{}).get('source','')
            offered = int(bool(reply.get('offer')))
            text = reply['answer']
            ok = (reply['code'] == case['expected_code']
                  and all(word in text for word in case['required'].split('|'))
                  and not any(word in text for word in case['forbidden'].split('|'))
                  and (not case['source'] or source == case['source'])
                  and (not case['offer'] or offered == int(case['offer'])))
            failures += int(not ok)
            out.writerow([i,case['selected'],case['message'],reply['code'],text,source,offered,
                          round(time.monotonic()-start,2),'Geçti' if ok else 'İncele'])
            sys.stdout.flush()
    return int(failures > 0)


if __name__ == '__main__':
    sys.exit(main())
