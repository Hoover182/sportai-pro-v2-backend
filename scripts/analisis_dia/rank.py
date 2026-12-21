import sys, os, pandas as pd
D = sys.argv[1]
t = pd.read_csv(os.path.join(D, "dom_mercados.csv"))
t["p_ref"] = t.prob_mercado_justa
t["p_min"] = t[["prob_modelo", "p_ref"]].min(axis=1)
t["valor_cons"] = t.p_min * t.cuota_betano - 1
t["dif_pt"] = (t.prob_modelo - t.p_ref) * 100
t.sort_values("valor_cons", ascending=False).to_csv(os.path.join(D, "dom_mercados_rank.csv"), index=False)
print(t.contexto.value_counts(dropna=False).head(10))
ok = (t.confiabilidad != "NO USAR") & ~t.contexto.fillna("").str.contains("DECISIVO|poca") & (t.cuota_betano >= 1.50) & (t.p_min >= 0.58)
c = t[ok].sort_values(["partido", "p_min"], ascending=[True, False])
pd.set_option("display.width", 250)
for (h, liga, part), g in c.groupby(["hora", "liga", "partido"], sort=False):
    print(f"\n## {liga} | {part}")
    for _, r in g.head(8).iterrows():
        print(f"   {r.apuesta[:55]:55s} mod {r.prob_modelo:5.1%} justa {r.p_ref:5.1%} ({r.dif_pt:+5.1f}) B365 {r.cuota_betano:5.2f} valor {r.valor_cons:+5.1%} {r.confiabilidad}")
