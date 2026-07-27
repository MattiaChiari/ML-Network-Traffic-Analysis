import threading
import subprocess
import time
import requests
import uuid
import json
import os
import socket

N8N_URL = "http://n8n:5678/webhook-test/portscan"
LOG_FILE = "/app/logs/recon_portscan_test.json"
VICTIM_IP = "portscan_victim"

features = {
    "Header_Length": 32.0, "Time_To_Live": 64.0, "Rate": 15174.761215629522, 
    "fin_flag_number": 0.4, "syn_flag_number": 0.0, "rst_flag_number": 0.0, 
    "psh_flag_number": 0.4, "ack_flag_number": 1.0, "ece_flag_number": 0.0, 
    "cwr_flag_number": 0.0, "ack_count": 10, "syn_count": 0, "fin_count": 4, 
    "rst_count": 0, "HTTP": 0.0, "HTTPS": 0.0, "DNS": 0.0, "Telnet": 0.0, 
    "SMTP": 0.0, "SSH": 0.0, "IRC": 0.0, "TCP": 1.0, "UDP": 0.0, "DHCP": 0.0, 
    "ARP": 0.0, "ICMP": 0.0, "IGMP": 0.0, "IPv": 1.0, "Tot sum": 13684.0, 
    "Min": 66.0, "Max": 3322.0, "AVG": 1368.4, "Std": 1681.3911700335134, "Tot size": 1368.4, 
    "IAT": 6.911754608154296e-05, "Number": 10.0
}

def write_t0_log(attack_id, t0):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    
    entry = {
        "attack_id": attack_id,
        "attacco": None,
        "T0": t0,
        "T1": None,
        "T2": None,
        "T3": None,
        "successo": False
    }

    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = []
    else:
        data = []
        
    data.append(entry)
    with open(LOG_FILE, "w") as f:
        json.dump(data, f, indent=4)
        

def nmap_scan(stop_event):
    print("Inizio scansione nmap in loop...", flush=True)
    while not stop_event.is_set():
        subprocess.run(
            ["nmap", "-sS", "-p-", "-T4", "--open", VICTIM_IP],
            capture_output=True   # silenzia l'output di nmap
        )
    
if __name__ == '__main__':
    attack_id = str(uuid.uuid4())
    stop_event = threading.Event()
    
    t = threading.Thread(target=nmap_scan, args=(stop_event,))
    t.start()
    
    t0 = time.time()  
    threading.Thread( 
        target=write_t0_log,
        args=(attack_id, t0),
        daemon=True
    ).start()
    
    host_ip = socket.gethostbyname(socket.gethostname())
    
    try:
        payload = {
            "attack_id": attack_id, 
            "features": features, 
            "attacker_ip": host_ip
        }
        response = requests.post(N8N_URL, json=payload)
        
        print(f"Status n8n: {response.status_code}")
    except Exception as e:
        print(f"Errore n8n: {e}")
        stop_event.set()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Arresto in corso")
        stop_event.set()
        t.join()
        


#Avvio --> docker-compose run --rm sender 
#Avvio con modifiche --> docker-compose run --rm --build sender