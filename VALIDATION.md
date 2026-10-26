# Проверка публичной миграции

> Архив предыдущего экспорта. Актуальная общая подборка Harbor/MLflow и native reviews — в [DEMO.md](DEMO.md).

Проверено 25 октября 2026 из отдельной чистой копии публичных файлов.
Private workspace, исходная `.venv`, agent settings и локальная MLflow база
для воспроизведения не использовались. Python 3.14.6, Harbor 0.24.0,
Docker 28.5.1, MLflow 3.17.1; зависимости установлены через `uv sync --locked --extra tracking`.

| Проверка | Результат |
|---|---|
| Ruff | PASS |
| Unit / regression tests | 73 passed |
| Public artifact audit | 972 файла, 10 jobs, 23 trials; hashes совпадают |
| Oracle controls | 3/3 PASS |
| Nop controls | 0/3; smoke проходит, целевой критерий падает |
| Hard-coded control | Primary проходит, альтернативные данные отклонены |
| Luna BEFORE → AFTER | Reward 1 → 0; в обоих случаях 160 / 170 USD |
| Исходное решение после regrade | Файлы не изменились |
| MLflow fresh import | 23 runs, 23 traces, 12 runs с series tag |
| Повторный MLflow import | IDs стабильны; curated evidence не изменилось |
| Regrade linkage | Источник найден, trace содержит только root и verifier |
| Harbor smoke test | UI shell, все 23 trial detail endpoints, диалог и артефакты доступны |
| MLflow smoke test | UI shell и HTTP API возвращают все 23 runs |
| Live configuration resolution | Все 8 YAML configs разрешаются через `--print-config` |
| Относительные ссылки в документации | Все существуют |

Новые платные model calls не выполнялись; доступность моделей в чужом AWS account
не проверялась. Unit suite выдаёт одно предупреждение о deprecated SQLAlchemy
loader внутри MLflow; тесты проходят. UI smoke test проверял HTTP, без визуального
сравнения страниц.

Первоначальная проверка в системном temporary directory упёрлась в недоступный
Docker bind mount. Проверка из чистой копии под каталогом клона прошла полностью;
для этого не потребовалось менять benchmark или настройки Docker.

Личные пути/account metadata обезличены; credentials, agent settings, caches,
вложенные Git repositories и symlinks исключены. Дополнительный поиск credential
patterns и личных идентификаторов в curated evidence не выявил совпадений.
Исторические task/source hashes сохранены отдельно от hashes публичного экспорта.

Исходный репозиторий не изменён. Существующие HEAD и remote назначения сохранены. Staged diff пуст;
миграция оставлена без staging, commit и push.

Повторение: [README](README.md), [сценарий regrade](DEMO.md),
[manifest](runs/public-manifest.json).
