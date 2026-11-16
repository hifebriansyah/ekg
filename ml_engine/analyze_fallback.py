import json

with open('processed/summary.json') as f:
    d = json.load(f)
recs = d['record_details']

fallback_list = []
for k, v in recs.items():
    tot = v['total_windows_10s_non_overlapping']
    fb = v['fallback_zero_rr_windows']
    pct = (fb / tot) * 100
    fallback_list.append({
        'record_tag': k,
        'database': v['database'],
        'record': v['record'],
        'patient_tag': v['patient_tag'],
        'total_windows': tot,
        'fallback_windows': fb,
        'fallback_pct': round(pct, 2),
        'af_burden_pct': v['af_burden_pct'],
        'qrs_peaks': v['continuous_qrs_peaks_detected']
    })

fallback_list.sort(key=lambda x: x['fallback_pct'], reverse=True)

print("=== 10 REKAMAN DENGAN PERSENTASE RR FALLBACK TERTINGGI ===")
for i, r in enumerate(fallback_list[:10], 1):
    tag = r['record_tag']
    db = r['database']
    pct = r['fallback_pct']
    fb = r['fallback_windows']
    tot = r['total_windows']
    qrs = r['qrs_peaks']
    af = r['af_burden_pct']
    print(f"{i:2d}. {tag:15s} ({db:7s}): {pct:5.2f}% ({fb:,}/{tot:,}) | QRS Total: {qrs:,} | AF Burden: {af:5.2f}%")

fb_pcts = [r['fallback_pct'] for r in fallback_list]
ltaf_pcts = [r['fallback_pct'] for r in fallback_list if r['database'] == 'ltafdb']
shdb_pcts = [r['fallback_pct'] for r in fallback_list if r['database'] == 'shdb-af']

print("\nDistribusi Persentase Fallback Lintas 182 Rekaman:")
print(f"  LTAFDB (84 rekaman)  : Median {sorted(ltaf_pcts)[len(ltaf_pcts)//2]:.2f}% | Min {min(ltaf_pcts):.2f}% | Max {max(ltaf_pcts):.2f}%")
print(f"  SHDB-AF (98 rekaman) : Median {sorted(shdb_pcts)[len(shdb_pcts)//2]:.2f}% | Min {min(shdb_pcts):.2f}% | Max {max(shdb_pcts):.2f}%")
print(f"  Gabungan (182 rec)   : Median {sorted(fb_pcts)[len(fb_pcts)//2]:.2f}% | Min {min(fb_pcts):.2f}% | Max {max(fb_pcts):.2f}%")

count_under_5 = sum(1 for p in fb_pcts if p < 5.0)
count_over_20 = sum(1 for p in fb_pcts if p >= 20.0)
print(f"  Rekaman dengan fallback < 5%  : {count_under_5}/{len(fb_pcts)} ({count_under_5/len(fb_pcts)*100:.1f}%)")
print(f"  Rekaman dengan fallback >= 20%: {count_over_20}/{len(fb_pcts)} ({count_over_20/len(fb_pcts)*100:.1f}%)")
