# Сохранённая репетиция PASS → FAIL

25 октября 2026: исходное решение Luna повторно проверено до и после включения
одного assert. Новых model calls не было. Это историческая репетиция;
проверка публичной миграции описана отдельно в VALIDATION.md.

| Trial | Pytest | Reward | Итоги, USD |
|---|---|---:|---|
| [BEFORE](runs/presentation-e2e-20261025T125809Z/daily-breakdown-before) | 3 passed | 1 | 160 / 170 |
| [AFTER](runs/presentation-e2e-20261025T125809Z/daily-breakdown-after) | 2 passed, 1 failed | 0 | 160 / 170 |

Оба запуска без infrastructure exceptions. Изменена только активность assert
pagination invariance; приложение остаётся тем же. Source trial указан в config.
Импортируйте source до regrades по [README](README.md): MLflow восстановит связь
с источником и покажет verifier trace без новых вызовов моделей.

[Воспроизводимый сценарий](DEMO.md). Локальная MLflow база не входит в репозиторий;
её run/trace IDs создаются при импорте.
