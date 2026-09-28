# Hype-insamlare (USA) – datainsamling för att testa "uppmärksamhet + tema + pre-market-volym"

Detta verktyg **samlar bara data**. Det lägger inga order och ger inga köpsignaler. Syftet är att bygga den historik som saknas,
så att en förhandsdefinierad regel kan utvärderas mot slumpen efter 60–100 handelsdagar. Inte investeringsråd.

## Vad som sparas (data/, append-only)
- `attention.csv`  – varje körning: Reddit-omnämnanden (ApeWisdom, topp 300), Stocktwits trending, Yahoo trending, Yahoo dagens vinnare/mest handlade.
- `candidates.csv` – en rad per kandidat (max 150) och dag: Nasdaqs pre-market (pris, förändring, volym, hög/låg, förra stängning),
  Yahoo-kontext (20d snittvolym, dollar-volym, 5d/20d-avkastning, avstånd till 50d-medel) och uppmärksamhetsfält.
- `outcomes.csv`   – efter stängning: dagens öppning/hög/låg/stängning (+ nästa dags) för alla loggade kandidater.
- `heartbeat.csv`, `errors.log` – körstatistik och fel.

## Uppsättning (10 min)
1. Privat GitHub-repo, lägg in alla filer i denna mapp (behåll `.github/workflows/collect.yml`).
2. (Valfritt) Repo -> Settings -> Secrets -> Actions: `NTFY_TOPIC` (samma ntfy-ämne som för signalen) för felnotiser.
3. Actions -> hype-collector -> Run workflow -> `snapshot` för ett första test (körs utan tidsvakt), senare `outcomes`.
4. Därefter körs det automatiskt: snapshot ca 09:00 ET (skriptet hoppar över körningar utanför 08:45–09:29 ET, så sommar-/vintertid hanteras),
   utfall 22:30 UTC. Räkna med någon–några minuter per körning; kontrollera att det ryms i din GitHub-plan.

## Utvärdera (först efter ≥60 handelsdagar)
`python evaluate.py` – jämför hela regeln (D) mot alla likvida kandidater (A), enbart pre-market-rörelse (B) osv.
**Ändra inte parametrarna högst upp i filen för att förbättra resultatet.** Fastställ dem först, utvärdera på en senare, orörd period.

## Kända begränsningar (läs dessa)
- Källorna är oofficiella/gratis (ApeWisdom, Stocktwits, Nasdaq/Yahoo). De kan ändras, begränsa eller strida mot villkor för viss användning – kontrollera själv.
- Reddit direkt är blockerat från sandlådan; ApeWisdom är en aggregator. Djup historik finns inte, därför byggs den framåt.
- Reddit-räknare misstolkar ibland vanliga ord som tickers (t.ex. IT, AM, JUST). `evaluate.py` filtrerar på likviditet, men kontrollera datan.
- Endast en ögonblicksbild ca 09:00 ET per dag – inte intradag. Ingång i utvärderingen är en grov proxy (dagens öppning).
- Pre-market-volym från Nasdaq kan vara ofullständig för mindre bolag; vissa tickers saknar data.
- Inga svenska forum ingår ännu. Ta ställning till villkor/robots.txt innan sådan insamling läggs till.
- GitHub Actions-schemat kan försenas. Amerikanska helgdagar ger tomma/nollade rader.
