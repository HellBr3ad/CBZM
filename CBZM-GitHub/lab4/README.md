# CBZM Lab 4 — konsensus

Wymagany Python 3.10+ oraz pakiety z requirements.txt.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

W trzech terminalach pracujących w katalogu `lab4` uruchomić po jednym procesie:

```powershell
.\.venv\Scripts\python.exe node.py -p 5000
.\.venv\Scripts\python.exe node.py -p 5001
.\.venv\Scripts\python.exe node.py -p 5002
```

## Wykonanie ćwiczenia

- Zaimportować kolekcję i środowisko Lab 4 w Postmanie. Uruchomić jedną iterację całej
  kolekcji na świeżych węzłach. Zarejestruje sąsiadów, przygotuje wspólną historię,
  utworzy fork, uruchomi konsensus i sprawdzi pule.
- Alternatywnie uruchomić `.\.venv\Scripts\python.exe -X utf8 experiments.py` na trzech
  świeżych węzłach. Plik `wyniki-lab4.json` zawiera odpowiedzi przed i po,
  pule oczekujące i czasy zapytań /nodes/resolve.
- Przed użyciem drugiej metody zrestartować wszystkie trzy węzły.
- Wykonać lokalne testy walidatora poleceniem
  `.\.venv\Scripts\python.exe -X utf8 -m unittest -v test_consensus`.
- Do raportu dołączyć zrzuty odpowiedzi /chain i /transactions/pending oraz
  wyniki lokalnych testów walidacji.

Węzły nasłuchują na `127.0.0.1` i dopuszczają tylko adresy sąsiadów z tej samej maszyny.
Jeśli włączono ochronę /mine, ustawić `apiKey` w środowisku Postmana
lub podać `--key` przy uruchomieniu `experiments.py`.

