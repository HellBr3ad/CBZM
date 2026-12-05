# CBZM Lab 3 — API blockchaina

## Uruchomienie na Windows

W katalogu `lab3`, w PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:BLOCKCHAIN_API_KEY = 'cbzm-local-demo'
.\.venv\Scripts\python.exe node.py -p 5000
```

Wymagany jest Python 3.10 lub nowszy. Klucz w przykładzie jest wyłącznie
wartością demonstracyjną. Po zmianie klucza należy zmienić też `apiKey`
w środowisku Postmana. Bez zmiennej systemowej opcjonalna ochrona /mine
jest wyłączona, a dwa testy klucza wymagają trybu z włączoną ochroną.
Serwer pracuje na `127.0.0.1:5000`; dane są przechowywane w pamięci.

## Kolekcja Postmana

1. Zaimportować `Blockchain-Lab.postman_collection.json` i
   `Blockchain-local.postman_environment.json`. Wybrać środowisko
   **Blockchain local** z adresem `http://127.0.0.1:5000`.
2. Uruchomić całą kolekcję w **Collection Runner**, od pierwszego żądania,
   z pięcioma iteracjami. Przed pierwszym przebiegiem zrestartować węzeł,
   aby początkowa długość wynosiła 1.
3. Zapisać wyniki oraz zrzuty widoku **Test Results** i podsumowania Runner.
   Po kolejnych iteracjach na świeżym węźle długość powinna wynosić
   odpowiednio 5, 9, 13, 17 i 21.

Każda iteracja zdobywa po jednej jednostce z trzech nagród coinbase,
wysyła trzy przelewy po jednej jednostce, sprawdza pulę, wydobywa blok,
porównuje odwołania w łańcuchu i sprawdza odpowiedzi błędów.

## Testy Flask i porównanie walidacji

W drugim terminalu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest -v test_node
```

Testy korzystają z odrębnych instancji Flask i nie wymagają uruchomionego serwera.
Wypisują porównanie kodów przed i po walidacji oraz skróty z pięciu przebiegów.

## Punkty końcowe

| Metoda | Ścieżka | Wynik |
| --- | --- | --- |
| GET | /chain | Łańcuch i jego długość |
| POST | /transactions/new | Numer przyszłego bloku albo błąd 400 |
| POST | /mine | Wydobyty blok i skrót albo błąd 401 |
| GET | /transactions/pending | Pula i liczba oczekujących transakcji |
| GET | /block/<index> | Wybrany blok i skrót albo błąd 404 |

