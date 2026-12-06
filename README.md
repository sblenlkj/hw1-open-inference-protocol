# Open Inference Protocol — сервис инференса

ВШЭ, курс MLOps — [домашнее задание № 1](hw_descriptions/hw1_task.md).

CPU-сервис на FastAPI и ONNX Runtime, реализующий V2 REST API [KServe Open Inference Protocol](https://github.com/kserve/open-inference-protocol).

## Модель

- Источник: [Prahsant/argus-doors-titanic](https://huggingface.co/Prahsant/argus-doors-titanic).
- Артефакт: `models/titanic.onnx`.
- Имя: `titanic`, версия: `1`, платформа: `onnx_onnxv1`.

| Тензор | Тип данных | Размерность |
| --- | --- | --- |
| Вход: `input` | FP32 | [-1, 6] |
| Выход: `label` | INT64 | [-1] |
| Выход: `probabilities` | FP32 | [-1, 2] |

Метаданные извлекаются из загруженной ONNX-модели. Значение -1 обозначает динамический размер batch; в запросе указывается конкретный положительный размер.

## Локальный запуск

Требуются Python 3.12+ и [uv](https://docs.astral.sh/uv/).

```bash
uv sync --frozen
```

Если файл модели отсутствует, загрузить его:

```bash
uv run python scripts/download_model.py
```

Запустить сервис:

```bash
uv run inference-server
```

Адрес сервиса: http://localhost:8000. Swagger UI: http://localhost:8000/docs.

## Запуск в Docker

Готовый образ опубликован в GitHub Container Registry:

```bash
docker pull ghcr.io/sblenlkj/hw1-open-inference-protocol:latest
docker run --rm -p 8000:8000 ghcr.io/sblenlkj/hw1-open-inference-protocol:latest
```

Для локальной сборки (при наличии файла модели):

```bash
uv export --frozen --no-dev --no-emit-project -o requirements.txt
docker build -t inference-server:local .
docker run --rm --cpus=4 --memory=16g -p 8000:8000 inference-server:local
```

Файл `requirements.txt` генерируется из `uv.lock` и не хранится в Git.

## REST API

| Метод | Endpoint | Назначение |
| --- | --- | --- |
| GET | `/v2` | Метаданные сервера |
| GET | `/v2/health/live` | Liveness |
| GET | `/v2/health/ready` | Readiness |
| GET | `/v2/models/titanic` | Метаданные модели |
| GET | `/v2/models/titanic/ready` | Готовность модели |
| POST | `/v2/models/titanic/infer` | Инференс |

Для трёх маршрутов модели поддерживается также явная версия: `/v2/models/titanic/versions/1` с соответствующим суффиксом `/ready` или `/infer`. Неизвестное имя или версия возвращают HTTP 404.

Проверка готовности и метаданных:

```bash
curl -fsS http://localhost:8000/v2/health/ready
curl -fsS http://localhost:8000/v2/models/titanic
```

Пример инференса:

```bash
curl -fsS http://localhost:8000/v2/models/titanic/versions/1/infer \
  -H 'Content-Type: application/json' \
  -d '{
    "id": "example-1",
    "inputs": [{
      "name": "input",
      "datatype": "FP32",
      "shape": [2, 6],
      "data": [[1, 29, 0, 0, 100, 0], [3, 30, 0, 0, 8, 1]]
    }]
  }'
```

Ответ содержит идентификатор запроса (если передан), имя и версию модели, предсказанные классы и вероятности. Поле `outputs` позволяет выбрать нужные выходные тензоры; по умолчанию возвращаются все.

Поддерживаются плоские и двумерные входные массивы. Непустые `parameters` и пустые batch не поддерживаются и возвращают HTTP 400. Ошибки REST возвращаются в формате `{"error": "..."}`; при неготовности модели readiness возвращает HTTP 503 с соответствующим булевым полем.

## Тестирование и CI/CD

```bash
uv sync --frozen
uv run --frozen pytest tests/rest -v
# Опционально: тесты gRPC-эксперимента
uv run --frozen --group grpc pytest tests/grpc_api -v
```

REST-тесты проверяют метаданные, health endpoints, версии модели, batch inference и обработку некорректных запросов. Отдельные тесты проверяют экспериментальный gRPC-транспорт. Его зависимости вынесены в группу `grpc` и не входят в production-образ.

[GitHub Actions](.github/workflows/ci.yml) запускает тесты, экспортирует зависимости, собирает Docker-образ и проверяет готовность контейнера. При успешном push в main образ публикуется в [GHCR](https://github.com/sblenlkj/hw1-open-inference-protocol/pkgs/container/hw1-open-inference-protocol) с тегами latest и SHA коммита.

## Нагрузочное тестирование

[Сценарии Locust](load_tests/README.md) проверяют REST inference с 1, 5, 20 и 50 конкурентными пользователями.

В [отчёте](load-test-report.md) зафиксированы 104 958 запросов без ошибок и максимальная наблюдаемая пропускная способность около 1 103 запросов/с в локальном тесте. Результаты относятся к ранее протестированной сборке.

## Соответствие заданию

| Требование | Реализация |
| --- | --- |
| Модель с Hugging Face | ONNX Titanic classifier |
| Open Inference Protocol | V2 REST API |
| Docker-образ | [Dockerfile](Dockerfile) |
| CI/CD | [GitHub Actions](.github/workflows/ci.yml) |
| Публичный OCI Registry | GHCR, ссылка выше |
| Дополнительный балл | [Отчёт о нагрузочном тестировании](load-test-report.md) |

ONNX Runtime используется для выполнения модели; его допустимость по списку зависимостей задания необходимо подтвердить у преподавателя.

## Домашнее задание № 2 — Kubernetes

REST inference-сервис из Homework 1 развёрнут в локальном кластере Kubernetes на базе kind. Манифесты находятся в [k8s/](k8s/):

- `deployment.yaml` — две реплики, фиксированный тег образа, CPU/RAM requests и limits, readinessProbe и livenessProbe;
- `service.yaml` — ClusterIP Service на порту 8000;
- `configmap.yaml` — `MODEL_NAME` и `MODEL_PATH`;
- `pvc.yaml` и `job.yaml` — постоянное хранилище и отдельная Job для загрузки ONNX-модели на PVC; обе реплики монтируют модель в `/models` только для чтения;
- [inference-request.json](k8s/inference-request.json) — пример запроса для inference.

Проверены доступ к сервису через Kubernetes DNS и port-forward, выполнение inference, изменение `MODEL_NAME` через ConfigMap, а также восстановление Pod без повторной загрузки модели. Подробный ход работы и результаты экспериментов описаны в [журнале Kubernetes](docs/kubernetes-experiments.md).

**ATTENTION! ATTENTION! ATTENTION!**

Файл `k8s/check.yaml` пока отсутствует намеренно. Преподавательский контракт проверки (точная схема файла, обязательные поля и ожидаемые значения) ещё не получен. Не следует угадывать его формат или создавать `check.yaml` по предположению: добавим файл после получения спецификации или проверяющего скрипта от преподавателя.

## Эксперимент с gRPC

Реализация gRPC сохранена в учебных целях, но отключена при запуске приложения. Активный транспорт — REST. Генерация кода, регистрация RPC и повторное включение описаны в [документации](docs/grpc.md).
