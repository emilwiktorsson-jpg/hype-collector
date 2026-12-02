# Återskapad period – hype-collector

Skapad 2026-12-02 11:11 UTC. Dagar: 2026-09-08 – 2026-12-01 (60 handelsdagar), 684 aktier.
Uppmärksamhetsvillkoret (Reddit) går inte att återskapa. "4 av 4" = likviditet, förhandel +2..15 %, förhandelsvolym, trend.
Netto = efter 0,25 % per sida. A = dagsdata, stopp först (som paper_log.py). B = 5-minutersbana i tidsordning.

## Facit: återskapat mot riktigt loggat (6–23 okt)

- Rader med båda värdena: 2526
- Förhandelsrörelse: korrelation 0.99, medianavvikelse 0.15 procentenheter
- Villkoret +2..15 % stämmer i 98 % av raderna
- Förhandelsvolym Yahoo / Nasdaq: median 0.00, andel rader där Yahoo visar noll: 100 %

## Facitperiod 6–23 okt (34 dagar)

| Grupp | Mått | Antal | Snitt | Median | Andel plus |
|---|---|---|---|---|---|
| Alla likvida | öppning→stängning, ingen kostnad | 19791 | -0.18 % | -0.21 % | 45 % |
| Alla likvida | regel A netto | 19791 | -0.72 % | -0.76 % | 35 % |
| Alla likvida | regel B netto | 19791 | -0.66 % | -0.71 % | 36 % |
| Likvida, varit hype-kandidat | öppning→stängning, ingen kostnad | 18801 | -0.19 % | -0.23 % | 44 % |
| Likvida, varit hype-kandidat | regel A netto | 18801 | -0.73 % | -0.78 % | 35 % |
| Likvida, varit hype-kandidat | regel B netto | 18801 | -0.66 % | -0.72 % | 36 % |
| Likvida, aldrig hype (jämförelse) | öppning→stängning, ingen kostnad | 990 | -0.01 % | -0.04 % | 48 % |
| Likvida, aldrig hype (jämförelse) | regel A netto | 990 | -0.52 % | -0.54 % | 32 % |
| Likvida, aldrig hype (jämförelse) | regel B netto | 990 | -0.52 % | -0.54 % | 32 % |
| 4 av 4 villkor | öppning→stängning, ingen kostnad | 0 | – | – | – |
| 4 av 4 villkor | regel A netto | 0 | – | – | – |
| 4 av 4 villkor | regel B netto | 0 | – | – | – |
| 4 av 4, varit hype-kandidat | öppning→stängning, ingen kostnad | 0 | – | – | – |
| 4 av 4, varit hype-kandidat | regel A netto | 0 | – | – | – |
| 4 av 4, varit hype-kandidat | regel B netto | 0 | – | – | – |
| 3 av 4 villkor | öppning→stängning, ingen kostnad | 527 | +0.11 % | -0.30 % | 46 % |
| 3 av 4 villkor | regel A netto | 527 | -0.86 % | -1.14 % | 39 % |
| 3 av 4 villkor | regel B netto | 527 | -0.65 % | -0.92 % | 42 % |
| Likvid + förhandel +2..15 % (utan volym/trend) | öppning→stängning, ingen kostnad | 1713 | -0.33 % | -0.46 % | 44 % |
| Likvid + förhandel +2..15 % (utan volym/trend) | regel A netto | 1713 | -0.91 % | -1.23 % | 37 % |
| Likvid + förhandel +2..15 % (utan volym/trend) | regel B netto | 1713 | -0.77 % | -0.99 % | 40 % |
| Likvid, förhandel +2..5 % | öppning→stängning, ingen kostnad | 1466 | -0.25 % | -0.44 % | 44 % |
| Likvid, förhandel +2..5 % | regel A netto | 1466 | -0.84 % | -1.05 % | 38 % |
| Likvid, förhandel +2..5 % | regel B netto | 1466 | -0.72 % | -0.92 % | 40 % |
| Likvid, förhandel +5..15 % | öppning→stängning, ingen kostnad | 247 | -0.77 % | -0.85 % | 44 % |
| Likvid, förhandel +5..15 % | regel A netto | 247 | -1.31 % | -3.50 % | 34 % |
| Likvid, förhandel +5..15 % | regel B netto | 247 | -1.04 % | -3.50 % | 39 % |
| Likvid, förhandel över +15 % | öppning→stängning, ingen kostnad | 42 | +0.48 % | -0.96 % | 45 % |
| Likvid, förhandel över +15 % | regel A netto | 42 | -1.73 % | -3.50 % | 26 % |
| Likvid, förhandel över +15 % | regel B netto | 42 | -0.44 % | -0.31 % | 48 % |
| Likvid, förhandel under -2 % | öppning→stängning, ingen kostnad | 1784 | -0.12 % | -0.15 % | 48 % |
| Likvid, förhandel under -2 % | regel A netto | 1784 | -0.75 % | -1.05 % | 42 % |
| Likvid, förhandel under -2 % | regel B netto | 1784 | -0.61 % | -0.79 % | 44 % |
| Likvid, förhandel under -5 % | öppning→stängning, ingen kostnad | 317 | -1.10 % | -0.63 % | 45 % |
| Likvid, förhandel under -5 % | regel A netto | 317 | -1.31 % | -3.50 % | 32 % |
| Likvid, förhandel under -5 % | regel B netto | 317 | -1.06 % | -3.50 % | 37 % |

## Luckan 2026-10-26 – (26 dagar)

| Grupp | Mått | Antal | Snitt | Median | Andel plus |
|---|---|---|---|---|---|
| Alla likvida | öppning→stängning, ingen kostnad | 15714 | -0.28 % | -0.14 % | 47 % |
| Alla likvida | regel A netto | 15714 | -0.83 % | -0.82 % | 36 % |
| Alla likvida | regel B netto | 15714 | -0.67 % | -0.65 % | 39 % |
| Likvida, varit hype-kandidat | öppning→stängning, ingen kostnad | 14934 | -0.28 % | -0.15 % | 47 % |
| Likvida, varit hype-kandidat | regel A netto | 14934 | -0.84 % | -0.85 % | 36 % |
| Likvida, varit hype-kandidat | regel B netto | 14934 | -0.67 % | -0.66 % | 39 % |
| Likvida, aldrig hype (jämförelse) | öppning→stängning, ingen kostnad | 780 | -0.20 % | -0.06 % | 47 % |
| Likvida, aldrig hype (jämförelse) | regel A netto | 780 | -0.70 % | -0.57 % | 32 % |
| Likvida, aldrig hype (jämförelse) | regel B netto | 780 | -0.68 % | -0.55 % | 33 % |
| 4 av 4 villkor | öppning→stängning, ingen kostnad | 0 | – | – | – |
| 4 av 4 villkor | regel A netto | 0 | – | – | – |
| 4 av 4 villkor | regel B netto | 0 | – | – | – |
| 4 av 4, varit hype-kandidat | öppning→stängning, ingen kostnad | 0 | – | – | – |
| 4 av 4, varit hype-kandidat | regel A netto | 0 | – | – | – |
| 4 av 4, varit hype-kandidat | regel B netto | 0 | – | – | – |
| 3 av 4 villkor | öppning→stängning, ingen kostnad | 321 | +0.27 % | +0.31 % | 55 % |
| 3 av 4 villkor | regel A netto | 321 | -0.36 % | -0.36 % | 46 % |
| 3 av 4 villkor | regel B netto | 321 | -0.18 % | -0.03 % | 50 % |
| Likvid + förhandel +2..15 % (utan volym/trend) | öppning→stängning, ingen kostnad | 2155 | +0.06 % | +0.00 % | 50 % |
| Likvid + förhandel +2..15 % (utan volym/trend) | regel A netto | 2155 | -0.88 % | -1.19 % | 39 % |
| Likvid + förhandel +2..15 % (utan volym/trend) | regel B netto | 2155 | -0.59 % | -0.68 % | 44 % |
| Likvid, förhandel +2..5 % | öppning→stängning, ingen kostnad | 1566 | +0.29 % | +0.24 % | 53 % |
| Likvid, förhandel +2..5 % | regel A netto | 1566 | -0.55 % | -0.58 % | 44 % |
| Likvid, förhandel +2..5 % | regel B netto | 1566 | -0.31 % | -0.17 % | 48 % |
| Likvid, förhandel +5..15 % | öppning→stängning, ingen kostnad | 589 | -0.56 % | -0.73 % | 42 % |
| Likvid, förhandel +5..15 % | regel A netto | 589 | -1.75 % | -3.50 % | 26 % |
| Likvid, förhandel +5..15 % | regel B netto | 589 | -1.32 % | -3.50 % | 33 % |
| Likvid, förhandel över +15 % | öppning→stängning, ingen kostnad | 100 | -2.77 % | -2.87 % | 23 % |
| Likvid, förhandel över +15 % | regel A netto | 100 | -2.53 % | -3.50 % | 16 % |
| Likvid, förhandel över +15 % | regel B netto | 100 | -1.87 % | -3.50 % | 26 % |
| Likvid, förhandel under -2 % | öppning→stängning, ingen kostnad | 2086 | -1.01 % | -0.78 % | 41 % |
| Likvid, förhandel under -2 % | regel A netto | 2086 | -1.40 % | -3.50 % | 31 % |
| Likvid, förhandel under -2 % | regel B netto | 2086 | -1.02 % | -2.43 % | 38 % |
| Likvid, förhandel under -5 % | öppning→stängning, ingen kostnad | 555 | -0.34 % | -0.47 % | 45 % |
| Likvid, förhandel under -5 % | regel A netto | 555 | -1.59 % | -3.50 % | 30 % |
| Likvid, förhandel under -5 % | regel B netto | 555 | -0.95 % | -3.50 % | 41 % |

## Luckan dag för dag: 4 av 4 villkor, regel B netto

| Dag | Antal | Snitt | Mål | Stopp | Tid |
|---|---|---|---|---|---|
