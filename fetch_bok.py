"""한국은행 ECOS → bank-rates.json (예금은행 신규취급액 가중평균 수신금리, 월별)

  ECOS_KEY=... python tools/rates/fetch_bok.py out.json

정기예금 BEABAA211 · 정기적금 BEABAA212 (통계 121Y002). 최근 72개월.
한국은행 기준금리 (통계 722Y001, 항목 0101000) 도 같은 달로 맞춰 base 에 넣고, 가장 최근 달은 baseLast 에.
기준금리를 못 받아도 예적금 파일은 그대로 만든다 (base 만 빠짐).
두 계열의 마지막 달이 다르면 둘 다 있는 달까지만 쓴다. 값이 비면 실패로 끝내 이전 파일을 지킨다.
"""
import json, os, sys, urllib.request, datetime

KEY = os.environ.get('ECOS_KEY', '').strip()
if not KEY:
    sys.exit('ECOS_KEY 없음')
CODES = {'dep': 'BEABAA211', 'sav': 'BEABAA212'}
today = datetime.date.today()
end = f'{today.year}{today.month:02d}'
y, m = today.year - 6, today.month
start = f'{y}{m:02d}'

series = {}
for name, code in CODES.items():
    url = f'https://ecos.bok.or.kr/api/StatisticSearch/{KEY}/json/kr/1/200/121Y002/M/{start}/{end}/{code}'
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    rows = d.get('StatisticSearch', {}).get('row', [])
    if not rows:
        sys.exit(f'{code} 값 없음: {str(d)[:200]}')
    series[name] = {x['TIME']: float(x['DATA_VALUE']) for x in rows if x.get('DATA_VALUE') not in (None, '')}

# 기준금리 (실패해도 계속)
base = {}
try:
    url = f'https://ecos.bok.or.kr/api/StatisticSearch/{KEY}/json/kr/1/200/722Y001/M/{start}/{end}/0101000'
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    base = {x['TIME']: float(x['DATA_VALUE']) for x in d.get('StatisticSearch', {}).get('row', []) if x.get('DATA_VALUE') not in (None, '')}
    if not base:
        print('기준금리 값 없음:', str(d)[:200])
except Exception as e:
    print('기준금리 못 받음:', e)

months = sorted(set(series['dep']) & set(series['sav']))
# 빈 달 없이 이어진 마지막 구간만
def nxt(t):
    yy, mm = int(t[:4]), int(t[4:]) + 1
    return f'{yy + (mm > 12)}{(mm - 1) % 12 + 1:02d}'
run = [months[-1]]
for t in reversed(months[:-1]):
    if nxt(t) != run[0]:
        break
    run.insert(0, t)
run = run[-72:]
if len(run) < 13:
    sys.exit(f'달 수 부족: {len(run)}')
out = {'v': 1, 'src': '한국은행 ECOS 121Y002', 'from': run[0], 'to': run[-1],
       'dep': [series['dep'][t] for t in run], 'sav': [series['sav'][t] for t in run]}
if base and all(t in base for t in run):
    out['base'] = [base[t] for t in run]
    last = max(base)
    out['baseLast'] = [last, base[last]]
# 이미 있는 파일보다 오래된 값이면 덮어쓰지 않음 (ECOS 가 잠깐 이상한 값을 줄 때 대비)
try:
    old = json.load(open(sys.argv[1], encoding='utf-8'))
    if old.get('v') == 1 and old.get('to', '') > out['to']:
        sys.exit(f"받은 값({out['to']})이 기존({old['to']})보다 오래됨 → 그대로 둠")
except (OSError, ValueError):
    pass
with open(sys.argv[1], 'w', encoding='utf-8', newline='\n') as f:
    f.write(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n')
print(out['from'], '~', out['to'], len(run), '개월')
