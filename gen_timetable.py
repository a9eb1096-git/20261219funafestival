#!/usr/bin/env python3
"""JR東日本 GTFS(zipを展開したフォルダ) から根岸駅の時刻表JSONを作る。
使い方: python3 gen_timetable.py <GTFS展開フォルダ> > negishi_timetable.json
GTFSが更新されたら再生成して、HTML内の const TT = {...}; を差し替えてください。
"""
import csv, collections, json, sys, os, re

G = sys.argv[1] if len(sys.argv) > 1 else '.'
ROUTE = '22'          # 京浜東北線・根岸線
STOP = '2241'         # 根岸
ISOGO = '磯子'

def rd(n):
    return csv.DictReader(open(os.path.join(G, n), encoding='utf-8'))

def sec(s):
    h, m, x = map(int, s.split(':'))
    return h * 3600 + m * 60 + x

stops = {r['stop_id']: r['stop_name'] for r in rd('stops.txt')}
trips = {r['trip_id']: r for r in rd('trips.txt') if r['route_id'] == ROUTE}
st = collections.defaultdict(list)
for r in rd('stop_times.txt'):
    if r['trip_id'] in trips:
        st[r['trip_id']].append(r)

cal = {r['service_id']: [int(r[d]) for d in ('monday','tuesday','wednesday','thursday','friday','saturday','sunday')] for r in rd('calendar.txt')}
ex = collections.defaultdict(dict)   # date -> {service_id: 1 add / 2 remove}
for r in rd('calendar_dates.txt'):
    ex[r['date']][r['service_id']] = int(r['exception_type'])
# 日付 -> その日有効なservice_id (例外日のみ)
exc = {}
for d, m in ex.items():
    on = [s for s, t in m.items() if t == 1]
    if on: exc[d] = on[0]

names, nidx = [], {}
def ni(n):
    if n not in nidx:
        nidx[n] = len(names); names.append(n)
    return nidx[n]

pats, pidx = [], {}
rows = []
for tid, l in st.items():
    l.sort(key=lambda x: int(x['stop_sequence']))
    k = [i for i, x in enumerate(l) if x['stop_id'] == STOP]
    if not k: continue
    k = k[0]; x = l[k]
    if x['pickup_type'] != '0' or x['drop_off_type'] != '0' or not x['departure_time']:
        continue                                  # 根岸で客扱いしない列車(回送等)は除外
    t = trips[tid]
    head = t['trip_headsign']
    if re.search(r'回送|試運転|臨時|団体', head):
        continue                                  # 乗れない列車は除外
    num = tid[3:].lstrip('0')                     # 列番(例 401A / 3840K)
    if num.endswith('K'):                         # 横浜線系: 3000K〜5999Kは快速、他のKは各駅停車
        rapid = 3000 <= int(num[:-1]) <= 5999
    else:                                         # 京浜東北線系: 途中通過駅ありなら快速
        rapid = any(m['pickup_type'] != '0' for m in l[1:-1])
    if t['direction_id'] == '0':                  # 南行(大船・磯子方面)は根岸以南に通過駅がないため全て各駅停車
        rapid = False
    pat = tuple(ni(stops[y['stop_id']]) for y in l[:k + 1])   # 根岸までの駅名(index=stop_sequence-1)
    if pat not in pidx:
        pidx[pat] = len(pats); pats.append(list(pat))
    iso = 1 if (t['direction_id'] == '1' and stops[l[0]['stop_id']] == ISOGO) else 0
    rows.append([tid, int(t['direction_id']), sec(x['departure_time']), int(x['stop_sequence']),
                 ni(head), 1 if rapid else 0, iso, pidx[pat], t['service_id']])
rows.sort(key=lambda r: (r[8], r[1], r[2]))
fi = next(rd('feed_info.txt'))
# 京浜東北線・根岸線の駅順(大宮→大船)。最も停車駅が多い南行列車から取る
longest = max((l for t, l in st.items() if trips[t]['direction_id'] == '0'), key=len)
line = [stops[x['stop_id']] for x in longest]
stn = next(r for r in rd('stops.txt') if r['stop_id'] == STOP)
out = {'feed': fi['feed_version'], 'start': fi['feed_start_date'], 'end': fi['feed_end_date'],
       'lat': float(stn['stop_lat']), 'lon': float(stn['stop_lon']), 'line': line, 'cal': cal, 'exc': exc, 'names': names, 'pats': pats, 'trips': rows}
print(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
