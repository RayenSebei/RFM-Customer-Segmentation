"""Fill the original dashboard design with computed values (reports/dashboard_data.json)."""
import json, re
D = json.load(open('reports/dashboard_data.json'))
h = open('dashboard/original.html', encoding='utf-8').read()
n = lambda x: f"{x:,.0f}".replace(',', ' ')
K, C = D['kpi'], D['clusters']

def seq(pattern, values, text):
    """Replace group 2 of successive matches with `values`."""
    it = iter(values)
    out, count = re.subn(pattern, lambda m: m[1] + str(next(it)) + m[3], text, count=len(values))
    assert count == len(values), (pattern, count)
    return out
def rep(old, new):
    global h
    assert old in h, old
    h = h.replace(old, new)

h = seq(r'(class="kpi-value">)(.*?)(</div>)', [n(K['clients']), n(K['invoices']), f"£{K['revenue']/1e6:.2f}M", f"£{K['median_basket']:.0f}", n(K['products']), K['countries']], h)
rep('Panier moyen / client', 'Panier médian / facture'); rep('CA médian ajusté', 'Médiane des factures')
rep('Majorité UK (91%)', f"UK : {K['uk']:.0%} du CA")
rep('~20% des clients', f"{K['pct80']:.0f}% des clients")
rep('Déc. 2010 → Nov. 2011 — saisonnalité visible en Q4', 'Déc. 2010 → 9 déc. 2011 (dernier mois partiel)')
rep('-397</div>', '-40</div>'); rep('397 924</div>', '397 884</div>')
M = D['metrics']
h = seq(r'(class="pill-value">)(.*?)(</div>)', [f'{M[0]:.3f}', f'{M[1]:.3f}', n(M[2]), f'{M[3]:.0%}'], h)
h = seq(r'(class="cluster-metric-val"[^>]*>)(.*?)(</div>)', [v for c in C for v in (f"{c['Recency_med']:.0f}j", f"{c['Frequency_med']:.0f}", f"£{n(c['Monetary_med'])}", f"{c['cancel']:.1%}")], h)
h = h.replace('Taux annulation</div>', 'Taux annul. moyen</div>')
shares = [x for c in C for x in (c['Part_CA'], c['Part_Clients'])]
h = seq(r'(<div class="progress-label"><span>[^<]*</span><span[^>]*>)(.*?)(</span>)', [f'{x:.0%}' for x in shares], h)
h = seq(r'(class="progress-fill" style="width:)(.*?)(%")', [f'{100*x:.0f}' for x in shares], h)
rep('≈ 58%', f'≈ {M[4]:.0%}')
rep('Le UK domine à 91% du CA total', f"Le UK domine à {K['uk']:.0%} du CA total"); rep('91% du CA au Royaume-Uni', f"{K['uk']:.0%} du CA au Royaume-Uni")
h = re.sub(r'La variable <code>is_uk</code> \(binaire\) a été intégrée.*?internationaux\.', 'La variable <code>is_uk</code> devient constante après le capping IQR : elle n\'influence donc pas les clusters.', h, flags=re.S)
rep('~45 SKU', f"~{C[0]['Diversite_prod']:.0f} SKU"); rep('~8 pour', f"~{C[2]['Diversite_prod']:.0f} pour")
h = re.sub(r'(<div class="insight-title">💡 Insight Temporel</div>).*?(</div>)', r'\1 Les commandes se concentrent entre <strong>10h et 15h</strong> en semaine ; le samedi est absent des données. Le créneau du jeudi midi est à <strong>tester</strong> pour les campagnes.\2', h, count=1, flags=re.S)
h = h.replace('397 924', '397 884').replace('0.306', f'{M[0]:.3f}')

def chart(cid, old_regex, new):
    """Swap the hand-typed data of one chart for computed data."""
    global h
    i = h.index(f"getElementById('{cid}')") if f"getElementById('{cid}')" in h else h.index(f"makeHistChart('{cid}'")
    tail, count = re.subn(old_regex, lambda m: new, h[i:], count=1, flags=re.S)
    assert count == 1, cid
    h = h[:i] + tail

chart('paretoChart', r'data: \[0,2,5.*?\]', 'data: D.pareto')
rep("const months = ['Déc 10','Jan','Fév','Mar','Avr','Mai','Jun','Jul','Aoû','Sep','Oct','Nov 11'];", 'const months = Object.keys(D.monthly);')
h = re.sub(r'const monthlyCA = \[.*?\];', 'const monthlyCA = Object.values(D.monthly);', h)
rep('i === 11 ?', "i === monthlyCA.indexOf(Math.max(...monthlyCA)) ?")
for cid, key in [('recencyChart','recency'), ('freqChart','freq'), ('monetaryChart','money'), ('diversityChart','diversity')]:
    chart(cid, r'vals: \[.*?\]', f'vals: D.{key}')
for i in range(3):
    h = re.sub(r"(label: '(?:Champions|En développement|À réactiver)', )data: \[[\d., ]+\]", lambda m, c=iter(range(3)): m[1] + f'data: D.radar[{next(c)}]', h, count=1) if False else h
it = iter(range(3))
h, count = re.subn(r"data: \[0\.\d+, 0\.\d+, 0\.\d+, 0\.\d+, 0\.\d+, 0\.\d+\]", lambda m: f'data: D.radar[{next(it)}]', h); assert count == 3
h, count = re.subn(r'// PCA 2D scatter \(simulated\).*?(?=new Chart)', '// PCA 2D : coordonnées réelles des clients\n', h, flags=re.S); assert count == 1
for i in range(3):
    rep(f"data: cl{i}.x.map((x,i) => ({{x, y:cl{i}.y[i]}}))", f"data: D.pca[{i}].map(([x,y]) => ({{x,y}}))")
chart('dowChart', r'data: \[1\.28.*?\]', 'data: D.dow')
chart('hourChart', r'data: \[0\.02.*?\]', 'data: D.hour')
for cid, key in [('countryChart','country'), ('cancelChart','cancel'), ('productChart','products')]:
    chart(cid, r'labels: \[.*?\],(\s*)datasets: \[\{ data: \[.*?\]', f'labels: D.{key}[0], datasets: [{{ data: D.{key}[1]')

corr_js = """const corrData = D.corr.map(([v1, v2, rho]) => {
  const kept = ['Recency','Frequency','Monetary','avg_transaction_value','unique_products_purchased','cancellation_rate','is_uk'];
  const out = [v1, v2].filter(v => !kept.includes(v));
  return { v1, v2, rho, decision: out.length ? '⛔ Retrait' : '✅ Conservées', reason: out.length ? 'Écartée : ' + out.join(', ') : 'Dimensions métier distinctes' };
});"""
h, count = re.subn(r'const corrData = \[.*?\n\];', lambda m: corr_js, h, flags=re.S); assert count == 1

lines = '\n'.join(f"- {name} : {c['Nb_clients']:.0f} clients ({c['Part_Clients']:.0%}), {c['Part_CA']:.0%} du CA, récence {c['Recency_med']:.0f}j, fréquence {c['Frequency_med']:.0f}, montant £{c['Monetary_med']:.0f}, annulation moyenne {c['cancel']:.0%}"
                  for name, c in zip(['Champions','En développement','À réactiver'], C))
prompt = f"""const SYSTEM_PROMPT = `Tu es un expert data science et CRM sur ce projet de segmentation RFM (Online Retail UK, 2010-2011).
541 909 lignes brutes, 397 884 après nettoyage, {K['clients']} clients, CA £{K['revenue']:,.0f}.
Pipeline : 7 variables, capping IQR, log1p, RobustScaler, ACP ({M[3]:.0%}), K-Means k=3. is_uk devient constante après capping.
Silhouette {M[0]:.3f}, Davies-Bouldin {M[1]:.3f}, Calinski-Harabasz {M[2]:.0f}.
{lines}
Validation à 91 jours, AUC : {', '.join(f'{k} {v:.3f}' for k, v in D['auc'].items())}.
Limites : clusters sphériques, capping, segmentation statique, pas de marge ni CLV.
Réponds en français, avec précision, en 250 mots maximum. Si une information manque, dis-le.`;"""
h, count = re.subn(r'const SYSTEM_PROMPT = `.*?`;', lambda m: prompt, h, flags=re.S); assert count == 1
rep("const GROQ_MODEL = 'llama-3.3-70b-versatile';", "const GROQ_MODEL = 'openai/gpt-oss-120b';")
rep('max_tokens: 600,', "max_tokens: 2000,\n        reasoning_effort: 'low',")

def card(title, sub, cid, extra=''):
    return f'<div class="chart-card"><div class="chart-title">{title}</div><div class="chart-sub">{sub}</div><div class="chart-area" style="height:240px"><canvas id="{cid}"></canvas></div>{extra}</div>'
def table(title, head, rows):
    cell = lambda x: '—' if x is None else x
    return (f'<div class="chart-card" style="margin-bottom:20px;overflow-x:auto"><div class="chart-title">{title}</div><table style="width:100%;border-collapse:collapse;font-size:13px;margin-top:12px">'
            + '<tr>' + ''.join(f'<th style="text-align:left;padding:8px;color:var(--text3)">{x}</th>' for x in head) + '</tr>'
            + ''.join('<tr>' + ''.join(f'<td style="padding:8px;border-top:1px solid var(--border)">{cell(x)}</td>' for x in r) + '</tr>' for r in rows) + '</table></div>')
cohort = ''.join(f'<tr><td style="padding:3px 8px">{m}</td>' + ''.join('<td></td>' if v is None else f'<td style="text-align:center;padding:3px;background:rgba(79,142,247,{min(v*1.6,1):.2f})">{v:.0%}</td>' for v in row) + '</tr>' for m, row in zip(D['cohorts'], D['cohort']))
page = ('<div class="page" id="page-validation"><div class="section-header"><div class="section-title">Validation & Robustesse</div>'
  '<div class="section-desc">Les segments tiennent-ils face au futur, au rééchantillonnage et à d\'autres algorithmes ?</div></div><div class="chart-grid-2">'
  + card('Taux de rachat à 91 jours', 'Segmentation faite avant le 10/09/2011', 'ootChart')
  + card('Qui va racheter ? (AUC)', '0.5 = hasard. Le score RFM simple fait mieux que K-Means', 'aucChart')
  + card('Silhouette selon k', 'Maximum à k = 3', 'silChart') + card('Stabilité bootstrap (ARI)', '30 rééchantillons par valeur de k', 'ariChart') + '</div>'
  + table('Comparaison des algorithmes', ['Algorithme','Clusters','Silhouette','Davies-Bouldin','ARI vs K-Means','Part de bruit'], D['algos'])
  + table('Validation temporelle', ['Segment','Clients','Taux de rachat','CA futur (£)','Part du CA futur'], [[s, c, f'{r:.0%}', n(v), f'{p:.0%}'] for s, c, r, v, p in D['oot']])
  + f'<div class="chart-card" style="overflow-x:auto;margin-bottom:20px"><div class="chart-title">Rétention par cohorte mensuelle</div><table style="font-size:11px;width:100%;margin-top:12px">{cohort}</table></div>'
  + f'<div class="insight-box green"><div class="insight-title">Robustesse au nettoyage</div>Retirer doublons, frais et achats annulés fait passer le CA de £{n(D["sens"]["ca_avant"])} à £{n(D["sens"]["ca_apres"])}, avec un accord de segmentation ARI de <strong>{D["sens"]["ari"]:.3f}</strong>.</div></div>\n')
rep('<!-- ===== PAGE 5: CHATBOT ===== -->', page + '<!-- ===== PAGE 5: CHATBOT ===== -->')
h, count = re.subn(r'(<div class="nav-item" onclick="showPage\(\'chatbot\'\)">)', r'''<div class="nav-item" onclick="showPage('validation')">
    <span class="nav-icon">✅</span>
    <span class="nav-label">Validation</span>
  </div>
  \1''', h); assert count == 1
extra = """
const bar = (id, labels, data, colors, max) => new Chart(document.getElementById(id), { type: 'bar',
  data: { labels, datasets: [{ data, backgroundColor: colors, borderRadius: 6 }] },
  options: { plugins: { legend: { display: false } }, scales: { y: { min: 0, max } } } });
bar('ootChart', D.oot.map(r => r[0]), D.oot.map(r => r[2]), [C0, C1, C2], 1);
bar('aucChart', Object.keys(D.auc), Object.values(D.auc), C0, 1);
bar('silChart', D.diag.map(r => r[0]), D.diag.map(r => r[1]), D.diag.map(r => r[0] === 3 ? C2 : C0));
bar('ariChart', D.diag.map(r => r[0]), D.diag.map(r => r[4]), D.diag.map(r => r[0] === 3 ? C2 : C0), 1);
"""
rep('// CORRELATION TABLE', 'VALIDATION CHARTS\n// ============================================================' + extra + '\n// ============================================================\n// CORRELATION TABLE') if False else None
i = h.rindex('</script>'); h = h[:i] + extra + h[i:]
slim = {k: D[k] for k in D if k not in ('cohort', 'cohorts', 'clusters', 'algos')}
i = h.index('// NAVIGATION'); i = h.rindex('<script>', 0, i) + len('<script>')
h = h[:i] + '\nconst D = ' + json.dumps(slim, separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/') + ';\n' + h[i:]
open('docs/index.html', 'w', encoding='utf-8').write(h)
