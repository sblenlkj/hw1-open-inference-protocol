# Дополнительный балл 2 — Horizontal Pod Autoscaler

## Требование преподавателя

Из `hw_descriptions/hw2_task.md`:

> Настроить HPA по CPU с диапазоном от двух до трёх реплик.

Критерий оценки:

> [+1 балл] Под нагрузкой HPA увеличивает число реплик до трёх, после снятия нагрузки возвращает к двум.

## Что требуется продемонстрировать

1. HPA управляет Deployment `inference`.
2. Минимальное количество реплик — 2.
3. Максимальное количество реплик — 3.
4. Метрика масштабирования — загрузка CPU.
5. При достаточной нагрузке число реплик увеличивается до 3.
6. После снятия нагрузки число реплик возвращается к 2.

Наличие YAML-манифеста само по себе недостаточно: нужно показать фактическое масштабирование вверх и вниз.

## Текущее состояние проекта

- Deployment называется `inference` и изначально настроен на 2 реплики.
- В Deployment заданы CPU requests: `100m`, limits: `1`.
- В кластере используется kind.
- Metrics Server 0.9.1 установлен в namespace `kube-system`.
- APIService `v1beta1.metrics.k8s.io` имеет `AVAILABLE=True`.
- `kubectl top nodes` и `kubectl top pods -l app=inference` успешно возвращают метрики.
- HPA-манифест `k8s/hpa.yaml` создан и применён: minReplicas=2, maxReplicas=3, CPU averageUtilization=50%.
- HPA успешно получает метрику CPU; начальное состояние было 7% / 50%, Deployment имел 2 реплики.
- Создан и запущен Pod-манифест `k8s/hpa-load-generator.yaml`: 10 параллельных циклов HTTP inference-запросов к ClusterIP Service.
- Под нагрузкой HPA увеличил число реплик с 2 до 3 (maxReplicas).
- После удаления генератора CPU снизился до 6–7% / 50%.
- После стабилизации HPA автоматически уменьшил число реплик с 3 до 2; Deployment и оба Pod находятся в Ready.

## Что планируем проработать

1. [x] Проверить доступность Metrics API в текущем kind-кластере.
2. [x] Установить и настроить Metrics Server для kind.
3. [x] Создать `k8s/hpa.yaml` с именем HPA `inference`, minReplicas 2 и maxReplicas 3.
4. [x] Выбрать target CPU utilization с учётом CPU requests Deployment.
5. [x] Подготовить воспроизводимую нагрузку на HTTP inference endpoint.
6. [x] Наблюдать за HPA, количеством реплик и CPU; подтверждён scale-up до 3.
7. [x] Снять нагрузку и дождаться scale-down до двух реплик.

## Важные технические замечания

- Для CPU-based HPA Kubernetes обычно использует CPU utilization относительно CPU requests контейнера. Поэтому заданный request `100m` влияет на расчёт utilization.
- HPA требует доступных метрик ресурсов через Metrics API; одних CPU requests/limits в Deployment недостаточно.
- Следует учитывать время сбора метрик и стабилизационные окна масштабирования. Не делать вывод о неработоспособности HPA сразу после запуска нагрузки.
- Для теста важно создать такую нагрузку, чтобы HPA действительно увидел CPU выше выбранного порога. HTTP RPS сам по себе не гарантирует нужную CPU utilization.
- Не менять requests без понимания влияния на расчёт HPA.

## План эксперимента

- [ ] Проверить `kubectl top nodes` и `kubectl top pods`.
- [ ] Проверить состояние Metrics API и metrics-server.
- [ ] При необходимости настроить metrics-server в kind.
- [ ] Создать `k8s/hpa.yaml` с именем `inference`.
- [x] Применить HPA и проверить `kubectl get hpa`.
- [x] Запустить нагрузочный тест, достаточный для роста CPU.
- [x] Подтвердить увеличение числа реплик с 2 до 3.
- [x] Остановить нагрузку.
- [x] Подтвердить возвращение числа реплик к 2.
- [x] Записать наблюдения, команды и результаты в этот файл.

## Журнал решений и экспериментов


### Первичная диагностика Metrics API — 06.12.2026

Пользователь выполнил:

```bash
kubectl top nodes
```

Получен ответ:

```text
error: Metrics API not available
```

Это подтверждает, что команда `kubectl top` сейчас не может получить ресурсные метрики через Metrics API. Пока нельзя утверждать, отсутствует ли сам metrics-server или он установлен, но не работает/не зарегистрировал APIService.

Следующий шаг — проверить:
- `kubectl get apiservices v1beta1.metrics.k8s.io`
- `kubectl get deployment metrics-server -n kube-system`
- `kubectl get pods -n kube-system | grep metrics-server`

До результатов этих проверок ничего не устанавливать и не менять.


Дополнительная диагностика подтвердила, что Metrics Server отсутствует полностью:
- `kubectl get apiservices v1beta1.metrics.k8s.io` — NotFound.
- `kubectl get deployment metrics-server -n kube-system` — NotFound.
- `kubectl get pods -n kube-system | grep metrics-server` — пустой вывод.

Решение: установить официальный Metrics Server. Наш кластер kind использует Kubernetes v1.37.0; официальная таблица совместимости Metrics Server указывает, что ветка 0.9.x поддерживает Kubernetes 1.34+. Для учебного локального кластера после установки может потребоваться `--kubelet-insecure-tls`, если kubelet serving certificates не доверены Metrics Server. Этот флаг отключает проверку CA и допустим только для локального тестового кластера, не для production.

Официальные инструкции:
- https://kubernetes-sigs.github.io/metrics-server/
- https://github.com/kubernetes-sigs/metrics-server/releases

Пока установка не выполнена.


### Metrics Server установлен и проверен — 06.12.2026

В кластере `kind-mlops` установлен официальный Metrics Server v0.9.1 из release manifest:

`https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.9.1/components.yaml`

Для локального kind добавлен аргумент `--kubelet-insecure-tls` в Deployment metrics-server. Это отключает проверку CA сертификата kubelet; использовать только в локальном учебном кластере, не в production.

Проверки пользователя:
- Deployment metrics-server успешно rolled out.
- Pod metrics-server: 1/1 Running.
- APIService `v1beta1.metrics.k8s.io`: `AVAILABLE=True`.
- `kubectl top nodes`: node `mlops-control-plane`, CPU 457m (11%), memory 987Mi (12%).
- `kubectl top pods -l app=inference`: обе реплики используют около 8m CPU и 50Mi memory.

Metrics API теперь работает. Наблюдаемые 8m на контейнер при request 100m соответствуют примерно 8% CPU utilization. Это текущая нагрузка в момент измерения, а не target HPA.

### HPA configuration decision

Создан `k8s/hpa.yaml`:
- target Deployment: `inference`;
- minReplicas: 2;
- maxReplicas: 3;
- CPU averageUtilization: 50%.

CPU utilization для HPA рассчитывается относительно CPU request контейнера. При request `100m`, target 50% соответствует ориентиру `50m` CPU на контейнер в среднем. Текущие 8m — около 8% от request, то есть ниже target.

Используем стандартное поведение HPA без кастомного `behavior` на первом эксперименте. По умолчанию scale-down имеет стабилизационное окно 300 секунд; поэтому после снятия нагрузки возвращение к двум репликам может занять несколько минут.

Следующий шаг: применить HPA и проверить его состояние/текущую метрику до генерации нагрузки:

```bash
kubectl apply -f k8s/hpa.yaml
kubectl get hpa
kubectl describe hpa inference
```

Важно: после того как HPA начнёт управлять числом реплик, не применять повторно `k8s/deployment.yaml` без необходимости: в нём явно указано `replicas: 2`, и `kubectl apply` может вернуть это значение, вмешавшись в масштабирование. Сам HPA всё равно будет поддерживать диапазон 2–3.


### HPA применён — начальное состояние — 06.12.2026

Пользователь применил `kubectl apply -f k8s/hpa.yaml`.

Вывод `kubectl get hpa`:
```text
NAME        REFERENCE              TARGETS       MINPODS   MAXPODS   REPLICAS
inference   Deployment/inference   cpu: 7%/50%   2         3         2
```

`kubectl describe hpa inference` подтвердил:
- `ScalingActive=True`, reason `ValidMetricFound`: HPA успешно получает и рассчитывает CPU utilization.
- `ScalingLimited=False`, reason `DesiredWithinRange`: расчётное количество реплик находится в разрешённом диапазоне.
- Deployment pods: 2 current / 2 desired.
- CPU: 7m / 100m request = 7%, target 50%.

`AbleToScale=True`, reason `ScaleDownStabilized` — это не ошибка. Контроллер сообщает, что учитывает недавние рекомендации масштабирования в рамках стабилизационной логики. При минимуме 2 реплики уменьшать Deployment ниже 2 всё равно нельзя.

Создан `k8s/hpa-load-generator.yaml`: временный Pod с 10 параллельными циклами POST-запросов к `http://inference:8000/v2/models/titanic/versions/1/infer`. Он использует тот же валидный двухстрочный payload, что и REST-тесты проекта. Pod будет работать до ручного удаления.

Следующий эксперимент:
1. `kubectl apply -f k8s/hpa-load-generator.yaml`.
2. Убедиться, что Pod load generator Running.
3. В отдельных терминалах наблюдать `kubectl get hpa inference -w`, `kubectl top pods -l app=inference` и `kubectl get pods -l app=inference -w`.
4. Дождаться роста CPU и проверки HPA на 3 реплики.
5. Остановить генератор: `kubectl delete -f k8s/hpa-load-generator.yaml`.
6. Дождаться возврата Deployment к 2 репликам. Учитывать стандартное окно стабилизации scale-down (около 5 минут).

Если 10 параллельных клиентов не создадут достаточную CPU-нагрузку, не считать тест проваленным: сначала измерить фактическую CPU utilization и затем увеличить конкурентность/интенсивность нагрузки.


### Первый HPA load test: scale-up подтверждён — 06.12.2026

Пользователь запустил генератор:

```bash
kubectl apply -f k8s/hpa-load-generator.yaml
```

Pod `inference-load-generator` перешёл в `Running`.

CPU под нагрузкой:
- При двух Pod: `319m` и `314m`.
- После создания третьего Pod: `199m`, `224m`, `196m`.

Так как CPU request каждого inference-контейнера равен `100m`, это соответствует примерно 319% и 314% utilization для двух Pod на первом замере; после scale-up среднее по трём Pod — около 206%.

Наблюдение `kubectl get hpa inference -w`:
```text
TARGETS       REPLICAS
174%/50%      2
316%/50%      3
206%/50%      3
185%/50%      3
150%/50%      3
184%/50%      3
150%/50%      3
22%/50%       3
6%/50%        3
```

Это подтверждает, что HPA увидел CPU выше target и масштабировал Deployment с 2 до 3 реплик (верхний предел HPA).

Пользователь удалил генератор:

```bash
kubectl delete -f k8s/hpa-load-generator.yaml
```

После снятия нагрузки CPU не упал мгновенно: промежуточный замер трёх Pod показал `110m`, `129m`, `211m`; затем HPA target снизился до 22%, а потом до 6%. При последнем показанном замере число реплик всё ещё было 3.

Это ожидаемо: стандартное окно стабилизации scale-down HPA — 300 секунд. Оно предотвращает быстрое колебание количества Pod. Но сам факт возврата к двум репликам пока не подтверждён.

Наблюдение пользователя по MacBook: температура поднялась примерно с 50°C до максимума около 70°C во время генерации нагрузки; после удаления генератора снизилась примерно до 56°C. Для короткого CPU-нагруженного эксперимента на MacBook Air это само по себе не выглядит необычным, если речь о показании температуры CPU/SoC; не следует путать его с температурой корпуса или аккумулятора. В дальнейшем запускать нагрузку короткими интервалами и прекращать тест, если температура продолжает быстро расти или система ведёт себя необычно.

Следующий шаг — проверить scale-down, не запускать генератор повторно:

```bash
kubectl get hpa inference -w
```

В другом терминале:

```bash
kubectl get pods -l app=inference -w
```

Дождаться, пока HPA покажет `2` реплики и Deployment будет иметь 2 Ready Pod. Если прошло больше 5 минут после устойчивого падения метрики, а реплик всё ещё 3, запросить `kubectl describe hpa inference` и `kubectl get deployment inference` для диагностики.


### Проверка scale-down спустя несколько минут — 06.12.2026

После удаления генератора пользователь повторно наблюдал HPA:
```text
inference   cpu: 6%/50%   2   3   3
inference   cpu: 7%/50%   2   3   3
```

Список Pod по-прежнему содержит три Ready-реплики. В этот момент автоматическое уменьшение ещё не произошло.

Важная временная деталь: последние высокие значения CPU/HPA были зафиксированы примерно на отметке AGE 4m30s, а новые наблюдения сделаны на AGE 7m25s и 8m1s. Следовательно, с последней высокой рекомендации могло пройти около 3.5 минут — меньше стандартного 300-секундного окна scale-down. Пока это не свидетельствует о неисправности HPA.

Следующий шаг: дать контроллеру ещё 2–3 минуты без нагрузки и снова проверить:

```bash
kubectl get hpa inference
kubectl get deployment inference
kubectl get pods -l app=inference
```

Если останется 3 реплики, запросить `kubectl describe hpa inference` и проверить поля `Deployment pods`, Conditions и Events. Scale-down пока не отмечать выполненным.


### Повторная проверка scale-down — HPA AGE 9m27s — 06.12.2026

Пользователь повторно проверил:

```text
HPA:        cpu 6%/50%, min 2, max 3, replicas 3
Deployment: 3/3 READY, 3/3 UP-TO-DATE, 3/3 AVAILABLE
Pods:       три Pod Running, Ready 1/1
```

Scale-down до двух реплик пока не произошёл. Сам по себе возраст HPA (9m27s) не показывает, сколько времени прошло с последней рекомендации контроллера на scale-up: окно стабилизации учитывает историю рекомендаций, а не возраст объекта HPA.

Следующий шаг — диагностировать фактическое желаемое число реплик и условия HPA:

```bash
kubectl describe hpa inference
kubectl get hpa inference -o yaml
```

В выводе проверить:
- `Deployment pods` в describe: current / desired;
- Conditions, особенно `AbleToScale` и reason/message;
- Events;
- `status.currentReplicas` и `status.desiredReplicas` в YAML;
- `spec.behavior`, если задано.

Пока не менять HPA и Deployment, не масштабировать вручную и не запускать генератор повторно. По текущему snapshot видно только, что текущих реплик три и CPU низкий; причину отсутствия scale-down без status/conditions установить нельзя.


### Scale-down завершён — 06.12.2026

Пользователь повторно проверил состояние после ожидания:

```text
HPA:        cpu 6%/50%, min 2, max 3, replicas 2
Deployment: 2/2 READY, 2/2 UP-TO-DATE, 2/2 AVAILABLE
Pods:       два Pod Running, Ready 1/1
```

Это подтверждает полный цикл по критерию дополнительного балла:
- под нагрузкой: 2 → 3 реплики;
- после удаления генератора и стабилизации: 3 → 2 реплики;
- HPA удерживает заданные границы minReplicas=2 и maxReplicas=3.

**Результат: дополнительный балл за HPA реализован и проверен экспериментально.** Временный Pod генератора удалён. Манифест `k8s/hpa-load-generator.yaml` оставлен в репозитории как воспроизводимый сценарий теста.
