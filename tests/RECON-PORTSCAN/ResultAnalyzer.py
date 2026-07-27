import json
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

LOG_FILE = "logs/recon_portscan_test.json"
NOME_ATTACCO = "RECON-PORTSCAN"
COLORE = "#2ecc71"

with open(LOG_FILE, "r") as f:
    data = json.load(f)

successi = [t for t in data if t["successo"]]
n = len(successi)

# calcola delta in millisecondi
d_t1_t0 = [(t["T1"] - t["T0"]) * 1000 for t in successi]
d_t2_t1 = [(t["T2"] - t["T1"]) * 1000 for t in successi]
d_t3_t2 = [(t["T3"] - t["T2"]) * 1000 for t in successi]
d_totale = [(t["T3"] - t["T0"]) * 1000 for t in successi]

print(f"Test riusciti: {n}/{len(data)}")
print(f"T0→T1: media {np.mean(d_t1_t0):.1f}ms")
print(f"T1→T2: media {np.mean(d_t2_t1):.1f}ms")
print(f"T2→T3: media {np.mean(d_t3_t2):.1f}ms")
print(f"T0→T3: media {np.mean(d_totale):.1f}ms")

plt.style.use("seaborn-v0_8-whitegrid")

#Waterfall chart orizzontale
fig, ax = plt.subplots(figsize=(12, max(6, n // 6)))

test_idx = list(range(1, n + 1))
bar_h = 0.6

for i, (t1t0, t2t1, t3t2) in enumerate(zip(d_t1_t0, d_t2_t1, d_t3_t2)):
    ax.barh(i, t1t0, height=bar_h, color="#3498db", left=0)
    ax.barh(i, t2t1, height=bar_h, color="#e67e22", left=t1t0)
    ax.barh(i, t3t2, height=bar_h, color="#e74c3c", left=t1t0 + t2t1)

ax.set_yticks(range(n))
ax.set_yticklabels([f"Test {i+1}" for i in range(n)], fontsize=7)
ax.set_xlabel("Tempo (ms)", fontsize=11)
ax.set_title(f"Composizione del tempo totale per test — {NOME_ATTACCO}",
             fontsize=14, fontweight="bold")

patch1 = mpatches.Patch(color="#3498db", label="T0→T1 rilevamento binario")
patch2 = mpatches.Patch(color="#e67e22", label="T1→T2 classificazione attacco")
patch3 = mpatches.Patch(color="#e74c3c", label="T2→T3 risposta vittima")
ax.legend(handles=[patch1, patch2, patch3], fontsize=9, loc="lower right")

plt.tight_layout()
plt.show()

#Scatter consistenza nel tempo 
fig, ax = plt.subplots(figsize=(12, 5))

ax.scatter(range(1, n + 1), d_totale, color=COLORE,
           s=50, zorder=5, alpha=0.8, label="Tempo totale T0→T3")

media_tot = np.mean(d_totale)
ax.axhline(media_tot, color="red", linestyle="--", linewidth=1.5,
           label=f"Media: {media_tot:.0f}ms")

ax.fill_between(range(1, n + 1),
                min(d_totale), max(d_totale),
                alpha=0.1, color=COLORE, label="Range min-max")

ax.set_xlabel("Numero test", fontsize=11)
ax.set_ylabel("Tempo totale T0→T3 (ms)", fontsize=11)
ax.set_title(f"Tempo totale per test — {NOME_ATTACCO}",
             fontsize=14, fontweight="bold")
ax.legend(fontsize=9,loc="upper right")
ax.annotate(f"Max: {max(d_totale):.0f}ms",
            xy=(d_totale.index(max(d_totale)) + 1, max(d_totale)),
            xytext=(d_totale.index(max(d_totale)) + 3, max(d_totale) * 0.95),
            arrowprops=dict(arrowstyle="->", color="black"),
            fontsize=9)

plt.tight_layout()
plt.show()