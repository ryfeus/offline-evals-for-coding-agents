# Три задачи Harbor

Эта папка — один локальный dataset `benchmark`. Каждая задача самодостаточна:

- [daily-breakdown](daily-breakdown/instruction.md): добавить дневную разбивку.
- [partial-refund](partial-refund/instruction.md): учесть частичный возврат.
- [missing-refunds](missing-refunds/instruction.md): исправить пагинацию и объяснить причину.

В каждой папке лежат `instruction.md`, `task.toml`, полный `environment/`,
`tests/` и `solution/`. Исходники приложения, сервисы и verifier продублированы
намеренно: задачу можно читать, менять и запускать отдельно. Подготовка не нужна.
Fixtures находятся в `environment/orders/fixtures.json` и
`environment/refunds/fixtures.json`; ожидания verifier — в `tests/cases.json`.
В `environment/skills/` лежат `inspect-report-services` и `validate-sales-report`.
Они попадают в `/skills` внутри main-контейнера и доступны Claude Code и Codex
через native skills_dir и project skills paths, включая интерактивный режим.

Общая `benchmark/persona.md` задаёт роль заказчика и выбирает первый запрос и
уточнения только для текущего задания. Каждый trial — новый независимый диалог.
Модель user, версия CLI, ACP bridge, лимиты и путь к persona находятся в
`configs/interactive/<agent>.yaml`. Четыре готовых config можно передать напрямую
Harbor после клонирования. В task.toml остаются нативные поля `[agent]`,
`[verifier]`, `[environment]` и `[[artifacts]]`.

Из корня репозитория, с работающим Docker:

```sh
# Все три задачи в одном job и dataset:
uvx harbor==0.24.0 run -p benchmark -a oracle -e docker -n 1 -r 0 \
  -o "$PWD/runs"
uvx harbor==0.24.0 run -p benchmark -a nop -e docker -n 1 -r 0 \
  -o "$PWD/runs"

# Одна задача, сохраняя имя dataset в Harbor:
uvx harbor==0.24.0 run -p benchmark -i missing-refunds -a oracle -e docker -n 1 -r 0 \
  -o "$PWD/runs"
```

Интерактивный запуск из корня репозитория после успешного check.py,
с работающим Docker и экспортированными AWS credentials:

```sh
# Один job с тремя trials, dataset benchmark, Luna 6 в обеих ролях:
uvx harbor==0.24.0 run -p benchmark -c configs/interactive/luna.yaml

# Один trial с тем же config:
uvx harbor==0.24.0 run -p benchmark -i daily-breakdown -c configs/interactive/luna.yaml

# Необязательный runner с gate, экспортом credentials и сбором артефактов:
uv run python scripts/run_interactive.py all --agent luna --skip-judge
uv run python scripts/run_interactive.py partial-refund --agent luna --skip-judge
```

`all` запускает один job; trials выполняются последовательно в независимых средах.
Все четыре interactive config используют общую persona. `luna.yaml` использует
Luna 6 также как synthetic user; остальные configs сохраняют Sonnet 5.5 в этой роли.
`--skip-judge` отключает дополнительный Sonnet judge в runner для Luna-only запусков.
Прямой Harbor command не вызывает этот judge.

[Полный check, Bedrock-конфигурации и просмотр результатов](../README.md).
