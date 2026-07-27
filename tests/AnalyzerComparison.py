import json
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

def carica(path, label):
    with open(path, "r") as f:
        data = json.load(f)
    successi = [t for t in data if t["successo"]]
    return {
        "label": label,
        "t1t0": [(t["T1"] - t["T0"]) * 1000 for t in successi],
        "t2t1": [(t["T2"] - t["T1"]) * 1000 for t in successi],
        "t3t2": [(t["T3"] - t["T2"]) * 1000 for t in successi],
        "tot":  [(t["T3"] - t["T0"]) * 1000 for t in successi],
    }

ddos  = carica("DDoS-PSHACK/logs/ddos_pshack_test.json",    "DDoS-PSHACK_FLOOD")
recon = carica("RECON-PORTSCAN/logs/recon_portscan_test.json",  "RECON-PORTSCAN")

colori = {"DDoS-PSHACK_FLOOD": "#3498db", "RECON-PORTSCAN": "#2ecc71"}

plt.style.use("seaborn-v0_8-whitegrid")

#--Bar chart comparativo con error bar--
fig, ax = plt.subplots(figsize=(11, 6))

fasi      = ["T0→T1\n(rilevamento binario)",
             "T1→T2\n(classificazione attacco)",
             "T2→T3\n(risposta vittima)"]
chiavi    = ["t1t0", "t2t1", "t3t2"]
x         = np.arange(len(fasi))
width     = 0.35

for j, ds in enumerate([ddos, recon]):
    medie   = [np.mean(ds[k]) for k in chiavi]
    minimi  = [np.mean(ds[k]) - min(ds[k]) for k in chiavi]
    massimi = [max(ds[k]) - np.mean(ds[k]) for k in chiavi]
    offset  = (j - 0.5) * width

    bars = ax.bar(x + offset, medie, width,
                  label=ds["label"],
                  color=colori[ds["label"]],
                  alpha=0.8,
                  yerr=[minimi, massimi],
                  capsize=5,
                  error_kw=dict(elinewidth=1.2, ecolor="black"))

    # annotazione media su ogni barra
    for bar, media in zip(bars, medie):
        ax.text(bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max(massimi) * 0.02,
                f"{media:.0f}ms",
                ha="center", va="bottom", fontsize=8, fontweight="bold")

ax.set_yscale("log")
ax.set_xticks(x)
ax.set_xticklabels(fasi, fontsize=11)
ax.set_ylabel("Latenza (ms) — scala logaritmica", fontsize=11)
ax.set_title("Confronto latenze per fase — DDoS-PSHACK_FLOOD vs RECON-PORTSCAN",
             fontsize=14, fontweight="bold")
ax.legend(fontsize=10)
plt.tight_layout()
plt.show()


# --Radar chart profili temporali--
categorie = ["T0→T1\nrilevamento", "T1→T2\nclassificazione", "T2→T3\nrisposta"]
N = len(categorie)

# valori medi dei due attacchi
valori_ddos  = [np.mean(ddos[k])  for k in ["t1t0", "t2t1", "t3t2"]]
valori_recon = [np.mean(recon[k]) for k in ["t1t0", "t2t1", "t3t2"]]

# normalizza 0-1 rispetto al massimo tra i due per ogni fase
massimi = [max(valori_ddos[i], valori_recon[i]) for i in range(N)]
norm_ddos  = [v / m for v, m in zip(valori_ddos,  massimi)]
norm_recon = [v / m for v, m in zip(valori_recon, massimi)]

# chiude il poligono
norm_ddos  += norm_ddos[:1]
norm_recon += norm_recon[:1]

angoli = [n / float(N) * 2 * np.pi for n in range(N)]
angoli += angoli[:1]

fig, ax = plt.subplots(figsize=(7, 7),
                       subplot_kw=dict(polar=True))

ax.plot(angoli, norm_ddos, "o-", linewidth=2,
        color=colori["DDoS-PSHACK_FLOOD"], label="DDoS-PSHACK_FLOOD")
ax.fill(angoli, norm_ddos, alpha=0.25,
        color=colori["DDoS-PSHACK_FLOOD"])

ax.plot(angoli, norm_recon, "o-", linewidth=2,
        color=colori["RECON-PORTSCAN"], label="RECON-PORTSCAN")
ax.fill(angoli, norm_recon, alpha=0.25,
        color=colori["RECON-PORTSCAN"])

ax.set_xticks(angoli[:-1])
ax.set_xticklabels(categorie, fontsize=11)
ax.set_yticklabels([])  
ax.set_title("Profilo temporale comparativo — DDoS vs RECON-PORTSCAN",
             fontsize=13, fontweight="bold", pad=20)
ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1), fontsize=10)

# annotazioni con valori reali sugli assi
for angolo, vd, vr, cat in zip(angoli[:-1], valori_ddos, valori_recon, categorie):
    ax.annotate(f"DDoS: {vd:.0f}ms\nRECON: {vr:.0f}ms",
                xy=(angolo, 1.05),
                ha="center", va="center", fontsize=8,
                color="gray")

plt.tight_layout()
plt.show()