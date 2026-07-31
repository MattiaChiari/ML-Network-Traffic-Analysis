import time
import threading
import psutil
import subprocess
import json
import os
from flask import Flask, jsonify, request
from collections import deque

app = Flask(__name__)
baseline_syn_rate = 0
LOG_FILE = "/app/logs/recon_portscan_test.json"
MAX_WAIT_SECONDS = 60
mitigation_active = False
traffic_log = []
is_collecting = False
TRAFFIC_LOG_FILE = "/app/logs/recon_traffic_samples.json"
pre_buffer = deque(maxlen=5)

def measure_baseline():
    global baseline_syn_rate
    rates = []
    for _ in range(3):
        rate = get_syn_rate()
        rates.append(rate)
    baseline_syn_rate = sum(rates) / len(rates)
    print(f"Baseline SYN rate: {baseline_syn_rate:.2f} pkt/s\n", flush=True)

#Aggiunge una regola fantasma che conta i pacchetti SYN in ingresso
def setup_syn_counter():
    #rimuove se esiste gia
    subprocess.run([
        "iptables", "-D", "INPUT",
        "-p", "tcp", "--syn",
        "-j", "ACCEPT"
    ], capture_output=True)
    
    subprocess.run([
        "iptables", "-I", "INPUT", "1",
        "-p", "tcp", "--syn",
        "-j", "ACCEPT"
    ], capture_output=True)
    
def get_syn_count():
    position=0
    if mitigation_active:
        position = "2"
    else:
        position = "1"
        
    #legge tutti i pkt ricevuti dalla regola 1 se mitigation_active è false o 2 se è true
    result = subprocess.run(
        ["iptables", "-L", "INPUT", "-n", "-v", "-x", "--line-numbers"],
        capture_output=True, text=True
    )
    for line in result.stdout.splitlines():
        parts = line.split()
        if parts and parts[0] == position:
            try:
                return int(parts[1])
            except:
                return 0
    return 0

def get_syn_rate():
    count1 = get_syn_count()
    time.sleep(1)
    count2 = get_syn_count()
    return count2 - count1
    
#Per la visualizzazione del traffico in tmepo reale
def traffic_monitor():
    while True:
        rate = get_syn_rate()
        pre_buffer.append(round(rate))      
        if is_collecting:                   
            traffic_log.append(round(rate))
        print(f"Pacchetti SYN in ingresso: {rate}", flush=True)

def mitigate(data,alert_time):
    global mitigation_active
    global is_collecting
    attacker_ip = data.get("attacker_ip")

    if not attacker_ip:
        print("ERRORE: nessun IP attaccante ricevuto", flush=True)
        return 0

    # crea ipset blacklist se non esiste già
    subprocess.run(["ipset", "create", "blacklist", "hash:ip"], capture_output=True)
    
    # aggiunge IP alla blacklist
    result = subprocess.run(
        ["ipset", "add", "blacklist", attacker_ip],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"Nota ipset: {result.stderr.strip()}", flush=True)
        
    # inserisce regola DROP in posizione 1
    subprocess.run([
        "iptables", "-I", "INPUT", "1",
        "-m", "set", "--match-set", "blacklist", "src",
        "-j", "DROP"
    ], capture_output=True)
    mitigation_active = True       
    
    # verifica regole attive
    result = subprocess.run(
        ["iptables", "-L", "INPUT", "-n", "-v", "--line-numbers"],
        capture_output=True, text=True
    )
    print(f"Regole attive:\n{result.stdout}", flush=True)
    
    start_wait = time.time()
    while True:
        syn_rate = get_syn_rate()
        
        if syn_rate <= baseline_syn_rate:
            t3 = time.time()
            print(f"Quarantena confermata attiva — T3: {t3}", flush=True)
            #saveOnLog(data, t3)
            break
        
        if time.time() - start_wait > MAX_WAIT_SECONDS:
            print("TIMEOUT mitigazione", flush=True)
            break
    
    is_collecting = False

    t3_ms = (t3 - alert_time) * 1000

    for _ in range(5):
        rate = get_syn_rate()
        traffic_log.append(round(rate))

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
        "t3_index": 5,
        "t3_ms": round(t3_ms),
        "samples": traffic_log
    })

    with open(TRAFFIC_LOG_FILE, "w") as f:
        json.dump(all_entries, f, indent=2)
    print("Traffic samples salvati", flush=True)

        

def saveOnLog(data, t3):
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            try:
                logs = json.load(f)
            except json.JSONDecodeError:
                logs = []

        for entry in logs:
            if entry.get("attack_id") == data.get("attack_id"):
                entry["attacco"] = data.get("attack_name")
                entry["T1"] = float(data.get("T1", 0))
                entry["T2"] = float(data.get("T2", 0))
                entry["T3"] = t3
                entry["successo"] = True
                break

        with open(LOG_FILE, "w") as f:
            json.dump(logs, f, indent=4)
            print("Log aggiornato con successo", flush=True)
    else:
        print("ATTENZIONE: File di log non trovato", flush=True)

@app.route('/status', methods=['GET'])
def status():
    return jsonify({"status": "ok", "baseline_rate": baseline_syn_rate})

@app.route('/alert', methods=['POST'])
def alert():
    global is_collecting, traffic_log
    data = request.get_json()
    traffic_log = list(pre_buffer)   
    is_collecting = True             
    alert_time = time.time()         
    print(f"Alert ricevuto — attack_id: {data.get('attack_id')} da IP: {data.get('attacker_ip')}", flush=True)
    threading.Thread(target=mitigate, args=(data, alert_time), daemon=True).start()  
    return jsonify({"status": "Alert ricevuto, quarantena in corso"})

if __name__ == '__main__':
    setup_syn_counter()
    measure_baseline()
    
    monitor_thread = threading.Thread(target=traffic_monitor, daemon=True)
    monitor_thread.start()
    
    app.run(host='0.0.0.0', port=5050)
    
    
    
#Avvio --> docker-compose up victim
#Avvio  con modifiche --> docker-compose up --build victim