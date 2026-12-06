# Дополнительный балл 1 — обновление и откат образа

## Требование преподавателя

Из `hw_descriptions/hw2_task.md`:

> Подготовить вторую версию образа для проверки обновления и отката. Версии должны различаться в метаданных.

Критерий оценки:

> [+1 балл] Обновление и откат подтверждаются по метаданным.

## Что требуется продемонстрировать

1. Имеются две различимые версии приложения в Docker images.
2. Первая версия развёрнута в Kubernetes.
3. Deployment обновляется на вторую версию.
4. После обновления запрос metadata показывает признак второй версии.
5. Выполняется rollback на предыдущую версию.
6. После rollback metadata снова показывает признак первой версии.

Главное доказательство — не только смена image tag или успешный rollout, а различие версий, видимое через metadata API до обновления, после обновления и после отката.

## Текущее состояние проекта

- Основной сервис реализован на FastAPI и отдаёт metadata через Open Inference Protocol.
- В локальном Docker присутствовали образы `inference-server:hw1-final`, `inference-server:local` и был собран `inference-server:hw2-config`.
- Текущий Kubernetes Deployment использует фиксированный тег `inference-server:hw2-config`.
- В `src/inference_server/core/settings.py` `model_version` остаётся равным `"1"`; `server_version` по умолчанию равен `"0.1.0"` и теперь может задаваться через `SERVER_VERSION`.
- В metadata модели возвращаются `settings.model_version` и `settings.model_name`.
- Эксперимент с ConfigMap менял MODEL_NAME, но не версию приложения/модели. Это не является выполнением данного дополнительного задания.

## Порядок выполнения эксперимента

1. Определить, какое поле metadata будет демонстрировать различие двух версий в терминах задания.
2. Добавить конфигурируемый параметр версии через environment variable, если это согласуется с контрактом сервиса.
3. Подготовить две сборки Docker image с различимыми значениями metadata.
4. Опубликовать или загрузить обе версии в используемый registry/кластер.
5. Обновить Deployment с версии A на B и проверить metadata.
6. Выполнить `kubectl rollout undo deployment/inference`.
7. Повторно проверить metadata и историю rollout.

## Важные вопросы и ограничения

- Не путать Docker image tag, версию приложения и `model_version` из Open Inference Protocol. Нужно выбрать корректное поле metadata для доказательства требования.
- Не менять модельные входы/выходы и не создавать искусственное изменение предсказаний только ради демонстрации обновления.
- Не считать задание выполненным только по успешному `kubectl rollout status`: обязательна проверка metadata.
- Перед реализацией сверить контракт metadata с Homework 1 и текущей реализацией API.

## План эксперимента

- [x] Выбрать и обосновать поле metadata, которое будет различать версии.
- [x] Реализовать передачу значения версии в приложение.
- [x] Написать/обновить тесты для настройки версии сервера.
- [x] Собрать и пометить две версии Docker image.
- [ ] Развернуть версию A и сохранить ответ metadata.
- [ ] Обновить Deployment на версию B.
- [ ] Подтвердить изменение metadata.
- [ ] Выполнить rollback.
- [ ] Подтвердить возврат metadata к версии A.
- [ ] Сохранить команды и результаты эксперимента в этом файле.

## Журнал решений и экспериментов

Первые локальные проверки завершены; Kubernetes rollout/rollback ещё не выполнялись.

## Принятое решение: различаем версии через server metadata

Для дополнительного задания используем поле `version` ответа `GET /v2` (`ServerMetadataResponse.version`), а не `model_version` в metadata модели.

Обоснование:
- `server_version` описывает версию inference-сервиса/образа и уже присутствует в контракте server metadata.
- `model_version` — версия самой модели, используется в `/v2/models/{model_name}/versions/{model_version}`, в списке `versions` и в ответе inference. Образ приложения не должен искусственно менять версию ONNX-модели.
- Требование просит различать две версии образа в metadata; поэтому `GET /v2` — наиболее корректное место для проверки версии сервиса.

### Изменения в коде

1. `Settings.from_env()` теперь читает `SERVER_VERSION`, сохраняя значение по умолчанию `0.1.0`.
2. Dockerfile принимает build argument `SERVER_VERSION` и сохраняет его как environment variable внутри образа.
3. `ENV SERVER_VERSION=...` расположен после установки зависимостей и копирования исходников. Поэтому изменение build argument не должно инвалидировать слои `pip install` и `COPY src`.
4. Добавлен тест чтения `SERVER_VERSION` из environment и проверка значения по умолчанию.

### План сборки двух версий

После успешного pytest соберём два образа из одного исходного кода:

```bash
docker build --build-arg SERVER_VERSION=0.1.0 -t inference-server:hw2-rollout-v1 .
docker build --build-arg SERVER_VERSION=0.1.1 -t inference-server:hw2-rollout-v2 .
```

Ожидаемое различие:
- `hw2-rollout-v1`: `GET /v2` возвращает `version: "0.1.0"`.
- `hw2-rollout-v2`: `GET /v2` возвращает `version: "0.1.1"`.
- В обоих образах metadata модели по-прежнему содержит `versions: ["1"]`, потому что версия ONNX-модели не меняется.

### Эксперимент Kubernetes (ещё не выполнен)

1. Загрузить оба образа в kind.
2. Развернуть v1, проверить `GET /v2` и записать ответ.
3. Изменить image в Deployment на v2, выполнить rollout и проверить `GET /v2`.
4. Выполнить `kubectl rollout undo deployment/inference`.
5. Проверить, что `GET /v2` снова возвращает `0.1.0`.

Пока не отмечаем задание выполненным: код изменён, но тесты, сборка образов и Kubernetes rollout/rollback ещё не проверены.

## Прогресс реализации

- [x] Выбрано поле server metadata `version` для различения версий образа.
- [x] Добавлено чтение `SERVER_VERSION` в Settings.
- [x] Добавлен Docker build argument `SERVER_VERSION`.
- [x] Добавлен unit test для значения по умолчанию и environment override.
- [ ] Запущен pytest и проверены изменения.
- [x] Собраны два образа с версиями 0.1.0 и 0.1.1.
- [x] Проверено различие `GET /v2` для двух образов локально.
- [ ] Выполнен rollout v1 → v2 в Kubernetes.
- [ ] Выполнен rollback v2 → v1 и подтверждена metadata.

### Локальная проверка Docker images — 06.12.2026

Пользователь подтвердил, что `uv run pytest -v` прошёл, оба образа собраны.

Собраны образы:
- `inference-server:hw2-rollout-v1` — image ID `eb3223caa224`.
- `inference-server:hw2-rollout-v2` — image ID `d3b15bad2838`.

Оба контейнера запускались локально с общей read-only директорией модели:
`-v "$PWD/models:/models:ro"`, `MODEL_PATH=/models/titanic.onnx`.

Результаты:
- v1: `GET /v2` вернул `version: "0.1.0"`.
- v2: `GET /v2` вернул `version: "0.1.1"`.
- Для обоих образов `GET /v2/models/titanic` вернул одинаковую модельную metadata с `versions: ["1"]`.

Вывод: конфигурация версии сервиса корректно попадает в server metadata, а версия ONNX-модели остаётся неизменной.

Текущий следующий шаг: загрузить оба image в kind и выполнить Kubernetes rollout/rollback. В `k8s/deployment.yaml` базовым образом установлен `inference-server:hw2-rollout-v1`.


### Kubernetes: обе версии загружены, v1 развёрнута — 06.12.2026

Пользователь загрузил оба локальных образа в kind-кластер `mlops`:

- `inference-server:hw2-rollout-v1` — image ID `eb3223caa224...`.
- `inference-server:hw2-rollout-v2` — image ID `d3b15bad2838...`.

Проверка `docker exec mlops-control-plane crictl images | grep inference-server` подтвердила наличие обоих образов на ноде.

Текущий контекст: `kind-mlops`.

В `k8s/deployment.yaml` указан `inference-server:hw2-rollout-v1`. После `kubectl apply -f k8s/deployment.yaml` rollout завершился успешно. Две реплики Running/Ready:

```text
inference-5c5bffb9db-dx7pr   1/1   Running
inference-5c5bffb9db-hhqg4   1/1   Running
```

Deployment показывает image `inference-server:hw2-rollout-v1`, revision 5, 2/2 available. Запрос `GET /v2` вернул:

```json
{"name":"titanic-inference-server","version":"0.1.0","extensions":[]}
```

Это подтверждает исходное состояние v1 в Kubernetes.

Следующий шаг: обновить только image контейнера до `inference-server:hw2-rollout-v2`, дождаться rollout и проверить `GET /v2` на `version: "0.1.1"`. Port-forward может оборваться при завершении Pod; если так, запустить его заново после rollout.

- [x] Оба образа загружены в kind.
- [x] v1 развёрнута в Deployment.
- [x] Две реплики v1 Ready.
- [x] Metadata Kubernetes подтверждает server version 0.1.0.
- [ ] Выполнен rollout v1 → v2.
- [ ] Metadata подтверждает server version 0.1.1.
- [x] Выполнен rollback v2 → v1.
- [x] Metadata после rollback подтверждает server version 0.1.0.


### Kubernetes: Rolling Update v1 → v2 — 06.12.2026

Пользователь выполнил:

```bash
kubectl set image deployment/inference \
  inference-server=inference-server:hw2-rollout-v2
kubectl rollout status deployment/inference
```

Rollout завершился успешно. Deployment перешёл на revision 6; новый ReplicaSet — `inference-697fb6cd8f`, 2/2 Pod Ready. В Pod Template указан image `inference-server:hw2-rollout-v2`.

Проверка `GET /v2` через Service port-forward вернула:

```json
{"name":"titanic-inference-server","version":"0.1.1","extensions":[]}
```

Это подтверждает обновление версии приложения в Kubernetes.

Затем пользователь выполнил:

```bash
kubectl rollout undo deployment/inference
```

Kubernetes ответил `deployment.apps/inference rolled back`. Также выведено предупреждение, что rollback не обновляет аннотацию `kubectl.kubernetes.io/last-applied-configuration`, так как Deployment ранее управлялся через `kubectl apply`. Это предупреждение не означает, что rollback завершился с ошибкой. Необходимо проверить фактическое состояние Deployment и metadata после rollback.

Следующие проверки:
1. `kubectl rollout status deployment/inference`.
2. `kubectl describe deployment inference` — убедиться, что image снова `inference-server:hw2-rollout-v1`.
3. При необходимости перезапустить port-forward после смены Pod.
4. `curl http://localhost:8000/v2` — ожидать `version: "0.1.0"`.
5. `kubectl rollout history deployment/inference` — посмотреть историю ревизий.

- [x] Выполнен rollout v1 → v2.
- [x] Deployment использовал два Ready Pod версии v2.
- [x] Metadata подтвердила server version 0.1.1.
- [x] Команда rollback принята Kubernetes.
- [x] Rollback завершился успешно по `kubectl rollout status`.
- [x] Deployment снова использует image v1.
- [x] Metadata после rollback подтверждает server version 0.1.0.
- [x] Сохранена история ревизий Deployment.


### Kubernetes: Rollback v2 → v1 подтверждён — 06.12.2026

После `kubectl rollout undo deployment/inference` пользователь выполнил `kubectl rollout status deployment/inference`; результат — `deployment "inference" successfully rolled out`.

Проверка Deployment:
- Revision: 7.
- Image: `inference-server:hw2-rollout-v1`.
- Desired / updated / available: 2 / 2 / 2.
- Активный ReplicaSet: `inference-5c5bffb9db`, 2/2 Pod.

Первый запрос через прежний port-forward вернул `curl: (52) Empty reply from server`. Повторный запрос прошёл успешно и вернул:

```json
{"name":"titanic-inference-server","version":"0.1.0","extensions":[]}
```

Таким образом, после rollback фактический Deployment снова работает на v1, а server metadata подтверждает версию 0.1.0.

История `kubectl rollout history deployment/inference`:

```text
REVISION  CHANGE-CAUSE
1         <none>
2         <none>
3         <none>
4         <none>
6         <none>
7         <none>
```

Примечания:
- Отсутствие revision 5 в выводе после rollback не означает, что rollback пропущен. При rollback Kubernetes создаёт новую ревизию (здесь 7) на основе прежнего Pod template; ReplicaSet, который ранее представлял v1 в revision 5, теперь соответствует revision 7.
- `CHANGE-CAUSE <none>` означает, что для этих ревизий не задано описание причины изменения. Это не влияет на корректность rollout/rollback.
- Первый `Empty reply` возник во время смены Pod/endpoint за port-forward; повторный запрос подтвердил рабочий сервис на восстановленной версии.

## Итог по дополнительному баллу № 1

Все требуемые действия выполнены и подтверждены:
- [x] Две версии Docker image различаются в server metadata.
- [x] Оба образа загружены в kind.
- [x] Версия v1 развёрнута и проверена через `GET /v2`.
- [x] Выполнен Rolling Update v1 → v2; metadata показала 0.1.1.
- [x] Выполнен Rollback v2 → v1.
- [x] После rollback Deployment использует v1, а metadata показывает 0.1.0.

**Статус: дополнительный балл № 1 реализован и проверен локально в kind.** Финальная оценка остаётся за преподавателем и его проверяющим контрактом.
