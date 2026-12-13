# meteo-asuncion — архитектура онлайн-сервиса

Принцип: данные собираются только на сервере, компьютер нужен лишь для разработки.
Репозиторий GitHub (zobinso/meteo-asuncion) хранит код и суточные снимки данных. VPS собирает, считает, показывает, шлёт тревоги.

## Что крутится на VPS (Ubuntu 24.04, 2 vCPU, 4 ГБ, 80 ГБ)
| Задача | Частота | Что делает |
|---|---|---|
| collect-dmh | 5 мин | станции DMH (emas/data.json) -> /var/meteo/data/dmh_live/ДАТА.csv |
| collect-aviation | 10 мин | METAR/SPECI SGAS, SGES, SARF, SARE, SARP, SARI, SGME, SGEN, SGCO (aviationweather.gov) |
| collect-smn | 1 ч | часовые файлы SMN Аргентины |
| collect-goes | 10 мин | молнии GLM и ИК-кадры ABI GOES-19: вырезка рамки вокруг Асунсьона + признаки, сырьё не храним |
| forecast | 10 мин | признаки -> модель -> status.json, alerts.jsonl; тревога = Telegram |
| publish | 1 ч | суточные данные коммитятся в GitHub (архив и резерв) |
| deploy | 5 мин | git pull кода из GitHub |
| watchdog | 5 мин | пинг healthchecks.io; если сбор молчит >20 мин — сообщение |

Сайт: Caddy, HTTPS, статическая страница + status.json.

## Хранилище
/var/meteo/data: CSV по дням + SQLite. Спутниковые слои (вырезки ABI ~150 КБ, списки вспышек GLM): ~7-10 ГБ в год.

## Безопасность
SSH по ключу, ufw (22, 80, 443), fail2ban, unattended-upgrades. Токены в /etc/meteo/env (права 600), в репозиторий не попадают.
