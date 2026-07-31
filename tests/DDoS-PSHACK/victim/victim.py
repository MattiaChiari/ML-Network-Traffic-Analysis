import time
import threading
import psutil
import subprocess
import json
import os
from flask import Flask, jsonify, request
from collections import deque

app = Flask(__name__)
baseline_rate = 0
TRAFFIC_THRESHOLD = 500
MAX_WAIT_SECONDS = 30  # tempo massimo di attesa prima di considerare la mitigazione fallita
LOG_FILE = "/app/logs/ddos_pshack_test.json"
iptables_active = False
traffic_log = [] 
is_collecting = False
SAMPLES_AFTER_T3 = 10
TRAFFIC_LOG_FILE = "/app/logs/ddos_traffic_samples.json"
pre_buffer = deque(maxlen=5) #mantiene gli ultimi 5 campioni di traffico di rete(per grafico)

#calcolo la media dei dati ricevuti in fase si "riposo" del container facendo la media tra due valori, uno due secondi dopo l'altro
def measure_baseline():
    global baseline_rate
    bytes_start = psutil.net_io_counters().bytes_recv
    time.sleep(2)
    bytes_end = psutil.net_io_counters().bytes_recv
    baseline_rate = (bytes_end - bytes_start) / 2
    print(f"Baseline: {baseline_rate} byte\n")
    
#Per la visualizzazione del traffico in tmepo reale
def traffic_monitor():
    while True:
        rate = get_current_rate()
        pre_buffer.append(round(rate)) 
        if is_collecting:                                    
            traffic_log.append(round(rate)) 
        print(f"Traffico in ingresso: {rate} byte", flush=True)

def get_current_rate():
    if not iptables_active:
        bytes_start = psutil.net_io_counters().bytes_recv
        time.sleep(0.5)             
        bytes_end = psutil.net_io_counters().bytes_recv
        return bytes_end - bytes_start
    else:
        bytes_start = get_iptables_accepted_bytes()
        time.sleep(0.5)
        bytes_end = get_iptables_accepted_bytes()
        return bytes_end - bytes_start

def get_iptables_accepted_bytes():
    result = subprocess.run(                                                #legge i byte accettati dalla regola del ratelimit
        ["iptables", "-L", "INPUT", "-n", "-v", "--line-numbers"],
        capture_output=True, text=True
    )
    for line in result.stdout.splitlines():
        if "limit" in line and "ACCEPT" in line:
            parts = line.split()
            try:
                return int(parts[2])
            except:
                return 0
    return 0

#Funzione per la mitigaizone del traffico
def mitigate(data,alert_time):
    global is_collecting
    
    subprocess.run([                                                        #Accetta massimo 10 pkt al secondo....
        "iptables", "-I", "INPUT", "1",
        "-m", "limit", "--limit", "10/sec", "--limit-burst", "20",
        "-j", "ACCEPT"
    ], capture_output=True)
    
    subprocess.run([                                                        #...Il resto li elimina
        "iptables", "-I", "INPUT","2", "-j", "DROP"
    ], capture_output=True)
    
    result = subprocess.run(
    ["iptables", "-L", "INPUT", "-n", "--line-numbers"],
    capture_output=True, text=True
    )
    print(f"Regole attive:\n{result.stdout}", flush=True)

    err_result = subprocess.run(
        ["iptables", "-I", "INPUT", "1", "-m", "limit", "--limit", "10/sec", "--limit-burst", "20", "-j", "ACCEPT"],
        capture_output=True, text=True
    )
    print(f"Errore iptables: {err_result.stderr}", flush=True)
    global iptables_active
    iptables_active = True
    
    start_wait = time.time()
    while True:
        rate = get_current_rate()
        if rate <= baseline_rate + TRAFFIC_THRESHOLD:      
            t3 = time.time()              
            print(f"Rate Limit applicato, t3= {t3}", flush=True)
            break
        
        if time.time() - start_wait > MAX_WAIT_SECONDS:
            print("Timeout, mitigazione non avvenuta con successo", flush=True)
            return
        time.sleep(1)
    
    is_collecting = False
    
    t3_ms = (t3 - alert_time) * 1000
    is_collecting = False    # ferma il monitor

    t3_ms = (t3 - alert_time) * 1000

    # 5 campioni post-mitigazione
    for _ in range(5):
        time.sleep(0.5)
        rate = get_current_rate()
        traffic_log.append(round(rate))

    # salvataggio
    if os.path.exists(TRAFFIC_LOG_FILE):
        with open(TRAFFIC_LOG_FILE, "r") as f:
            try:
                all_entries = json.load(f)
            except json.JSONDecodeError:
                all_entries = []
    else:
        all_entries = []

    all_entries.append({
        "attack_id": data.get("attack_id"),
        "t3_index": 5,        # i primi 5 sono pre-attacco, dal 6° inizia la mitigazione
        "t3_ms": round(t3_ms),
        "samples": traffic_log
    })

    with open(TRAFFIC_LOG_FILE, "w") as f:
        json.dump(all_entries, f, indent=2)
    print("Traffic samples salvati", flush=True)
    
    #saveOnLog(data, t3)
    
#Funzione salvataggio su log
def saveOnLog(data,t3):
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            try:
                logs = json.load(f)
            except json.JSONDecodeError:
                logs = []

        for entry in logs:
            if entry.get("attack_id") == data.get("attack_id"):
                entry["T1"] = float(data.get("T1", 0))
                entry["T2"] = float(data.get("T2", 0))
                entry["T3"] = t3
                entry["successo"] = True
                break
        
        with open(LOG_FILE, "w") as f:
            json.dump(logs, f, indent=4)
            print(f"Log aggiornato con successo", flush=True)
    else:
        print("ATTENZIONE: File di log non trovato", flush=True)
    
    
@app.route('/status', methods=['GET'])
def status():
    return jsonify({"status": "ok", "baseline_rate": baseline_rate})

@app.route('/alert', methods=['POST'])
def alert():
    global is_collecting, traffic_log
    data = request.get_json()
    traffic_log = list(pre_buffer)
    is_collecting = True
    alert_time = time.time()
    print(f"Alert ricevuto per attacco: {data.get('attack_id')}", flush=True)
    threading.Thread(target=mitigate, args=(data,alert_time), daemon=True).start()
    return jsonify({"status": "Alert ricevuto, mitigazione in corso"})

if __name__ == '__main__':
    measure_baseline()
    
    monitor_thread = threading.Thread(target=traffic_monitor, daemon=True)
    monitor_thread.start()
    
    app.run(host='0.0.0.0', port=5050)
    
    
    
#Avvio --> docker-compose up victim
#Avvio  con modifiche --> docker-compose up --build victim