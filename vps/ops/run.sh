#!/bin/bash
# ops: диагностика загрузки истории SMN (останавливаю пустой перебор) + проверка METAR
systemctl stop meteo-bf-smn 2>&1 | tail -1
echo "== SMN: есть ли файлы за разные даты"
for d in 20261213 20261101 20260601 20251201 20250601 20240601 20230601 20220601 20210601 20200601 20190601 20180601; do
  curl -s -m 40 -o /tmp/smn_$d.txt -w "$d http %{http_code} %{size_download} байт | " "https://ssl.smn.gob.ar/dpd/descarga_opendata.php?file=observaciones/datohorario$d.txt"
  head -c 70 /tmp/smn_$d.txt | tr '\n\r' '  '; echo
done
echo "== METAR: код ответа Mesonet на SGAS 1998"
curl -s -m 60 -o /dev/null -w "http %{http_code} %{size_download}\n" "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=SGAS&data=sknt&data=metar&data=wxcodes&year1=1998&month1=1&day1=1&year2=1999&month2=1&day2=1&tz=Etc%2FUTC&format=onlycomma&latlon=no&missing=M&trace=T&direct=no&report_type=3&report_type=4"
echo "== METAR: прогресс"
ls /var/meteo/data/metar_history | wc -l
journalctl -u meteo-ev -n 6 --no-pager 2>&1 | cut -c1-160
