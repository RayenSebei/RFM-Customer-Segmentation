# Segmentation client par analyse RFM et K-Means

*Customer segmentation of 4,338 customers of a UK online retailer (UCI Online Retail, CC BY 4.0).*

PFA, ESSAI. Rayen Sbei et Chedly Omrane, encadré par Ikbel Ghrab.

| Segment | Clients | Part du CA | Récence méd. | Fréquence méd. | Montant méd. |
|---|---|---|---|---|---|
| Champions | 1 723 (40 %) | 80 % | 19 j | 5 | £1 871 |
| En développement | 687 (16 %) | 12 % | 73 j | 2 | £713 |
| À réactiver | 1 928 (44 %) | 8 % | 99 j | 1 | £305 |

![Projection](reports/figures/fig_21.png)

## Contenu
- `notebooks/RFM_Segmentation.ipynb` : qualité, EDA, variables, ACP, K-Means, diagnostics, comparaison d'algorithmes, validation temporelle, sensibilité.
- `docs/index.html` : dashboard interactif (GitHub Pages, dossier `/docs`), avec assistant Groq (clé saisie par l'utilisateur).
- `reports/figures/` : toutes les figures.

## Ce que l'analyse montre
- Les Champions rachètent à 77 % dans les 91 jours suivants, contre 41 % pour « À réactiver ».
- Le score RFM par quintiles prédit mieux le rachat (AUC 0,737) que les segments K-Means (0,677).
- Le segment intermédiaire est surtout défini par les annulations.
- `is_uk` devient constante après le capping et n'influence pas les clusters.

## Reproduire
```bash
pip install -r requirements.txt
python scripts/run_notebook.py
python scripts/build_dashboard.py
```
