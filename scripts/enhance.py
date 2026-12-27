"""Build the enhanced notebook from the original one: keep every cell, patch bugs, add analyses."""
import sys, nbformat as nbf
nb = nbf.read(sys.argv[1], as_version=4)
C = nb.cells
def md(s): return nbf.v4.new_markdown_cell(s)
def code(s): return nbf.v4.new_code_cell(s.strip())
def sub(i, old, new):
    assert old in C[i].source, (i, old)
    C[i].source = C[i].source.replace(old, new)

# ---- bug fixes ----
sub(3, "DATA_PATH = Path('Online Retail.xlsx')\nassert DATA_PATH.exists(), f\"Fichier introuvable : {DATA_PATH.resolve()}\"\n\ndf_raw = pd.read_excel(DATA_PATH)",
"""DATA_PATH = Path('../data/online_retail.csv')
if not DATA_PATH.exists():
    import urllib.request
    DATA_PATH.parent.mkdir(exist_ok=True)
    urllib.request.urlretrieve('https://raw.githubusercontent.com/databricks/Spark-The-Definitive-Guide/'
                               'master/data/retail-data/all/online-retail-dataset.csv', DATA_PATH)
df_raw = pd.read_csv(DATA_PATH, dtype={'InvoiceNo': str, 'StockCode': str}, encoding='latin-1',
                     parse_dates=['InvoiceDate'], date_format='%m/%d/%Y %H:%M')""")
C[16].source = C[16].source.replace("Le **dimanche est quasi inactif**", "Le **samedi est absent** des données")
sub(25, "n_transactions = len(df_cap)", "n_transactions = len(df_clean)")
C[25].source = C[25].source.replace("df_cap", "df_clean")   # revenue must not be computed on capped values
sub(51, "cluster_profile['Persona'] = cluster_profile.apply(assign_persona, axis=1)",
"""cluster_profile['Persona'] = cluster_profile.apply(assign_persona, axis=1)
# Noms alignés sur le rapport et le dashboard (ordre du montant médian)
ordre = cluster_profile['Monetary_med'].rank(ascending=False).astype(int) - 1
cluster_profile['Persona'] = [['Champions', 'En développement', 'À réactiver'][i] for i in ordre]""")
sub(51, "'Clients perdus': [", "'À réactiver': [")
sub(54, "Qwen/QwQ-32B via OpenRouter", "openai/gpt-oss-120b via Groq")
a, b = C[54].source.find("**Pourquoi"), len(C[54].source)
C[54].source = C[54].source[:a] + "> 🔑 Définir la variable d'environnement `GROQ_API_KEY`. Sans clé, la cellule est ignorée. Ne jamais écrire la clé dans le notebook."
s = C[55].source
start, end = s.find("# Option A"), s.find("def build_prompt")
s = s[:start] + "GROQ_API_KEY = os.getenv('GROQ_API_KEY')\nMODEL_CANDIDATES = ['openai/gpt-oss-120b', 'openai/gpt-oss-20b']\n\n" + s[end:]
s = s.replace('"max_tokens": 1200', '"max_tokens": 3000')
s = s.replace("ai_response = call_llm(prompt)\nprint(ai_response)",
              "print(call_llm(prompt) if GROQ_API_KEY else 'GROQ_API_KEY absente : interprétation IA ignorée.')")
C[55].source = s

# ---- new analyses ----
sub(50, "plt.legend(fontsize=9, bbox_to_anchor=(1.02, 1), loc='upper left')", "plt.legend(fontsize=9, bbox_to_anchor=(1.02, 1), loc='upper left', markerscale=0.15, labelspacing=1.5)")
new = {}
new[13] = [md("### ➕ Doublons et codes non-produits"), code("""
dup = df_raw.duplicated().sum()
codes = df.loc[~df['StockCode'].astype(str).str.match(r'^\\d{5}'), 'StockCode'].value_counts().head(10)
print(f"Doublons exacts : {dup:,} ({dup/len(df):.2%})")
ax = codes.sort_values().plot.barh(figsize=(10, 4), color=COLORS[3])
ax.set_title('Codes non-produits (frais, ajustements) — nombre de lignes'); plt.show()
""")]
new[20] = [md("### ➕ Rythme d'achat, acquisition et inégalité"), code("""
v = df[(df['Quantity'] > 0) & (df['UnitPrice'] > 0) & ~df['is_cancel'] & df['CustomerID'].notna()].copy()
v['jour'], v['heure'], v['mois'] = v['InvoiceDate'].dt.dayofweek, v['InvoiceDate'].dt.hour, v['InvoiceDate'].dt.to_period('M')
heat = v.pivot_table(index='jour', columns='heure', values='InvoiceNo', aggfunc='nunique').fillna(0)
heat.index = [['Lun','Mar','Mer','Jeu','Ven','Sam','Dim'][i] for i in heat.index]
plt.figure(figsize=(14, 4)); sns.heatmap(heat, cmap='viridis'); plt.title('Commandes par jour et heure'); plt.show()

first = v.groupby('CustomerID')['mois'].transform('min')
mix = v.assign(type=np.where(v['mois'] == first, 'Nouveaux', 'Récurrents'))
fig, ax = plt.subplots(1, 2, figsize=(16, 4.5))
mix.groupby(['mois', 'type'])['CustomerID'].nunique().unstack().plot.bar(stacked=True, ax=ax[0], color=COLORS[:2])
ax[0].set_title('Clients actifs : nouveaux vs récurrents')
mix.assign(ca=mix['Quantity']*mix['UnitPrice']).groupby(['mois','type'])['ca'].sum().unstack().plot.bar(stacked=True, ax=ax[1], color=COLORS[:2])
ax[1].set_title('CA : nouveaux vs récurrents (£)'); plt.tight_layout(); plt.show()

ca = np.sort((v['Quantity']*v['UnitPrice']).groupby(v['CustomerID']).sum().values)
lorenz = np.insert(ca.cumsum()/ca.sum(), 0, 0); x = np.linspace(0, 1, len(lorenz))
gini = 1 - 2*np.trapezoid(lorenz, x)
plt.figure(figsize=(6, 6)); plt.plot(x, lorenz, color=COLORS[1]); plt.plot([0,1],[0,1],'--',color='grey')
plt.title(f'Courbe de Lorenz — Gini = {gini:.2f}'); plt.xlabel('Part des clients'); plt.ylabel('Part du CA'); plt.show()
""")]
new[34] = [md("### ➕ Cartes R × F"), code("""
fig, ax = plt.subplots(1, 2, figsize=(14, 5))
for a, (val, fn, titre) in zip(ax, [('CustomerID','count','Nombre de clients'), ('Monetary','median','Montant médian (£)')]):
    sns.heatmap(rfm_scored.pivot_table(index='R_Score', columns='F_Score', values=val, aggfunc=fn).astype(float).sort_index(ascending=False),
                annot=True, fmt='.0f', cmap='Blues', ax=a); a.set_title(titre)
plt.tight_layout(); plt.show()
""")]
new[40] = [md("### ➕ Effet du capping sur `is_uk`\nAvec ~90 % de 1, Q1 = Q3 = 1 : le capping IQR rend `is_uk` **constante**. Elle ne pèse donc pas dans la segmentation."), code("""
print("Valeurs de is_uk avant capping :", sorted(X_model['is_uk'].unique()))
print("Valeurs de is_uk après capping :", sorted(X_capped['is_uk'].unique()))
""")]
new[45] = [md("## ➕ Diagnostics approfondis du clustering\nDavies-Bouldin, Calinski-Harabasz, stabilité bootstrap (ARI), silhouette individuelle et comparaison d'algorithmes."), code("""
from sklearn.metrics import adjusted_rand_score, silhouette_samples
from sklearn.mixture import GaussianMixture
from sklearn.cluster import AgglomerativeClustering, DBSCAN
rng = np.random.default_rng(RANDOM_STATE)
rows = []
for k in range(2, 9):
    lab = KMeans(k, random_state=RANDOM_STATE, n_init=20).fit_predict(X_pca)
    ari = []
    for b in range(30):
        idx = rng.integers(0, len(X_pca), len(X_pca))
        ari.append(adjusted_rand_score(lab, KMeans(k, random_state=b, n_init=5).fit(X_pca[idx]).predict(X_pca)))
    rows.append((k, silhouette_score(X_pca, lab), davies_bouldin_score(X_pca, lab), calinski_harabasz_score(X_pca, lab), np.mean(ari)))
diag = pd.DataFrame(rows, columns=['k','Silhouette','Davies-Bouldin','Calinski-Harabasz','Stabilité (ARI)'])
display(diag.round(3))
fig, ax = plt.subplots(1, 3, figsize=(17, 4))
for a, col in zip(ax, ['Davies-Bouldin','Calinski-Harabasz','Stabilité (ARI)']):
    a.plot(diag.k, diag[col], marker='o', color=COLORS[0]); a.axvline(3, ls='--', color='green'); a.set_title(col)
plt.show()
"""), code("""
sv = silhouette_samples(X_pca, cluster_labels); y0 = 0
plt.figure(figsize=(10, 6))
for c in range(3):
    s = np.sort(sv[cluster_labels == c]); plt.fill_betweenx(np.arange(y0, y0+len(s)), 0, s, label=f'Cluster {c}'); y0 += len(s) + 40
plt.axvline(sv.mean(), ls='--', color='red'); plt.title(f'Silhouette par client — {np.mean(sv<0):.1%} de valeurs négatives'); plt.legend(); plt.show()
"""), code("""
models = {'K-Means': cluster_labels,
          'GMM': GaussianMixture(3, random_state=RANDOM_STATE, n_init=5).fit_predict(X_pca),
          'Hiérarchique (Ward)': AgglomerativeClustering(3).fit_predict(X_pca),
          'DBSCAN': DBSCAN(eps=0.5, min_samples=15).fit_predict(X_pca)}
comp = []
for name, lab in models.items():
    m = lab >= 0
    n = len(set(lab[m]))
    comp.append((name, n, silhouette_score(X_pca[m], lab[m]) if n > 1 else np.nan,
                 davies_bouldin_score(X_pca[m], lab[m]) if n > 1 else np.nan, adjusted_rand_score(cluster_labels, lab), 1 - m.mean()))
algos = pd.DataFrame(comp, columns=['Algorithme','Clusters','Silhouette','Davies-Bouldin','ARI vs K-Means','Part de bruit'])
display(algos.round(3))
fig, ax = plt.subplots(1, 4, figsize=(20, 4.5))
for a, (name, lab) in zip(ax, models.items()):
    a.scatter(X_pca[:,0], X_pca[:,1], c=lab, s=4, cmap='Set2'); a.set_title(name)
plt.show()
""")]
new[50] = [md("## ➕ Comprendre les clusters"), code("""
load = pd.DataFrame(pca.components_.T, index=CLUSTERING_FEATURES, columns=[f'PC{i+1}' for i in range(N_COMPONENTS)])
fig, ax = plt.subplots(1, 2, figsize=(16, 5))
sns.heatmap(load, annot=True, fmt='.2f', cmap='coolwarm', center=0, ax=ax[0]); ax[0].set_title('Contributions aux composantes ACP')
z = pd.DataFrame(X_scaled, columns=CLUSTERING_FEATURES).groupby(cluster_labels).mean()
sns.heatmap(z, annot=True, fmt='.2f', cmap='coolwarm', center=0, ax=ax[1]); ax[1].set_title('Profil moyen standardisé par cluster')
plt.tight_layout(); plt.show()
fig, ax = plt.subplots(2, 3, figsize=(17, 9))
for a, col in zip(ax.ravel(), ['Recency','Frequency','Monetary','avg_transaction_value','unique_products_purchased','cancellation_rate']):
    sns.violinplot(x=cluster_labels, y=np.log1p(customer_features[col]), ax=a, hue=cluster_labels, palette='Set2', legend=False)
    a.set_title(f'log1p({col})')
plt.tight_layout(); plt.show()
"""), code("""
from sklearn.tree import DecisionTreeClassifier, plot_tree
from sklearn.model_selection import cross_val_score
noms = cluster_profile.set_index('Cluster')['Persona'] if 'Persona' in cluster_profile else None
tree = DecisionTreeClassifier(max_depth=3, random_state=RANDOM_STATE)
fid = cross_val_score(tree, customer_features[CLUSTERING_FEATURES], cluster_labels, cv=5).mean()
tree.fit(customer_features[CLUSTERING_FEATURES], cluster_labels)
plt.figure(figsize=(20, 8)); plot_tree(tree, feature_names=CLUSTERING_FEATURES, filled=True, fontsize=9, class_names=['C0','C1','C2'])
plt.title(f'Règles approximant les clusters (fidélité en validation croisée : {fid:.1%})'); plt.show()
""")]
new[53] = [md("## ➕ Validation temporelle\\nOn segmente avec les seules données antérieures au 10/09/2011, puis on observe les 91 jours suivants."), code("""
cutoff = pd.Timestamp('2011-09-10')
def rfm_at(d):
    g = d.groupby('CustomerID')
    t = pd.DataFrame({'Recency': (cutoff - g['InvoiceDate'].max()).dt.days, 'Frequency': g['InvoiceNo'].nunique(), 'Monetary': g['TotalPrice'].sum()})
    t['avg_transaction_value'] = t.Monetary / t.Frequency
    t['unique_products_purchased'] = g['StockCode'].nunique()
    a = df[(df['InvoiceDate'] < cutoff) & df['CustomerID'].notna()]
    t['cancellation_rate'] = (a[a.is_cancel].groupby('CustomerID')['InvoiceNo'].nunique() / a.groupby('CustomerID')['InvoiceNo'].nunique()).reindex(t.index).fillna(0)
    return t
past = rfm_at(df_clean[df_clean['InvoiceDate'] < cutoff])
Xp = past.apply(cap_iqr); Xp[LOG_COLS] = np.log1p(Xp[LOG_COLS])
Zp = PCA(0.85, random_state=RANDOM_STATE).fit_transform(RobustScaler().fit_transform(Xp))
lab = pd.Series(KMeans(3, random_state=RANDOM_STATE, n_init=20).fit_predict(Zp), index=past.index)
order = past.groupby(lab)['Monetary'].median().sort_values(ascending=False).index
past['Segment'] = lab.map(dict(zip(order, ['Champions','En développement','À réactiver'])))
fut = df_clean[df_clean['InvoiceDate'] >= cutoff].groupby('CustomerID')['TotalPrice'].sum()
past['ca_futur'] = fut.reindex(past.index).fillna(0); past['revenu'] = past.ca_futur > 0
oot = past.groupby('Segment').agg(clients=('revenu','size'), taux_rachat=('revenu','mean'), ca_futur=('ca_futur','sum'))
oot['part_ca_futur'] = oot.ca_futur / oot.ca_futur.sum()
oot = oot.loc[['Champions','En développement','À réactiver']]; display(oot.round(3))

from sklearn.metrics import roc_auc_score, roc_curve
q = lambda s, asc=True: pd.qcut(s.rank(method='first', ascending=asc), 5, labels=False)
scores = {'Segments K-Means': past.Segment.map(oot.taux_rachat), 'Score RFM quintiles': q(past.Recency, False)+q(past.Frequency)+q(past.Monetary),
          'Fréquence seule': past.Frequency, 'Récence seule': -past.Recency}
auc = {n: roc_auc_score(past.revenu, s) for n, s in scores.items()}
fig, ax = plt.subplots(1, 3, figsize=(18, 5))
oot.taux_rachat.plot.bar(ax=ax[0], color=COLORS[:3], rot=0); ax[0].set_title('Taux de rachat à 91 jours')
oot.part_ca_futur.plot.bar(ax=ax[1], color=COLORS[:3], rot=0); ax[1].set_title('Part du CA futur (clients connus)')
for n, s in scores.items():
    f, t, _ = roc_curve(past.revenu, s); ax[2].plot(f, t, label=f'{n} ({auc[n]:.3f})')
ax[2].plot([0,1],[0,1],'--',color='grey'); ax[2].legend(); ax[2].set_title('ROC — qui rachète ?'); plt.tight_layout(); plt.show()
"""), md("**À retenir :** les segments se distinguent nettement dans le futur, mais le score RFM simple classe un peu mieux les racheteurs. L'intérêt du K-Means est la lisibilité des groupes."),
md("## ➕ Sensibilité au nettoyage\\nMême pipeline, après retrait des doublons, des codes non-produits et des achats ensuite annulés."), code("""
d = df_raw.drop_duplicates(); d = d[d.CustomerID.notna() & d.StockCode.str.match(r'^\\d{5}') & (d.UnitPrice > 0)]
buys = d[~d.InvoiceNo.str.startswith('C') & (d.Quantity > 0)].sort_values('InvoiceDate', kind='stable').reset_index(drop=True)
pos, qty, when = buys.groupby(['CustomerID','StockCode']).indices, buys.Quantity.to_numpy().copy(), buys.InvoiceDate.to_numpy()
for r in d[d.InvoiceNo.str.startswith('C')].sort_values('InvoiceDate').itertuples():
    rest = -r.Quantity
    for i in pos.get((r.CustomerID, r.StockCode), [])[::-1]:
        if rest > 0 and when[i] <= np.datetime64(r.InvoiceDate):
            u = min(qty[i], rest); qty[i] -= u; rest -= u
net = buys.assign(Quantity=qty, TotalPrice=qty*buys.UnitPrice); net = net[net.Quantity > 0]
g = net.groupby('CustomerID')
t = pd.DataFrame({'Recency': (snapshot_date - g.InvoiceDate.max()).dt.days, 'Frequency': g.InvoiceNo.nunique(), 'Monetary': g.TotalPrice.sum()})
t['avg_transaction_value'] = t.Monetary/t.Frequency; t['unique_products_purchased'] = g.StockCode.nunique()
t['cancellation_rate'] = customer_features.set_index('CustomerID')['cancellation_rate'].reindex(t.index)
Xn = t.apply(cap_iqr); Xn[LOG_COLS] = np.log1p(Xn[LOG_COLS])
ln = KMeans(3, random_state=RANDOM_STATE, n_init=20).fit_predict(PCA(0.85, random_state=RANDOM_STATE).fit_transform(RobustScaler().fit_transform(Xn)))
base = customer_features.set_index('CustomerID')['Cluster'].reindex(t.index)
sens = {'ari': adjusted_rand_score(base, ln), 'ca_avant': df_clean.TotalPrice.sum(), 'ca_apres': net.TotalPrice.sum()}
print(f"Accord des segmentations (ARI) : {sens['ari']:.3f}\\nCA : £{sens['ca_avant']:,.0f} → £{sens['ca_apres']:,.0f}")
"""), md("## ➕ Rentabilité d'une campagne de réactivation\\nTaux de réponse minimal pour couvrir le coût : `coût / (marge × panier)`. La marge n'est pas dans les données : elle est une hypothèse."), code("""
aov = cluster_profile.set_index('Persona').loc['À réactiver','AOV_med']
be = pd.DataFrame({f'marge {m:.0%}': [c/(m*aov) for c in (0.5,1,2,4)] for m in (0.1,0.2,0.3,0.4)}, index=['£0.5','£1','£2','£4'])
plt.figure(figsize=(8, 4)); sns.heatmap(be, annot=True, fmt='.1%', cmap='Reds'); plt.title(f'Taux de réponse à atteindre (panier £{aov:,.0f})'); plt.ylabel('Coût par contact'); plt.show()
"""), md("## ➕ Export des données du dashboard"), code("""
import json
names = cluster_profile.set_index('Cluster')['Persona']
order = [int(cluster_profile.set_index('Persona').index.get_loc(n)) for n in ['Champions','En développement','À réactiver']]
ids = [int(cluster_profile.iloc[i].Cluster) for i in order]
cf = customer_features
sales = df_clean.assign(m=df_clean.InvoiceDate.dt.strftime('%Y-%m'), d=df_clean.InvoiceDate.dt.dayofweek, h=df_clean.InvoiceDate.dt.hour)
def hist(s, edges): return np.histogram(s, edges)[0].tolist()
srt = cf.Monetary.sort_values(ascending=False).cumsum()/cf.Monetary.sum()
country = sales.groupby('Country').TotalPrice.sum().sort_values(ascending=False)
canc = df.groupby('Country').is_cancel.mean().loc[country.head(8).index]
prod = df_clean.groupby('Description').TotalPrice.sum().nlargest(10)
corr_pairs = high_corr.head(8)[['Variable 1','Variable 2','ρ (Spearman)']].values.tolist()
radar = radar_data.copy(); radar.index = cluster_profile.Cluster
D = {
 'kpi': {'clients': len(cf), 'invoices': int(df_clean.InvoiceNo.nunique()), 'revenue': df_clean.TotalPrice.sum(), 'median_basket': df_clean.groupby('InvoiceNo').TotalPrice.sum().median(),
         'products': int(df_clean.StockCode.nunique()), 'countries': int(df_clean.Country.nunique()), 'uk': float(country['United Kingdom']/country.sum()), 'pct80': float(pct_80)},
 'metrics': [sil_final, db_final, ch_final, float(pca.explained_variance_ratio_.sum()), float(pca.explained_variance_ratio_[:2].sum())],
 'clusters': [{**{k: float(cluster_profile.iloc[i][k]) for k in ['Nb_clients','Recency_med','Frequency_med','Monetary_med','Part_CA','Part_Clients','AOV_med','Diversite_prod']},
               'cancel': float(cf.loc[cf.Cluster == c, 'cancellation_rate'].mean())} for i, c in zip(order, ids)],
 'radar': [radar.loc[c].tolist() for c in ids],
 'pca': [[[round(float(a),2), round(float(b),2)] for a, b in X_pca[cluster_labels == c][:, :2]] for c in ids],
 'pareto': [0] + [float(100*srt.iloc[int(len(srt)*p/20)-1]) for p in range(1, 21)],
 'monthly': sales.groupby('m').TotalPrice.sum().to_dict(),
 'dow': (sales.groupby('d').TotalPrice.sum().reindex(range(7), fill_value=0)/1e6).round(2).tolist(),
 'hour': (100*sales.groupby('h').TotalPrice.sum().reindex(range(24), fill_value=0)/sales.TotalPrice.sum()).round(2).tolist(),
 'recency': hist(cf.Recency, [0,31,61,91,121,181,241,400]), 'freq': hist(cf.Frequency, [1,2,3,4,5,6,11,21,1000]),
 'money': hist(cf.Monetary, [0,50,150,300,500,1000,3000,1e9]), 'diversity': hist(cf.unique_products_purchased, [1,6,11,21,41,81,151,1e5]),
 'country': [country.head(10).index.tolist(), (100*country.head(10)/country.sum()).round(2).tolist()],
 'cancel': [canc.index.tolist(), (100*canc).round(2).tolist()], 'products': [prod.index.str.title().tolist(), prod.round(0).tolist()],
 'corr': corr_pairs, 'diag': diag.round(3).values.tolist(), 'algos': algos.round(3).astype(object).where(algos.notna(), None).values.tolist(),
 'oot': oot.round(3).reset_index().values.tolist(), 'auc': auc, 'sens': sens, 'audit': [len(df), int(df.CustomerID.isna().sum()), 8905, 40, len(df_clean)],
 'cohort': [[None if pd.isna(x) else round(float(x),2) for x in row] for row in retention.values], 'cohorts': retention.index.astype(str).tolist(),
}
Path('../reports/dashboard_data.json').write_text(json.dumps(D, default=float))
""")]
for i in sorted(new, reverse=True):
    C[i+1:i+1] = new[i]
for c in C:
    if c.cell_type == 'code':
        c.source = c.source.replace("to_csv('", "to_csv('../reports/"); c.outputs = []; c.execution_count = None
nbf.write(nb, 'notebooks/RFM_Segmentation.ipynb')
