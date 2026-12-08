<div align="center">

# Intrusion Detection con Machine Learning e Risposta Automatica

**Un IDS a due stadi basato su LightGBM, servito come microservizi Docker, con una pipeline n8n che rileva, classifica e mitiga gli attacchi di rete end-to-end in ~1,4–2,2 secondi.**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-ML-9ACD32)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.6+-F7931E?logo=scikitlearn&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-API-000000?logo=flask)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![n8n](https://img.shields.io/badge/n8n-Automation-EA4B71?logo=n8n&logoColor=white)
![Dataset](https://img.shields.io/badge/Dataset-CICIoT2023-blueviolet)

*Progetto di tesi triennale — Laurea in Informatica, Università di Ferrara (2026)*

</div>

---

## In breve

| | |
|---|---|
| **Problema** | Rilevare il traffico di rete IoT malevolo, identificare *quale* dei 33 tipi di attacco sia e reagire in automatico, senza un umano nel ciclo. |
| **Approccio** | Pipeline ML gerarchica (LightGBM binario → multiclasse) addestrata su **CICIoT2023**, esposta come due API REST Flask e orchestrata da un workflow **n8n** che attiva la mitigazione (`iptables` / `ipset`) sulla macchina vittima. |
| **Classificazione** | Una classe benigna + 33 classi di attacco tra i più famosi attacchi moderni |
| **Risposta** | Validata su 2 scenari di attacco reali in Docker (DDoS PSH-ACK flood, port scan SYN con Nmap): **60/60 mitigazioni riuscite per ciascuno**, rilevamento + classificazione in **~0,25–0,32 s**, ciclo completo (attacco → mitigazione verificata) in **~1,4–2,2 s**. |

**Competenze dimostrate:** selezione e valutazione di modelli ML su dati sbilanciati · calibrazione delle probabilità · progettazione di API REST · containerizzazione e microservizi · automazione dei workflow · difesa di rete su Linux (`iptables`, `ipset`, `tc`) · simulazione di attacchi (Scapy, Nmap) · misure sperimentali e visualizzazione dei dati.

---

## Indice

- [Architettura e Struttura repository](#architettura)
- [Machine Learning](#machine-learning)
- [Pipeline di risposta automatica](#pipeline-di-risposta-automatica)
- [Risultati sperimentali](#risultati-sperimentali)
- [Struttura della repository](#struttura-della-repository)
- [Limiti e sviluppi futuri](#limiti-e-sviluppi-futuri)
- [Autore](#autore)

---

## Architettura

Tutti i componenti girano come container Docker su una rete condivisa (`ml_network`).

**Perché due stadi?** Il modello binario è un filtro leggero e molto affidabile: il traffico benigno si ferma lì e non arriva mai al modello a 33 classi, più pesante. Ogni stadio può essere riaddestrato, scalato e versionato in modo indipendente, e lo stadio binario restituisce una **probabilità calibrata**, quindi la soglia di allarme è una decisione di sicurezza esplicita e regolabile, non un valore di default nascosto nel modello.

Struttura repository
```
.
├── AiModels-Automation/        # Core dell'IDS (stack di produzione)
│   ├── BinaryModel/            # Stadio 1: script di training, API Flask, Dockerfile, modello
│   ├── MultiClass/             # Stadio 2: script di training, API Flask, Dockerfile, modello
│   ├── AutomationN8N.json      # Workflow n8n
│   └── docker-compose.yml
├── Study/
│   ├── Study.ipynb             # Esplorazione del dataset e analisi delle feature
│   └── index.ipynb             # Confronto dei modelli (7 famiglie)
├── tests/
│   ├── DDoS-PSHACK/            # Scenario flood: attaccante, vittima, log
│   ├── RECON-PORTSCAN/         # Scenario port scan: attaccante, vittima, log
│   └── AnalyzerComparison.ipynb# Analisi dei tempi e grafici
├── MediaChart/                 # Grafici dei risultati
```
---

## Machine Learning

### Dataset

[**CICIoT2023**](https://www.unb.ca/cic/datasets/iotdataset-2023.html) (Canadian Institute for Cybersecurity): feature dei flussi di rete catturate da una topologia IoT reale sotto **33 attacchi**, raggruppati in 7 famiglie (DDoS, DoS, Mirai, Recon, Spoofing, Web-based, Brute-force), più il traffico benigno.

**Preprocessing:** rimozione dei valori `inf`/`NaN` e delle righe duplicate; l'analisi esplorativa in [`Study/Study.ipynb`](Study/Study.ipynb) ha portato a eliminare feature rumorose o ridondanti (`Protocol Type`, `LLC`, `Variance`), passando da **40 a 36 feature**. La suddivisione train / validation / test è **80 / 10 / 10, stratificata**.

### Selezione del modello

Sette famiglie di modelli sono state confrontate sul problema completo a **34 classi** (benigno + 33 attacchi) in [`Study/index.ipynb`](Study/index.ipynb):

| Modello | Accuracy | F1 pesato | **F1 macro** |
|---|:-:|:-:|:-:|
| Logistic Regression | 0,70 | 0,66 | 0,44 |
| Random Forest | 0,76 | 0,74 | 0,63 |
| XGBoost | **0,77** | **0,76** | 0,64 |
| Rete neurale densa | 0,74 | 0,73 | 0,62 |
| RNN | 0,73 | 0,72 | 0,59 |
| LSTM | 0,75 | 0,73 | 0,61 |
| **LightGBM** ✅ | 0,76 | 0,75 | **0,65** |

**Scelte principali**

- **F1 macro come metrica principale.** Le classi sono fortemente sbilanciate (alcuni attacchi hanno più di 10.000 campioni di test, altri circa 100). Accuracy e F1 pesato sono dominati dalle grandi classi di flood; l'F1 macro dà lo stesso peso a ogni attacco, ed è quello che conta se bisogna intercettare attacchi rari come SQL injection o backdoor.
- **LightGBM** ha ottenuto l'F1 macro migliore, quindi è stato scelto per entrambi gli stadi.
- **Nessun ricampionamento.** SMOTE e undersampling sono stati provati e hanno **dato risultati peggiori** di LightGBM addestrato sulla distribuzione originale: i campioni sintetici delle classi minoritarie non generalizzavano.
- **Calibrazione delle probabilità** con `CalibratedClassifierCV` su un modello già addestrato e congelato (`FrozenEstimator`, scikit-learn ≥ 1.6): isotonica per il modello binario, sigmoide per quello multiclasse. Grazie alla calibrazione, i valori di confidenza inviati a n8n hanno un significato reale.
- **Bilanciamento Manuale** Aggiunto un bilanciamento manuale delle classi minoritarie. questo ha portato miglioramenti ma lievi.

### Risultati della pipeline finale

**Stadio 1 — Binario (benigno vs. malevolo)** · [`binary_train.py`](AiModels-Automation/BinaryModel/binary_train.py)

| ROC-AUC | Brier score | Accuracy | F1 macro |
|:-:|:-:|:-:|:-:|
| **0,9954** | **0,0094** | 0,99 | 0,89 |

Il traffico benigno è circa il 3% del test set, quindi l'accuracy da sola è fuorviante; i numeri significativi qui sono ROC-AUC e Brier score. In produzione la soglia di allarme è impostata a **P(malevolo) ≥ 0,35**.

**Stadio 2 — Multiclasse (33 tipi di attacco)** · [`multiClass_train.py`](AiModels-Automation/MultiClass/multiClass_train.py) ·

| Accuracy | F1 pesato | F1 macro |
|:-:|:-:|:-:|
| 0,77 | 0,76 | 0,66 |

- **Quasi perfetti (F1 ≥ 0,99):** la maggior parte dei flood DDoS (PSH-ACK, ICMP, RST-FIN, attacchi di frammentazione) e tutte le varianti Mirai.
- **Classi più difficili:** attacchi web (XSS, SQL injection, uploading attack) e varianti DoS vs. DDoS dello stesso flood (es. `DOS-SYN_FLOOD` vs `DDOS-SYN_FLOOD`), che a livello di flusso sono quasi identiche: la differenza sta nel *numero di sorgenti*, non nelle feature dei pacchetti.

> **Una nota sui risultati al "99% di accuracy".** Molti risultati pubblicati su CICIoT2023 riportano circa il 99% di accuracy, ma si riferiscono al caso **binario** o a quello **raggruppato in 8 classi**. Sul compito completo a 34 classi il problema è molto più difficile; questo progetto riporta metriche oneste per classe su quel caso, e raggiunge anch'esso circa il 99% dove il compito è binario (stadio 1).

---

## Pipeline di risposta automatica

Il workflow n8n ([`AutomationN8N.json`](AiModels-Automation/AutomationN8N.json)) implementa la logica decisionale e registra un timestamp a ogni passaggio:

```
Webhook ─► BinaryAPI ─► Set T1 ─► IF P(malevolo) ≥ 0,35 ─┬─► MultiAPI ─► Set T2 ─► Avvisa vittima ─► Risposta
                                                         └─► "Benigno" ─► Risposta
```

Sono stati costruiti due scenari di attacco come ambienti di test Docker isolati (attaccante + vittima):

| Scenario | Attacco (container attaccante) | Mitigazione (container vittima) |
|---|---|---|
| **DDoS-PSHACK_FLOOD** | Flood Scapy di pacchetti TCP PSH+ACK | Rate limiting con `iptables` (`limit 10/s, burst 20`) + scarto del traffico in eccesso |
| **RECON-PORTSCAN** | `nmap -sS -p- -T4` in loop | IP dell'attaccante aggiunto a una blacklist `ipset`, scartato da un'unica regola `iptables` |

La vittima misura il proprio traffico di base all'avvio, riceve l'allarme, applica la mitigazione e poi **verifica che abbia funzionato davvero**, controllando che il traffico in ingresso (byte/s o SYN/s, letti dai contatori di `iptables`) torni al livello di base.

**Modello dei tempi**

| Timestamp | Significato |
|---|---|
| **T0** | Inizio dell'attacco, feature inviate a n8n |
| **T1** | Verdetto del modello binario |
| **T2** | Tipo di attacco identificato |
| **T3** | Mitigazione applicata **e verificata** sulla vittima |

---

## Risultati sperimentali

60 esecuzioni per scenario, tutte completate con successo (**tasso di mitigazione del 100%**). Log grezzi in [`tests/*/logs/`](tests/), analisi in [`tests/AnalyzerComparison.ipynb`](tests/AnalyzerComparison.ipynb).

| Scenario | T0→T1 rilevamento | T1→T2 classificazione | T2→T3 mitigazione | **Totale (media)** | Totale (mediana) |
|---|:-:|:-:|:-:|:-:|:-:|
| DDoS-PSHACK_FLOOD | 145 ms | 110 ms | 1931 ms | **2186 ms** | 2242 ms |
| RECON-PORTSCAN | 186 ms | 132 ms | 1046 ms | **1364 ms** | 1310 ms |

**In sintesi:** la parte ML (rilevamento + classificazione) richiede **~250–320 ms**. La maggior parte del tempo totale è T2→T3, dominato dalla **finestra di verifica** (il traffico viene campionato a intervalli di 0,5–1 s finché non torna al livello di base), quindi è un limite superiore del tempo che la regola impiega ad agire.

<p align="center">
  <img src="MediaChart/barreImpilateComparison.jpeg.png" width="48%" alt="Tempo medio per fase"/>
  <img src="MediaChart/ECDFComparison.jpeg.png" width="48%" alt="ECDF del tempo di risposta totale"/>
</p>

<p align="center">
  <img src="MediaChart/TrafficTimeComparison.jpeg.png" width="90%" alt="Traffico prima e dopo la mitigazione"/>
  <br/><em>Traffico in ingresso attorno all'istante della mitigazione (T3): il port scan viene azzerato, il flood viene ridotto al rate limit configurato.</em>
</p>

Altri grafici (waterfall per singolo test, box plot, scatter, radar) sono in [`MediaChart/`](MediaChart/).

---

## Limiti e sviluppi futuri

- **Aumento della gerarchia.** Aggiungere altri livelli di classificazione, suddividendo il lavoro del modello multiclasse in ulteriori modelli. Aggiungere un classificatore iniziale che divide in grandi sottogruppi di attacco (cluster) e altri classificatori più specifici per ogni sottogruppo.
- **Le feature non vengono ancora estratte in tempo reale.** Negli scenari di test il container attaccante invia a n8n un vettore di feature rappresentativo di CICIoT2023 insieme al traffico d'attacco reale; la pipeline ML, la catena di risposta e la mitigazione sono reali, l'estrazione delle feature dai pacchetti live no. Prossimo passo: un flow meter (es. CICFlowMeter o uno sniffer Scapy/eBPF personalizzato) che alimenti direttamente le API.
- **Due mitigazioni implementate** su 33 attacchi rilevabili; il workflow può essere esteso con un playbook per ogni famiglia di attacchi.
- **Gli attacchi web e le varianti DoS/DDoS** restano le classi più deboli; possibili soluzioni sono feature su finestre temporali o su più flussi e modelli specializzati per famiglia.
- **Impostazioni di sicurezza da demo.** n8n usa credenziali di default e le API non hanno autenticazione: va bene per un ambiente di test locale, non per un deploy reale.

---

## Autore

**Mattia Chiari** — Studente di Laurea Magistrale in Ingegneria Informatica e dell'Automazione (percorso Cybersecurity), Università di Ferrara

[LinkedIn](https://www.linkedin.com/in/mattia-chiariello-43100a392/) · [GitHub](https://github.com/MattiaChiari)
