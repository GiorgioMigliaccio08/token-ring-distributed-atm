import socket      # Per lo scambio di messaggi tramite socket TCP tra i nodi dell'anello
import threading   # Per gestire in parallelo l'ascolto della rete e l'input da tastiera
import json        # Per serializzare/deserializzare il token in formato JSON
import time        # Per i ritardi dimostrativi e la formattazione dei timestamp nei log
import sys         # Per leggere gli argomenti da riga di comando (ID nodo e --token)

# Configurazione di rete e topologia logica ad anello unidirezionale
HOST = '127.0.0.1'
PORTS = {1: 5001, 2: 5002, 3: 5003, 4: 5004}
NEXT_NODE = {1: 2, 2: 3, 3: 4, 4: 1}  # ATM1 -> ATM2 -> ATM3 -> ATM4 -> ATM1

# Coda locale privata del singolo ATM: contiene le transazioni in attesa di eseguire in mutua esclusione
coda_transazioni = []


def log(node_id, msg):
    """Stampa i log a schermo con orario e identificativo del nodo."""
    ora = time.strftime("%H:%M:%S")
    print(f"[{ora}] [ATM{node_id}] {msg}", flush=True)


# ==============================================================================
# 1. SCAMBIO DI MESSAGGI (Inoltro del Token su Socket TCP)
# ==============================================================================
def invia_token(node_id, next_id, saldo):
    """
    Serializza il token (contenente lo stato condiviso 'saldo') in formato JSON
    e lo trasmette al nodo successore nell'anello tramite una connessione socket TCP.
    """
    # Incapsulamento dello stato nel messaggio JSON codificato in byte UTF-8
    messaggio = json.dumps({"saldo": saldo}).encode('utf-8')

    # Ciclo di ritentativo: gestisce l'avvio asincrono dei processi finché il successore non è in ascolto
    while True:
        try:
            # Apertura di un socket TCP client verso la porta del nodo successore
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((HOST, PORTS[next_id]))
                s.sendall(messaggio)  # Invio completo del payload del token
            log(node_id, f"INOLTRO TOKEN -> ATM{next_id} (Saldo: {saldo}€)")
            break
        except ConnectionRefusedError:
            # Il successore non ha ancora aperto il socket server: attende 2 secondi e riprova
            time.sleep(2)


# ==============================================================================
# 2. LOGICA DELLA SEZIONE CRITICA (Mutua Esclusione sulle Transazioni)
# ==============================================================================
def sezione_critica(node_id, saldo_attuale):
    """
    Esegue in modo atomico una singola transazione pendente dalla coda locale.
    Questa funzione viene invocata ESCLUSIVAMENTE dal nodo che in quel momento
    possiede il token, garantendo la mutua esclusione senza memoria condivisa.
    """
    # Se il nodo non ha richieste locali in attesa, non modifica lo stato del token
    if not coda_transazioni:
        return saldo_attuale

    # Estrazione FIFO (First-In, First-Out) della prima transazione accodata
    tipo, importo = coda_transazioni.pop(0)
    log(node_id, "=== INIZIO TRANSAZIONE (Sezione Critica) ===")
    log(node_id, f"1. Lettura saldo corrente dal token: {saldo_attuale}€")

    # Simula il tempo di elaborazione atomica dell'operazione bancaria
    time.sleep(1.5)

    if tipo == 'D':
        # Deposito: incrementa lo stato del conto trasportato dal token
        saldo_attuale += importo
        log(node_id, f"2-3-4. Deposito di +{importo}€ approvato. Nuovo saldo: {saldo_attuale}€")
    elif tipo == 'P':
        # Prelievo: controlla la disponibilità dei fondi per evitare saldi negativi
        if saldo_attuale >= importo:
            saldo_attuale -= importo
            log(node_id, f"2-3-4. Prelievo di -{importo}€ approvato. Nuovo saldo: {saldo_attuale}€")
        else:
            # Operazione rifiutata: il saldo resta invariato
            log(node_id, f"2-3-4. Prelievo di {importo}€ RIFIUTATO (fondi insufficienti). Saldo: {saldo_attuale}€")

    log(node_id, "5. Aggiornamento completato. === FINE TRANSAZIONE ===")
    return saldo_attuale


# ==============================================================================
# 3. GESTIONE DEL TOKEN (Inizializzazione, Ricezione e Circolazione nell'Anello)
# ==============================================================================
def ascolta_rete(node_id, ha_token_iniziale):
    """
    Thread di background dedicato al ciclo di vita del token:
    - Inizializza il token se avviato con '--token' (ATM1)
    - Resta in ascolto su socket TCP per ricevere il token dal predecessore
    - Entra nella sezione critica e inoltra il token aggiornato al successore
    """
    next_id = NEXT_NODE[node_id]

    # Configurazione del socket TCP server del nodo
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, PORTS[node_id]))
        server.listen()
        log(node_id, f"Attivo su porta {PORTS[node_id]} (Successore: ATM{next_id})")

        # Generazione del token iniziale (solo sul nodo designato con --token)
        if ha_token_iniziale:
            time.sleep(3)  # Attende che gli altri nodi dell'anello siano pronti
            log(node_id, "POSSIEDO IL TOKEN INIZIALE (Saldo: 1000€)")
            saldo = sezione_critica(node_id, 1000)
            invia_token(node_id, next_id, saldo)

        # Ciclo continuo di ricezione, elaborazione e passaggio del token
        while True:
            conn, _ = server.accept()  # Attesa bloccante del token dal nodo predecessore
            with conn:
                dati = conn.recv(1024)
                if dati:
                    # Estrazione dello stato aggiornato dal payload JSON del token
                    saldo = json.loads(dati.decode('utf-8'))["saldo"]
                    log(node_id, f"RICEVUTO TOKEN (Saldo ricevuto: {saldo}€)")

                    # Ritardo di transito per rendere osservabile la circolazione nei log
                    time.sleep(2.5)

                    # Accesso esclusivo alla risorsa condivisa (sezione critica)
                    saldo = sezione_critica(node_id, saldo)

                    # Cessione del token e del relativo privilegio di accesso al nodo successivo
                    invia_token(node_id, next_id, saldo)


# ==============================================================================
# AVVIO DEL PROCESSO E INTERFACCIA UTENTE ASINCRONA
# ==============================================================================
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: py atm_node.py <id_nodo: 1-4> [--token]")
        sys.exit(1)

    node_id = int(sys.argv[1])
    ha_token = "--token" in sys.argv

    # Avvio del thread demone per la gestione del token e dello scambio messaggi TCP
    threading.Thread(target=ascolta_rete, args=(node_id, ha_token), daemon=True).start()

    # Thread principale: accoda richieste utente in modo asincrono rispetto al passaggio del token
    print(f"Comandi ATM{node_id}: 'd 100' (Deposito) | 'p 200' (Prelievo) | Tasti rapidi: 1, 2, 5")
    try:
        while True:
            try:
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
            except ValueError:
                print("Importo non valido. Usa numeri interi o i tasti rapidi 1, 2, 5.")
    except KeyboardInterrupt:
        print(f"\n[ATM{node_id}] Arresto in corso...")
