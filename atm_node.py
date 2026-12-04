import socket
import threading
import json
import time
import sys

HOST = '127.0.0.1'
PORTS = {1: 5001, 2: 5002, 3: 5003, 4: 5004}
NEXT_NODE = {1: 2, 2: 3, 3: 4, 4: 1}

# Memoria privata del singolo ATM: lista delle transazioni in attesa
coda_transazioni = []

def log(node_id, msg):
    """Stampa i log con orario e identificativo del nodo."""
    ora = time.strftime("%H:%M:%S")
    print(f"[{ora}] [ATM{node_id}] {msg}", flush=True)

def invia_token(node_id, next_id, saldo):
    """Invia il token con il saldo aggiornato al nodo successore nell'anello."""
    messaggio = json.dumps({"saldo": saldo}).encode('utf-8')
    while True:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((HOST, PORTS[next_id]))
                s.sendall(messaggio)
            log(node_id, f"INOLTRO TOKEN -> ATM{next_id} (Saldo: {saldo}€)")
            break
        except ConnectionRefusedError:
            # Se il nodo successivo non è ancora avviato, riprova dopo 2 secondi
            time.sleep(2)

def sezione_critica(node_id, saldo_attuale):
    """Esegue in modo atomico l'eventuale transazione in coda (solo con il token)."""
    if not coda_transazioni:
        return saldo_attuale

    tipo, importo = coda_transazioni.pop(0)
    log(node_id, "=== INIZIO TRANSAZIONE (Sezione Critica) ===")
    log(node_id, f"1. Lettura saldo corrente: {saldo_attuale}€")
    time.sleep(1.5)

    if tipo == 'D':
        saldo_attuale += importo
        log(node_id, f"2-3-4. Deposito di +{importo}€ approvato. Nuovo saldo: {saldo_attuale}€")
    elif tipo == 'P':
        if saldo_attuale >= importo:
            saldo_attuale -= importo
            log(node_id, f"2-3-4. Prelievo di -{importo}€ approvato. Nuovo saldo: {saldo_attuale}€")
        else:
            log(node_id, f"2-3-4. Prelievo di {importo}€ RIFIUTATO (fondi insufficienti). Saldo: {saldo_attuale}€")

    log(node_id, "5. Registrazione completata. === FINE TRANSAZIONE ===")
    return saldo_attuale

def ascolta_rete(node_id, ha_token_iniziale):
    """Riceve il token dal predecessore, entra in sezione critica e lo inoltra."""
    next_id = NEXT_NODE[node_id]
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORTS[node_id]))
        server.listen()
        log(node_id, f"Attivo su porta {PORTS[node_id]} (Successore: ATM{next_id})")

        # Se è ATM1 con --token, avvia la circolazione con saldo iniziale 1000€
        if ha_token_iniziale:
            time.sleep(3)
            log(node_id, "POSSIEDO IL TOKEN INIZIALE (Saldo: 1000€)")
            saldo = sezione_critica(node_id, 1000)
            invia_token(node_id, next_id, saldo)

        # Ciclo infinito di ricezione e inoltro del token
        while True:
            conn, _ = server.accept()
            with conn:
                dati = conn.recv(1024)
                if dati:
                    saldo = json.loads(dati.decode('utf-8'))["saldo"]
                    log(node_id, f"RICEVUTO TOKEN (Saldo ricevuto: {saldo}€)")
                    time.sleep(2.5)
                    saldo = sezione_critica(node_id, saldo)
                    invia_token(node_id, next_id, saldo)

# --- AVVIO DEL PROGRAMMA ---
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python atm_node.py <id_nodo: 1-4> [--token]")
        sys.exit(1)

    node_id = int(sys.argv[1])
    ha_token = "--token" in sys.argv

    # Thread in background: gestisce la rete e il passaggio del token
    threading.Thread(target=ascolta_rete, args=(node_id, ha_token), daemon=True).start()

    # Thread principale: legge i comandi da tastiera in qualsiasi momento
    print(f"Comandi ATM{node_id}: 'd 100' (Deposito) | 'p 200' (Prelievo) | Tasti rapidi: 1, 2, 5")
    try:
        while True:
            cmd = input().strip().lower().replace("'", "")
            if cmd == '1':
                coda_transazioni.append(('D', 100))
                log(node_id, "Accodato: Deposito 100€")
            elif cmd == '2':
                coda_transazioni.append(('P', 200))
                log(node_id, "Accodato: Prelievo 200€")
            elif cmd == '5':
                coda_transazioni.append(('P', 500))
                log(node_id, "Accodato: Prelievo 500€")
            elif len(cmd.split()) == 2 and cmd.split()[0] in ('d', 'p'):
                tipo, importo = cmd.split()[0].upper(), int(cmd.split()[1])
                if importo <= 0:
                    print("L'importo deve essere maggiore di zero.")
                    continue
                coda_transazioni.append((tipo, importo))
                log(node_id, f"Accodato: {'Deposito' if tipo == 'D' else 'Prelievo'} {importo}€")
            else:
                print("Comando non valido. Usa 'd 100', 'p 200' oppure 1, 2, 5.")
    except KeyboardInterrupt:
        print(f"\n[ATM{node_id}] Arresto in corso...")
