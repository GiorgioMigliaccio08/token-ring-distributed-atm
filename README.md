# Sistema Bancario Distribuito con Algoritmo Token Ring

**Corso:** LM32 — Laurea Magistrale in Ingegneria Informatica e dell'Intelligenza Artificiale Applicata 
**Studente:** Giorgio Migliaccio 
**Matricola:** 0322600119 

---

## 1. Descrizione del Progetto
Questo repository contiene l'implementazione di un sistema bancario distribuito simulato tramite **4 terminali ATM** (`ATM1`, `ATM2`, `ATM3`, `ATM4`) comunicanti su rete locale (`localhost`) attraverso socket TCP.

Per garantire la **mutua esclusione** nell'accesso e nell'aggiornamento del saldo condiviso in assenza di memoria comune o database centralizzati, il sistema adotta l'**algoritmo Token Ring** su una topologia logica ad anello unidirezionale:

```text
ATM1 (5001) ──▶ ATM2 (5002) ──▶ ATM3 (5003) ──▶ ATM4 (5004)
     ▲                                               │
     └───────────────────────────────────────────────┘
```

### Caratteristiche principali
* **Stato nel Token:** Il saldo corrente del conto (inizializzato a `1000€`) non risiede su un file o variabile globale condivisa, ma viaggia serializzato in formato JSON (`{"saldo": 1000}`) all'interno del messaggio del token.
* **Mutua Esclusione Garantita:** Solo il nodo che detiene fisicamente il token può entrare nella sezione critica, eseguire una transazione in coda (deposito o prelievo) e aggiornare il saldo prima di inoltrare il token al nodo successore.
* **Concorrenza Locale:** Ogni processo utilizza due thread: un thread demone in background (`ascolta_rete`) dedicato alla ricezione e all'inoltro del token su socket TCP, e il thread principale dedicato alla lettura asincrona dei comandi da tastiera.

---

## 2. Requisiti di Sistema
* **Python 3.x** (sviluppato e testato su Python 3.13.1 su Windows 10)
* **Nessuna libreria esterna richiesta:** vengono utilizzati esclusivamente moduli della libreria standard di Python (`socket`, `threading`, `json`, `time`, `sys`).

---

## 3. Istruzioni per l'Esecuzione

1. Scaricare il file `atm_node.py` (o clonare questo repository) e aprire **4 finestre del terminale** nella cartella del progetto.
2. Avviare i nodi seguendo l'ordine consigliato (prima i nodi in ascolto, per ultimo `ATM1` con il flag `--token` per avviare la circolazione):

   * **Terminale 2 (ATM2 - Porta 5002):**
     ```bash
     py atm_node.py 2
     ```
   * **Terminale 3 (ATM3 - Porta 5003):**
     ```bash
     py atm_node.py 3
     ```
   * **Terminale 4 (ATM4 - Porta 5004):**
     ```bash
     py atm_node.py 4
     ```
   * **Terminale 1 (ATM1 - Porta 5001, possessore del token iniziale):**
     ```bash
     py atm_node.py 1 --token
     ```

### Comandi Disponibili a Runtime
In qualsiasi momento è possibile accodare una transazione su qualunque ATM digitando:
* **`d <importo>`** — Accoda un deposito (es. `d 100`)
* **`p <importo>`** — Accoda un prelievo (es. `p 200`)
* **Comandi da tastiera rapidi:**
  * **`1`** → Deposito di `100€`
  * **`2`** → Prelievo di `200€`
  * **`5`** → Prelievo di `500€`
* **`Ctrl + C`** — Arresta in modo pulito il singolo nodo.

---

## 4. Video Dimostrativo
Il video della simulazione completa su 4 terminali affiancati è disponibile in questo repository nel file:
* ** https://drive.google.com/file/d/1bKyeftzkSLrIMgkFb4uRBVjMukYRLMhP/view?usp=sharing ** *

Nel video vengono mostrati in sequenza:
1. **Circolazione a vuoto:** Avvio dei 4 nodi e giro completo del token (`ATM1 → ATM2 → ATM3 → ATM4 → ATM1`) con saldo invariato a `1000€`.
2. **Transazioni concorrenti in mutua esclusione:** Accodamento ed esecuzione sequenziale su tre nodi distinti (`ATM2`: prelievo `200€`, `ATM3`: deposito `100€`, `ATM4`: prelievo `500€`), portando il saldo finale a `400€`.
3. **Gestione fondi insufficienti:** Richiesta di un prelievo di `500€` con saldo pari a `400€`, rifiutato automaticamente dal sistema mantenendo integro il saldo.
