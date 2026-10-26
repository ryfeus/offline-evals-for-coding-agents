# Offline evals for coding agents

Открытое учебное демо к докладу «Как собрать свой eval для coding agent»:
три задачи на Python, воспроизводимые проверки и **27 выбранных trials в 12 jobs для обоих UI**.
Сравнительная серия включает четыре модели × три задачи (12 trials).
Исходный архив из 23 trials также сохранён.
Можно изучить реальные диалоги, патчи, HTML-отчёты и оценки без доступа к моделям.

«Offline evals» здесь означает оценку на фиксированных задачах и сохранённых
результатах. Установка зависимостей и Docker-образов требует интернета;
новые LLM-прогоны требуют доступа к AWS Bedrock и оплачиваются отдельно.

| Задача | Исходное поведение | Требуемый результат |
|---|---|---|
| `daily-breakdown` | Нет дневной таблицы | 100 / 0 / 40 USD, итог 140 |
| `partial-refund` | Итог 100 USD | Итог 130 USD |
| `missing-refunds` | Итог 130 USD | Итог 100 USD и объяснение |

Среда: приложение → orders (SQLite) и refunds (mock HTTP) в Docker Compose.
Данные вымышленные. Суммы хранятся в центах. Verifier проверяет бизнес-правила,
альтернативные данные и устойчивость к изменению пагинации.

## Быстрый старт с сохранёнными результатами

Нужны Git, [uv](https://docs.astral.sh/uv/) и Python 3.12+.
Все команды выполняются из корня клона:

```sh
git clone https://github.com/ryfeus/offline-evals-for-coding-agents.git
cd offline-evals-for-coding-agents
uv sync --locked --extra tracking
uv run python scripts/audit_public.py --release
uvx --from harbor==0.24.0 python scripts/demo.py prepare
uvx harbor==0.24.0 view .build/demo/harbor --host 127.0.0.1 --port 8081
```

Откройте <http://127.0.0.1:8081>. Для просмотра сохранённых данных Docker и AWS
не нужны. HTML-отчёты в `verifier/` можно открыть непосредственно в браузере.
[Demo README](DEMO.md) содержит общую подборку Harbor/MLflow, native check/analyze,
таблицу результатов и воспроизводимый duplicate FAIL / PASS / PASS.
[Исторический каталог](RESULTS.md) описывает предыдущую архивную подборку.

## Проверки без LLM

Для запуска сред нужен работающий Docker с Compose:

```sh
uv run --extra tracking python scripts/check.py
```

Команда запускает Ruff, unit tests и семь контрольных trials:
oracle **3/3**, nop **0/3**, решение с константой отклонено на других данных.
Новые результаты сохраняются в `runs/`; Git игнорирует их по умолчанию.
Текущая проверка записывается в `runs/gate.json`. Исторический контроль публичной
выборки отдельно сохранён в [public-gate.json](runs/public-gate.json).
GitHub Actions выполняет тот же gate без model credentials.

Только unit tests и проверка публичных артефактов:

```sh
uv run --extra tracking pytest tests -q
uv run python scripts/audit_public.py --release
```

## MLflow: та же подборка

```sh
uv run --locked --extra tracking python scripts/demo.py import
uv run --locked --extra tracking mlflow server \
  --backend-store-uri "sqlite:///$PWD/.mlflow/demo/mlflow.db" \
  --default-artifact-root "file://$PWD/.mlflow/demo/artifacts" \
  --no-serve-artifacts --host 127.0.0.1 --port 5002
```

[MLflow](http://127.0.0.1:5002), experiment `coding-agent-demo`: 27 trials из
[единого manifest](demo-manifest.json), без служебных review jobs и старых экспериментов.
Импорт не вызывает модели и сохраняет IDs при повторе. Роли, стоимость, source → regrade
и ограничения исторических traces описаны в [DEMO.md](DEMO.md).

## Новые прогоны через Bedrock — необязательно

Нужны AWS CLI, собственный профиль с доступом к используемым моделям в `us-west-2`
и успешный `check.py` для текущей версии benchmark. Ограничения доступа к моделям
зависят от аккаунта; исторические результаты не гарантируют доступ к тем же моделям.
Сначала выберите профиль и авторизуйтесь используемым в вашей организации способом.
Например, для SSO:

```sh
export AWS_PROFILE=my-bedrock-profile
aws sso login --profile "$AWS_PROFILE"
uv run python scripts/run_interactive_benchmark.py luna-6 --jobs 1 --skip-judge
```

Runner экспортирует временные credentials выбранного `AWS_PROFILE` в память;
если переменная не задана, используется `default`. Фиксированного AWS account нет.
В сохранённых конфигурациях остаются `${AWS_...}`, а не значения.
Не публикуйте новые runs без отдельной проверки содержимого.

Во всех четырёх интерактивных конфигурациях synthetic user — Sonnet 5.5 с общей
[persona](benchmark/persona.md). Coding agent выбирается аргументом:
`luna-6`, `haiku-5.5`, `sonnet-5.5` или `sol-6.1`. `--task partial-refund`
ограничивает dataset одной задачей; `--skip-judge` отключает дополнительный
explanation judge, но не synthetic user. Повторы отключены; functional FAIL
сохраняется как результат, а не повод запускать до PASS.

```sh
# Обычный benchmark без synthetic user (включает explanation judge):
uv run python scripts/run_benchmark.py luna-6
# Все интерактивные конфигурации, последовательно:
uv run python scripts/run_interactive_benchmark.py \
  luna-6 haiku-5.5 sonnet-5.5 sol-6.1 --jobs 1 --skip-judge
# Разрешить конфигурацию без Docker и model calls:
uvx harbor==0.24.0 run -p benchmark -c configs/interactive/luna.yaml --print-config
```

Harbor закреплён на 0.24.0; модели, CLI и лимиты заданы в `configs/`.
Обычный trial ограничен 15 минутами, интерактивный — 20 минутами.
Переход на другого провайдера или модель требует изменения соответствующего config;
сохранённые результаты при этом остаются исторической выборкой.

## Публичные артефакты и воспроизводимость

[Public inventory](runs/public-manifest.json) перечисляет исходные 10 jobs / 23 trials и дополнительные выбранные артефакты,
source snapshots, причины отбора, преобразования и SHA-256 каждого файла.
Личные пути обезличены, ссылки на локальный исходный репозиторий сделаны относительными.
Исторические `trial_uri` имеют вид `./runs/...` и служат переносимыми указателями.
Account metadata заменены на демонстрационные значения; credentials и личные agent settings
не включены. Единственное разрешённое `.acpxrc.json` — безопасная историческая конфигурация
команд без credentials, необходимая для совпадения digest repair-task; она явно перечислена
в `allowed_task_configs` публичного manifest. Сохранены application snapshots для regrade, без вложенных `.git`.

Исторические task/source checksums описывают исходные эксперименты;
`sha256` в публичном manifest описывает экспортированные байты, а
`original_sha256` позволяет увидеть, какие файлы были преобразованы.
Не меняйте curated evidence для повторного запуска: создавайте новый job.
`audit_public.py --release` проверяет целостность архива и весь будущий состав Git: tracked и
untracked файлы вне ignore, включая README, configs и scripts. Проверяются credential patterns,
личные пути, literal credentials в JSON/YAML и нежелательные runtime-файлы;
проверка не заменяет просмотр новых артефактов перед публикацией.
Команды просмотра и импорта проверены в чистой копии с новой venv и пустым MLflow store,
без model credentials. [Протокол OSS-проверки](reviews/demo/validation.json) содержит
результаты, версии и границы проверки.

Одна попытка на трёх задачах демонстрирует метод и не доказывает превосходство модели.
Сравнение меняет модель вместе с coding harness.

Лицензия: [MIT](LICENSE).
