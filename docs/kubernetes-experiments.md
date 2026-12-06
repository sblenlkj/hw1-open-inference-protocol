# Kubernetes experiments

Рабочий журнал изучения Kubernetes и выполнения Homework 2 курса MLOps.

Документ фиксирует не только команды, но и смысл действий, наблюдаемое поведение кластера и выводы. Это учебный журнал, а не нормативная документация Kubernetes: версии и результаты относятся к текущему локальному окружению.

## Цель Homework 2

Развернуть REST inference-сервис из Homework 1 в Kubernetes и изучить управление его жизненным циклом.

Обязательная часть:
1. Deployment с двумя репликами, `requests` и `limits`.
2. ClusterIP Service и доступ через Kubernetes DNS.
3. ConfigMap для конфигурации модели.
4. PersistentVolumeClaim и Job для загрузки модели в общий том.
5. Readiness и liveness probes.

Дополнительные задания: Rolling Update и rollback, Horizontal Pod Autoscaler, база признаков с Secret.

Манифесты задания будем хранить в `k8s/`. Здесь записываем ход экспериментов и объяснения.

---

## 1. Локальная среда и выбор kind

### 1.1. Исходное состояние

Перед созданием нового кластера проверили окружение:

| Компонент | Версия / состояние |
|---|---|
| Компьютер | macOS, Apple Silicon, arm64 |
| Docker CLI | 24.0.2 |
| kubectl | v1.37.0 |
| kind | v0.33.0 |
| Minikube | установлен, но остановлен |
| Активный context до эксперимента | `minikube` |

В локальном Docker хранились два образа сервиса:

| Образ | Размер | Решение |
|---|---:|---|
| `inference-server:hw1-final` | 317 MB | Используем для Homework 2 |
| `inference-server:local` | 334 MB | Старый образ, не используем |

Пересобирать образ на этом этапе не требовалось: `hw1-final` — сборка после завершения Homework 1 и разделения production- и экспериментальных gRPC-зависимостей.

### 1.2. Почему выбрали kind

На занятиях преподаватель использовал **kind (Kubernetes IN Docker)**. Ранее мы практиковались с Minikube, но для Homework 2 решили использовать kind, чтобы приблизить локальное окружение к демонстрации преподавателя.

Оба инструмента создают локальный Kubernetes-кластер. Kubernetes-манифесты Deployment, Service, ConfigMap и другие не зависят от выбора kind или Minikube.

Ключевое различие для нашего сценария:
- Minikube управляет локальным Kubernetes-кластером через собственный механизм запуска.
- kind запускает Kubernetes Node в Docker-контейнерах.

Docker Desktop предоставляет контейнерную среду для Node kind. Внутри Kubernetes Node используется containerd. Docker CLI и containerd внутри Node имеют разные хранилища образов: образ, собранный командой `docker build`, нужно отдельно передать в kind командой `kind load docker-image`.

Minikube не удаляли. Его кластер остановлен, а его context оставлен в kubeconfig.

### 1.3. Создание кластера

Выполнена команда:

```bash
kind create cluster --name mlops
```

kind сообщил, что использует Node image:

```text
kindest/node:v1.37.0
```

Также были выполнены этапы:
- подготовка Node;
- запись конфигурации;
- запуск control-plane;
- установка CNI;
- установка StorageClass;
- переключение kubectl context на `kind-mlops`.

Важно: `kindest/node:v1.37.0` — образ Kubernetes Node, а не образ нашего inference-приложения. Внутри Node находятся компоненты Kubernetes и container runtime.

### 1.4. Проверка кластера

После создания выполнили:

```bash
kubectl cluster-info --context kind-mlops
kubectl config get-contexts
kubectl config current-context
kubectl get nodes -o wide
```

Текущий context:

```text
kind-mlops
```

Список contexts:

```text
CURRENT   NAME         CLUSTER      AUTHINFO
*         kind-mlops   kind-mlops   kind-mlops
          minikube     minikube     minikube
```

Node:

```text
NAME                  STATUS   ROLES           VERSION
mlops-control-plane   Ready    control-plane   v1.37.0
```

Дополнительные наблюдения из `kubectl get nodes -o wide`:
- Node: `mlops-control-plane`;
- внутренний IP: `172.25.0.2`;
- ОС внутри Node: Debian GNU/Linux 13 (trixie);
- архитектура: arm64;
- container runtime: `containerd://2.3.4`.

Kubernetes control plane доступен через локальный endpoint, который kind вывел командой `kubectl cluster-info`. В этом запуске endpoint был `https://127.0.0.1:51823`; порт может отличаться при следующем создании кластера.

### 1.5. Что означает полученное состояние

**Node со статусом Ready** означает, что Kubernetes считает узел доступным для размещения и управления Pod. Это ещё не означает, что inference-приложение уже запущено: пока мы создали только кластер.

Основные компоненты, которые важно различать:
- **API Server** — точка входа для Kubernetes API. Команды kubectl отправляют запросы в API Server.
- **etcd** — хранилище состояния и конфигурации объектов кластера.
- **Scheduler** — выбирает Node для Pod, у которых ещё нет назначения.
- **Controller Manager** — запускает контроллеры, которые сопоставляют фактическое состояние с желаемым.
- **kubelet** — агент на каждом Node, который обеспечивает выполнение назначенных ему Pod.
- **Container Runtime** — непосредственно запускает контейнеры. В нашем Node это containerd.
- **CNI** — механизм сетевого взаимодействия Pod.
- **CoreDNS** — DNS внутри кластера, в частности для обнаружения Kubernetes Services.

При `kubectl apply -f deployment.yaml` kubectl не запускает контейнер напрямую. Он отправляет декларативное описание объекта в API Server. Затем контроллеры создают и поддерживают нужные объекты, Scheduler назначает Pod на Node, а kubelet через container runtime обеспечивает запуск контейнеров.

### 1.6. Текущее состояние после эксперимента

- [x] kind установлен.
- [x] Создан кластер `mlops`.
- [x] Kubernetes context `kind-mlops` активен.
- [x] Node `mlops-control-plane` имеет статус Ready.
- [x] Minikube сохранён и не удалён.
- [x] Образ `inference-server:hw1-final` загружен внутрь kind.
- [x] Deployment inference-сервиса создан, две реплики работают.
- [x] Service `inference` создан и проверен.
- [ ] ConfigMap, PVC и Job ещё не созданы.

---

## 2. Следующий эксперимент: первый Deployment

Следующий шаг — передать локальный Docker image в хранилище образов kind:

```bash
kind load docker-image inference-server:hw1-final --name mlops
```

Затем проверить, что образ доступен в Node, и создать минимальный Deployment с двумя репликами.

В первом эксперименте намеренно не будем сразу добавлять Service, ConfigMap, PVC, Job и probes. Сначала изолированно изучим цепочку:

```text
Deployment
  -> ReplicaSet
      -> Pod
          -> Container
```

Проверим, как Kubernetes создаёт реплики и восстанавливает их количество после удаления одного Pod. После этого будем добавлять остальные ресурсы по одному.

---

## Как вести этот журнал дальше

Для каждого следующего эксперимента фиксировать:
1. **Задача** — какую возможность Kubernetes проверяем.
2. **Теория** — назначение объекта и его связь с другими объектами.
3. **Команды и манифесты** — что именно запускали.
4. **Наблюдения** — фактический вывод kubectl и поведение системы.
5. **Выводы и ограничения** — что поняли, какие нюансы обнаружили.
6. **Статус Homework 2** — какое требование задания этим закрывается.

Не отмечать действие выполненным, пока оно не подтверждено результатом команды или проверкой.

## 3. Первый Deployment: две реплики inference-сервиса

### 3.1. Передача образа в kind

Пользователь выполнил загрузку локального Docker-образа в Node kind командой:

```bash
kind load docker-image inference-server:hw1-final --name mlops
```

Эта команда переносит образ из локального Docker image store в image store containerd внутри Node kind. Это нужно, потому что Docker Desktop и containerd внутри Node не используют общее хранилище образов.

В Deployment указываем `imagePullPolicy: IfNotPresent`: kubelet сначала использует уже загруженный локально образ и не пытается скачивать его из registry, если он присутствует в Node.

Проверить наличие образа внутри Node можно так:

```bash
docker exec mlops-control-plane crictl images | grep inference-server
```

### 3.2. Первый манифест

Создан файл `k8s/deployment.yaml`. Он описывает Deployment с именем `inference` и двумя репликами.

Ключевые поля:

- `apiVersion: apps/v1` — API-группа и версия Kubernetes API для Deployment.
- `kind: Deployment` — тип создаваемого объекта.
- `metadata.name: inference` — имя объекта, требуемое заданием.
- `spec.replicas: 2` — желаемое количество Pod.
- `selector.matchLabels` — правило, по которому Deployment находит принадлежащие ему Pod.
- `template` — шаблон, из которого ReplicaSet создаёт Pod.
- `template.metadata.labels` — метки новых Pod; они должны соответствовать selector.
- `containers[].image` — зафиксированный тег `inference-server:hw1-final`, а не плавающий `latest`.
- `imagePullPolicy: IfNotPresent` — использовать уже имеющийся на Node образ, если он найден.
- `containerPort: 8000` — документирует порт приложения внутри контейнера; сам по себе не публикует порт наружу.
- `resources.requests` — ресурсы, учитываемые Scheduler при размещении Pod.
- `resources.limits` — верхние ограничения контейнера.

На первом этапе выбраны следующие ресурсы на одну реплику:

| Ресурс | Request | Limit |
|---|---:|---:|
| CPU | 100m (0,1 CPU) | 1 CPU |
| Memory | 256Mi | 1Gi |

Для двух Pod суммарные requests составляют 200m CPU и 512Mi памяти. Limits применяются к каждому контейнеру отдельно. Это начальные значения для учебного запуска; при необходимости их скорректируем по фактическому потреблению и доступным ресурсам Docker Desktop.

### 3.3. Почему модель пока остаётся внутри образа

В текущем Homework 1 Dockerfile копирует модель в `/app/models`. Настройки приложения по умолчанию указывают на `models/titanic.onnx`, а `PROJECT_ROOT` в приложении соответствует `/app`. Поэтому текущий образ может запуститься без ConfigMap и PVC.

Это намеренно промежуточный этап. По пунктам 3–4 Homework 2 мы позже изменим конфигурацию: `MODEL_NAME` и `MODEL_PATH` придут из ConfigMap, а сама модель будет загружаться Job на PVC. Обе реплики будут монтировать PVC read-only. Тогда модель перестанет быть частью Docker image.

### 3.4. Применение и наблюдение

Следующие команды применяют манифест и позволяют наблюдать за созданными объектами:

```bash
kubectl apply -f k8s/deployment.yaml
kubectl get deployments
kubectl get replicasets
kubectl get pods -o wide
kubectl describe deployment inference
```

Ожидаемая цепочка объектов:

```text
Deployment/inference
  -> ReplicaSet
      -> Pod
      -> Pod
          -> Container inference-server
```

Успешное создание Deployment ещё не означает, что приложение готово. Нужно отдельно проверить статус Pod и логи приложения.

Проверки:

```bash
kubectl rollout status deployment/inference
kubectl get pods -l app=inference
kubectl logs deployment/inference
```

Проверить поведение при удалении одной реплики:

```bash
kubectl get pods -l app=inference
kubectl delete pod <имя-одного-pod>
kubectl get pods -l app=inference -w
```

ReplicaSet отвечает за поддержание нужного количества Pod. После удаления одного Pod он обнаруживает, что фактическое количество меньше двух, и создаёт замену. Имя нового Pod будет другим: Pod — заменяемый объект, а Deployment/ReplicaSet поддерживают желаемое количество экземпляров.

### 3.5. Статус эксперимента

- [x] Пользователь сообщил, что загрузил `inference-server:hw1-final` в kind.
- [x] Создан `k8s/deployment.yaml` с двумя репликами, зафиксированным тегом образа и CPU/RAM requests и limits.
- [x] Проверено наличие образа в containerd Node.
- [x] Deployment применён к кластеру.
- [x] Обе реплики перешли в Ready.
- [x] Проверена доступность inference через port-forward и Service.
- [x] Проверено автоматическое восстановление Pod после удаления.


### 3.6. Фактический результат первого запуска

Пользователь загрузил образ и подтвердил его наличие внутри Node:

```bash
kind load docker-image inference-server:hw1-final --name mlops
docker exec mlops-control-plane crictl images | grep inference-server
```

В containerd Node обнаружен образ:

```text
docker.io/library/inference-server   hw1-final   6aa16df2923c
```

Затем применён манифест:

```bash
kubectl apply -f k8s/deployment.yaml
```

Результат:

```text
deployment.apps/inference created
```

Состояние Deployment:

```text
NAME        READY   UP-TO-DATE   AVAILABLE
inference   2/2     2            2
```

Создан один ReplicaSet:

```text
NAME                   DESIRED   CURRENT   READY
inference-68869b4ffc   2         2         2
```

Два Pod успешно запущены на одном Node:

```text
NAME                         READY   STATUS    RESTARTS   IP
inference-68869b4ffc-jjmjl   1/1     Running   0          10.244.0.6
inference-68869b4ffc-wz7nt   1/1     Running   0          10.244.0.5
```

Команда `kubectl rollout status deployment/inference` подтвердила:

```text
deployment "inference" successfully rolled out
```

Таким образом, на данном этапе подтверждено, что Deployment создал два Pod из загруженного локального образа и оба контейнера запустились без рестартов.

### 3.7. Эксперимент: удаление Pod и самовосстановление

До удаления было две реплики:

```text
inference-68869b4ffc-jjmjl
inference-68869b4ffc-wz7nt
```

Удалили первый Pod вручную:

```bash
kubectl delete pod inference-68869b4ffc-jjmjl
```

ReplicaSet обнаружил, что количество Pod стало меньше желаемого (`replicas: 2`), и создал замену:

```text
inference-68869b4ffc-dt5j9
inference-68869b4ffc-wz7nt
```

Новый Pod получил другое имя и был запущен. В конце наблюдения обе реплики имели статус `1/1 Running`, число рестартов — 0.

**Вывод:** Deployment не «оживляет» удалённый Pod. Он управляет ReplicaSet, а ReplicaSet создаёт новый Pod, чтобы восстановить желаемое количество реплик. Pod — заменяемый объект; его имя и IP могут измениться. Стабильную точку доступа к репликам позже предоставит Service.

**Уточнение про Ready:** в этом первом манифесте ещё нет readinessProbe. Поэтому отображаемое `1/1 Ready` означает, что контейнер запущен и Kubernetes считает его готовым по умолчанию. Это пока не проверка HTTP endpoint. Настоящую проверку готовности приложения добавим отдельным пунктом Homework 2.

### 3.8. Статус эксперимента после проверки

- [x] Образ `inference-server:hw1-final` загружен в kind и обнаружен через containerd.
- [x] Deployment `inference` применён.
- [x] Создан ReplicaSet с двумя желаемыми репликами.
- [x] Два Pod запущены на Node `mlops-control-plane`.
- [x] Rollout завершился успешно.
- [x] Удаление Pod привело к автоматическому созданию замены.
- [x] Проверен HTTP inference через port-forward к Deployment.
- [ ] Добавлены readinessProbe и livenessProbe.
- [x] Настроен ClusterIP Service для стабильного доступа к репликам.

---

## 4. Проверка HTTP inference до создания Service

На этом этапе Service ещё не был создан, поэтому для первой локальной проверки использовали временный port-forward к Deployment:

```bash
kubectl port-forward deployment/inference 8000:8000
```

В другом терминале проверить метаданные:

```bash
curl -i http://localhost:8000/v2/models/titanic
```

И выполнить inference-запрос из сохранённого примера Homework 1. Это проверит, что приложение действительно обслуживает HTTP-запросы в Kubernetes Pod, а не только успешно стартует.

Port-forward — диагностический туннель для локальной проверки, а не постоянный способ публикации сервиса. Следующим шагом создадим ClusterIP Service и проверим доступ к нему по DNS из отдельного Pod.


### 4.1. Проверка приложения через port-forward

Пользователь запустил:

```bash
kubectl port-forward deployment/inference 8000:8000
```

kubectl вывел:

```text
Forwarding from 127.0.0.1:8000 -> 8000
Forwarding from [::1]:8000 -> 8000
```

Оба HTTP-запроса успешно завершились с HTTP 200:

- `GET /v2/models/titanic` вернул метаданные модели `titanic`, версию `1`, входной тензор `input` и выходы `label` и `probabilities`.
- `POST /v2/models/titanic/versions/1/infer` с двумя строками входных данных вернул `label: [1, 0]` и два набора вероятностей.

Таким образом, проверено не только создание контейнеров: REST-приложение внутри Kubernetes Pod действительно обслуживает metadata и inference запросы.

### 4.2. Что именно делает kubectl port-forward

В команде:

```bash
kubectl port-forward deployment/inference 8000:8000
```

- `deployment/inference` — ресурс, по которому kubectl находит Pod, принадлежащий Deployment.
- первый `8000` — локальный порт на Mac (адреса loopback `127.0.0.1` и `::1`);
- второй `8000` — порт внутри выбранного Pod, на котором слушает приложение.

Важно: при указании Deployment kubectl выбирает **один Pod** этого Deployment и устанавливает туннель к нему. Это не Service и не балансировка нагрузки между двумя репликами. Оба curl-запроса в этом эксперименте прошли через один и тот же port-forward-сеанс к выбранному Pod.

`Handling connection for 8000` появляется для каждого входящего локального соединения. Две такие строки соответствуют двум curl-вызовам, а не двум Pod.

Port-forward не означает, что Mac напрямую обращается к Pod IP `10.244.0.5` или `10.244.0.6`. kubectl создаёт диагностический туннель через Kubernetes API к порту выбранного Pod. Поэтому в выводе отображается локальный loopback-адрес, а не Pod IP.

Для явного туннеля к конкретному Pod можно указать его имя:

```bash
kubectl port-forward pod/<pod-name> 8000:8000
```

Для другого локального порта, например 9000, при сохранении порта приложения 8000:

```bash
kubectl port-forward pod/<pod-name> 9000:8000
```

Это временный инструмент диагностики. Он не создаёт постоянный адрес внутри кластера, не публикует приложение для других Pod и не обеспечивает распределение трафика. Для стабильного доступа к репликам далее создадим Service типа ClusterIP.

### 4.3. Статус проверки приложения

- [x] Port-forward к Deployment запущен.
- [x] GET метаданных модели вернул HTTP 200.
- [x] POST inference вернул HTTP 200 и ожидаемую структуру ответа.
- [x] Установлено, что port-forward к Deployment направляет трафик в один выбранный Pod, а не балансирует между репликами.
- [x] Создан ClusterIP Service и проверен доступ через Service DNS.


## 5. Service: стабильная точка доступа к репликам

### 5.1. Зачем нужен Service

У каждого Pod есть собственный IP-адрес. В нашем запуске это были `10.244.0.5` и `10.244.0.6`. Pod эфемерны: после пересоздания новый Pod может получить другой IP. Поэтому клиентам не следует хранить адреса Pod напрямую.

Service предоставляет стабильную виртуальную точку доступа к набору Pod. Он находит подходящие Pod по labels selector и направляет сетевые соединения на их IP и порт. При замене Pod список endpoints обновляется автоматически.

Для задания нужен Service типа `ClusterIP`: он доступен изнутри Kubernetes-кластера, но сам по себе не публикует приложение напрямую во внешнюю сеть.

### 5.2. Манифест `k8s/service.yaml`

Создан Service с требуемым именем `inference`:

```yaml
apiVersion: v1
kind: Service

metadata:
  name: inference
  labels:
    app: inference

spec:
  type: ClusterIP

  selector:
    app: inference

  ports:
    - name: http
      protocol: TCP
      port: 8000
      targetPort: http
```

Разбор ключевых полей:

- `apiVersion: v1` — Service относится к базовой группе Kubernetes API.
- `kind: Service` — создаваемый тип объекта.
- `metadata.name: inference` — имя Service, требуемое заданием.
- `type: ClusterIP` — внутренний виртуальный IP, доступный внутри кластера.
- `selector.app: inference` — Service выбирает Pod с label `app: inference`. Этот label уже задан в шаблоне Pod в Deployment.
- `ports[].port: 8000` — порт, на котором Service принимает соединения.
- `ports[].targetPort: http` — порт контейнера назначения. Здесь указано имя порта `http`, объявленное ранее в Deployment у `containerPort: 8000`.
- `protocol: TCP` — транспортный протокол.

Важно различать `port` и `targetPort`: клиент обращается к Service на `port`, а Service перенаправляет соединение на `targetPort` подходящего Pod. В нашем случае оба численно соответствуют 8000, но это разные уровни сетевой адресации.

### 5.3. Применение и проверка

Применить манифест:

```bash
kubectl apply -f k8s/service.yaml
```

Посмотреть Service:

```bash
kubectl get service inference
kubectl describe service inference
```

Проверить, какие Pod выбраны Service:

```bash
kubectl get pods -l app=inference --show-labels
kubectl get endpoints inference
kubectl get endpointslices -l kubernetes.io/service-name=inference
```

Ожидаем, что endpoints Service будут содержать IP обоих готовых Pod и порт 8000. Если endpoints пусты, в первую очередь проверяем совпадение selector Service с labels Pod и готовность Pod.

### 5.4. Проверка Service DNS из отдельного Pod

Внутри кластера Service доступен по DNS-имени. Для Service `inference` в namespace `default` короткое имя — `inference`; полное DNS-имя — `inference.default.svc.cluster.local`.

Проверку DNS и HTTP нужно выполнить из отдельного Pod, а не с Mac. Например, можно запустить временный curl-контейнер:

```bash
kubectl run curl-test \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --command -- sleep 3600
```

Дождаться запуска:

```bash
kubectl wait --for=condition=Ready pod/curl-test --timeout=90s
```

Проверить DNS и metadata endpoint:

```bash
kubectl exec curl-test -- curl -i http://inference:8000/v2/models/titanic
```

Проверить inference можно тем же JSON-запросом Homework 1, передав его через `curl --data-binary` или файл, доступный внутри тестового Pod. После проверки временный Pod удалить:

```bash
kubectl delete pod curl-test
```

Образ curl-test — отдельный диагностический инструмент; он не является частью приложения или его Deployment. Если кластер не может скачать этот образ из registry, это отдельная проблема загрузки диагностического образа, а не доказательство неисправности Service.

### 5.5. Отличие Service от port-forward

- `kubectl port-forward deployment/inference 8000:8000` создаёт временный туннель с Mac к одному выбранному Pod.
- ClusterIP Service предоставляет стабильную точку доступа внутри кластера и выбирает Pod по selector.
- DNS-имя Service позволяет клиентам обращаться к нему по имени, не зная IP Service или IP отдельных Pod.

Для локальной диагностики Service с Mac можно использовать `kubectl port-forward service/inference 8000:8000`, но это всё ещё port-forward. Проверка требования задания «доступ по DNS из отдельного Pod» должна выполняться именно из другого Pod внутри кластера.

### 5.6. Статус Service

- [x] Создан файл `k8s/service.yaml` с именем Service `inference`.
- [x] В манифесте указан тип ClusterIP.
- [x] Selector согласован с label Pod `app: inference`.
- [x] Service port 8000 направляется на именованный container port `http`.
- [x] Service применён к кластеру.
- [x] Проверены ClusterIP и endpoints обоих Pod.
- [x] Проверен DNS и metadata endpoint из отдельного Pod.
- [x] Проверен inference через Service из отдельного Pod.


### 5.7. Фактический результат Service и DNS-проверки

Пользователь применил Service:

```bash
kubectl apply -f k8s/service.yaml
```

Kubernetes создал объект:

```text
service/inference created
```

Полученный Service:

```text
NAME        TYPE        CLUSTER-IP      PORT(S)
inference   ClusterIP   10.96.131.219   8000/TCP
```

Это виртуальный ClusterIP Service внутри кластера. Внешний IP не назначен, что ожидаемо для типа ClusterIP.

Проверка EndpointSlice:

```text
NAME              ADDRESSTYPE   PORTS   ENDPOINTS
inference-m9rv2   IPv4          8000    10.244.0.5,10.244.0.7
```

Service обнаружил два Pod по selector `app: inference` и направляет соединения на их порт 8000. Адрес `10.244.0.7` отличается от первоначального списка Pod: ранее один Pod был удалён и заменён ReplicaSet. Это наглядно показывает, что Service использует актуальный набор Pod, а не сохранённые вручную IP.

Команда `kubectl get endpoints inference` тоже показала оба адреса, но Kubernetes вывел предупреждение: ресурс core/v1 Endpoints deprecated начиная с Kubernetes 1.33. Для дальнейших проверок предпочитаем EndpointSlice:

```bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=inference
```

### 5.8. Проверка DNS и HTTP из отдельного Pod

Создан временный диагностический Pod:

```bash
kubectl run curl-test \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --command -- sleep 3600
```

Pod перешёл в Ready. Из него выполнен запрос:

```bash
kubectl exec curl-test -- \
  curl -i http://inference:8000/v2/models/titanic
```

Получен HTTP 200 и metadata модели:

- name: `titanic`;
- versions: `["1"]`;
- platform: `onnx_onnxv1`;
- input: `input`, FP32, shape `[-1, 6]`;
- outputs: `label` (INT64) и `probabilities` (FP32).

Затем из того же Pod выполнен inference-запрос:

```bash
kubectl exec curl-test -- curl -i \
  -X POST http://inference:8000/v2/models/titanic/versions/1/infer \
  -H 'Content-Type: application/json' \
  -d '{
    "id": "k8s-service-test",
    "inputs": [{
      "name": "input",
      "shape": [2, 6],
      "datatype": "FP32",
      "data": [
        [1, 29, 0, 0, 100, 0],
        [3, 30, 0, 0, 8, 1]
      ]
    }]
  }'
```

Получен HTTP 200. Ответ содержал `model_name: titanic`, `model_version: 1`, request id `k8s-service-test`, labels `[1, 0]` и probabilities.

Это подтверждает сразу несколько вещей:

1. DNS-имя `inference` разрешается внутри namespace `default`.
2. Service принимает соединение на порту 8000.
3. Его selector находит Pod приложения.
4. Запрос проходит через Service к приложению и inference выполняется успешно.

Временный Pod удалён командой `kubectl delete pod curl-test`.

### 5.9. Статус Service после эксперимента

- [x] Service `inference` создан с типом ClusterIP.
- [x] ClusterIP назначен: `10.96.131.219`.
- [x] EndpointSlice содержит два адреса Pod на порту 8000.
- [x] Подтверждено, что Service видит заменённый Pod после предыдущего эксперимента с удалением.
- [x] DNS-имя `inference` успешно использовано из отдельного Pod.
- [x] Metadata endpoint вернул HTTP 200 из отдельного Pod.
- [x] Inference endpoint вернул HTTP 200 из отдельного Pod.
- [x] Временный диагностический Pod удалён.

**Вывод по пункту 2 Homework 2:** ClusterIP Service создан; доступ к нему по DNS из отдельного Pod и inference-запрос проверены. Отдельно через port-forward ранее проверялись metadata и inference с Mac.


## 6. ConfigMap: внешняя конфигурация модели

### 6.1. Что требует задание

В пункте 3 Homework 2 требуется передать через ConfigMap две настройки:

- `MODEL_NAME` — имя модели, которое сервис возвращает в metadata;
- `MODEL_PATH` — путь, по которому сервис загружает модель.

Проверяющий скрипт должен иметь возможность изменить имя модели в ConfigMap, перезапустить Pod и увидеть новое имя в metadata. Поэтому недостаточно создать ConfigMap: Deployment должен передать его значения в контейнер, а Python-приложение должно прочитать соответствующие environment variables.

### 6.2. Что обнаружили в существующем приложении

До изменений `core/settings.py` содержал обычный frozen dataclass `Settings` с default values:

- `model_name = "titanic"`;
- `model_path = "models/titanic.onnx"`.

В конце модуля создавался singleton `settings = Settings()`. Чтения переменных окружения не было.

В `main.py` lifespan уже использовал настройки правильно:

```python
model_path = PROJECT_ROOT / settings.model_path
runtime = ModelRuntime(model_path)
runtime.load()
app.state.model_runtime = runtime
```

То есть модель загружается один раз при старте приложения. Менять lifecycle и ModelRuntime для ConfigMap не требуется.

В `api/dependencies.py` функция `get_settings()` возвращает общий объект `settings`, а REST endpoints используют его через FastAPI Dependency. В `api/v2.py` значение `settings.model_name` уже используется для проверки имени модели и формирования metadata. Поэтому API-обработчики тоже менять не нужно: достаточно правильно сформировать Settings при старте процесса.

### 6.3. Изменение Settings

Сохраняем существующий dataclass и добавляем фабричный метод `from_env()`:

```python
import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    # существующие настройки и defaults

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        return cls(
            model_name=os.getenv("MODEL_NAME", defaults.model_name),
            model_path=os.getenv("MODEL_PATH", defaults.model_path),
        )


settings = Settings.from_env()
```

Это не новая зависимость и не Pydantic BaseSettings. Метод читает только две настройки, которые по заданию должны приходить из ConfigMap; остальные параметры сохраняют существующие defaults.

Singleton `settings` создаётся при импорте модуля. Это подходит для Kubernetes environment variables: kubelet передаёт переменные контейнеру до старта процесса, после чего приложение один раз читает их при импорте Settings.

Изменение ConfigMap не меняет environment variables уже работающего процесса. После изменения ConfigMap нужно пересоздать Pod, например командой `kubectl rollout restart deployment/inference`, чтобы новые контейнеры получили обновлённые значения.

### 6.4. Текущий путь модели и будущий PVC

В Dockerfile Homework 1 модель копируется в `/app/models`. В `main.py`:

```python
PROJECT_ROOT = Path(__file__).resolve().parents[2]
model_path = PROJECT_ROOT / settings.model_path
```

В контейнере `PROJECT_ROOT` равен `/app`. Поэтому для текущего промежуточного этапа ConfigMap задаёт абсолютный путь:

```text
MODEL_PATH=/app/models/titanic.onnx
```

Так приложение продолжает загружать модель из существующего Docker image, пока мы отдельно изучаем ConfigMap.

На следующем этапе, когда Job загрузит модель на PVC и Deployment смонтирует том, изменим значение на путь внутри mount point, например:

```text
MODEL_PATH=/models/titanic.onnx
```

Тогда модель будет читаться с PVC, а не из каталога, скопированного в image. Это намеренный переходный этап, не финальная схема Homework 2.

### 6.5. ConfigMap manifest

Создан файл `k8s/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap

metadata:
  name: inference-config

data:
  MODEL_NAME: "titanic"
  MODEL_PATH: "/app/models/titanic.onnx"
```

Имя `inference-config` соответствует заданию. Значения `data` — строки.

### 6.6. Подключение ConfigMap в Deployment

В `k8s/deployment.yaml` добавлены две environment variables, каждая получает значение из конкретного ключа ConfigMap:

```yaml
env:
  - name: MODEL_NAME
    valueFrom:
      configMapKeyRef:
        name: inference-config
        key: MODEL_NAME
  - name: MODEL_PATH
    valueFrom:
      configMapKeyRef:
        name: inference-config
        key: MODEL_PATH
```

Здесь важно различать имя переменной окружения и ключ ConfigMap. В нашем случае они совпадают, но это не обязательное требование Kubernetes.

ConfigMap должен существовать до создания Pod, которые ссылаются на него. Поэтому применяем сначала ConfigMap, затем Deployment.

### 6.7. Образ приложения и порядок проверки

Изменён Python-код, поэтому существующий образ `inference-server:hw1-final` не содержит метод `Settings.from_env()`. Не следует ожидать, что ConfigMap заработает с уже загруженным старым образом.

Создан тест `tests/rest/test_settings.py`, который проверяет defaults и чтение обеих переменных окружения. После локальных тестов нужно собрать новый, отдельно тегированный образ `inference-server:hw2-config` и загрузить его в kind. В `k8s/deployment.yaml` уже указан этот новый тег. Не перезаписываем тег Homework 1: отдельный тег позволяет однозначно понимать, какой код запущен. Пока новый образ не собран и не загружен, не применяем обновлённый Deployment: иначе Pod не найдёт локальный image `hw2-config`.

План проверки:

1. Запустить локальные тесты.
2. Собрать новый image с новым тегом и загрузить его в kind.
3. Обновить image tag в Deployment.
4. Применить ConfigMap.
5. Применить Deployment и дождаться rollout.
6. Проверить metadata: имя модели должно быть `titanic`.
7. Изменить `MODEL_NAME` в ConfigMap на тестовое имя, применить ConfigMap и перезапустить Deployment.
8. Проверить metadata по новому имени; прежнее имя должно перестать проходить проверку.
9. Вернуть `MODEL_NAME=titanic`, применить ConfigMap и снова перезапустить Deployment.

Проверки в кластере:

```bash
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl rollout status deployment/inference
kubectl exec deployment/inference -- printenv MODEL_NAME
kubectl exec deployment/inference -- printenv MODEL_PATH
```

После изменения ConfigMap:

```bash
kubectl apply -f k8s/configmap.yaml
kubectl rollout restart deployment/inference
kubectl rollout status deployment/inference
```

### 6.8. Текущий статус ConfigMap

- [x] Проверены Settings, lifespan, dependency и использование настроек в REST API.
- [x] В Settings добавлен `from_env()` для `MODEL_NAME` и `MODEL_PATH`.
- [x] Создан `k8s/configmap.yaml` с именем `inference-config`.
- [x] Deployment получает обе переменные через `configMapKeyRef`.
- [x] Добавлен тест defaults и чтения `MODEL_NAME` / `MODEL_PATH` в `tests/rest/test_settings.py`.
- [ ] Пройдены локальные тесты после изменения Settings.
- [ ] Собран и загружен новый image `inference-server:hw2-config`, содержащий изменения Python-кода.
- [ ] ConfigMap и обновлённый Deployment применены к кластеру.
- [ ] Подтверждена загрузка модели по `MODEL_PATH`.
- [ ] Подтверждено изменение model name в metadata после изменения ConfigMap и перезапуска Pod.
- [ ] Значение `MODEL_NAME=titanic` восстановлено после эксперимента.


### 6.9. Локальный pytest и решение по .env

Пользователь подтвердил, что локальный запуск pytest после добавления `Settings.from_env()` прошёл успешно.

Отдельно рассмотрели, нужно ли добавлять `python-dotenv` и файл `.env`. Для текущего задания это не требуется:

- Kubernetes ConfigMap передаёт environment variables контейнеру при создании Pod;
- Python читает их стандартным `os.getenv()`;
- `python-dotenv` нужен только если само приложение должно читать значения из файла `.env`;
- Docker при локальном запуске также может передать переменные через `--env-file`, не требуя python-dotenv внутри приложения.

Решение: не добавлять зависимость и не вводить `.env` в текущий workflow. Для локального запуска достаточно обычных environment variables, например:

```bash
MODEL_NAME=titanic MODEL_PATH=models/titanic.onnx \
  uv run inference-server
```

Это сохраняет единый механизм конфигурации через environment variables для локального запуска, Docker и Kubernetes. Секреты в дальнейшем следует передавать через Kubernetes Secret, а не ConfigMap или закоммиченный `.env`.

### 7. StorageClass: подготовка к PVC

Пользователь проверил StorageClass:

```text
NAME                 PROVISIONER             RECLAIMPOLICY   VOLUMEBINDINGMODE
standard (default)   rancher.io/local-path   Delete          WaitForFirstConsumer
```

Наблюдения:

- `standard` — StorageClass по умолчанию, поэтому PVC может запросить его, не указывая `storageClassName`.
- Provisioner `rancher.io/local-path` динамически создаёт локальное хранилище для PVC.
- `WaitForFirstConsumer` означает, что фактическое выделение и привязка volume откладываются до появления Pod-потребителя. Это позволяет учитывать размещение Pod при выборе места для локального тома.
- `reclaimPolicy: Delete` означает, что при удалении PVC связанный динамически созданный PV и его backing storage могут быть удалены. Не удалять PVC до окончания экспериментов, если нужно сохранить загруженную модель.

Для нашего одновузлового kind-кластера local-path подходит для учебного задания. Это локальное хранилище Node, а не отказоустойчивое сетевое хранилище: потеря или пересоздание Node может привести к потере данных.

Планируемая схема доступа:

- Job `model-download` монтирует PVC для записи и сохраняет модель в `/models/titanic.onnx`.
- Deployment `inference` монтирует тот же PVC с `readOnly: true` в обе реплики.
- `ReadWriteOnce` ограничивает подключение тома режимом read-write на одном Node, а не обязательно одним Pod. В нашем одновузловом кластере Job и обе реплики могут использовать один PVC; приложение получает read-only mount на уровне volumeMount.

Перед созданием PVC нужно выбрать разумный request размера. Сам файл модели в репозитории очень небольшой (435 bytes по текущему файлу), поэтому для задания достаточно небольшого PVC; размер выберем с запасом, например 100Mi.

### 7.1. Статус подготовки хранилища

- [x] StorageClass `standard` обнаружен.
- [x] Подтверждён provisioner `rancher.io/local-path`.
- [x] Учтён режим `WaitForFirstConsumer`.
- [x] Учтено поведение `reclaimPolicy: Delete`.
- [x] Создан PVC `inference-data`.
- [x] Создан Job `model-download`.
- [x] Проверено наличие файла модели по логам Job.
- [x] PVC смонтирован read-only в обе реплики Deployment.
- [ ] Проверено выполнение inference с модели на PVC.


### 7.2. Первый PVC manifest

Создан файл `k8s/pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim

metadata:
  name: inference-data

spec:
  accessModes:
    - ReadWriteOnce

  resources:
    requests:
      storage: 100Mi
```

`storageClassName` намеренно не указан: Kubernetes использует StorageClass по умолчанию (`standard`). Запрошено 100Mi — небольшой объём с запасом для текущей модели и учебного эксперимента.

PVC создан как отдельный шаг. Пока он ещё не применён к кластеру; фактическое выделение local-path volume при `WaitForFirstConsumer` может произойти только после создания Pod, который использует claim.

Следующая последовательность: применить PVC, создать Job-потребитель, дождаться успешной загрузки и проверить содержимое тома. Только после этого подключать его к Deployment.

- [x] Создан файл `k8s/pvc.yaml`.
- [x] PVC применён и перешёл в Bound.


### 7.3. Фактическое состояние PVC

После `kubectl apply -f k8s/pvc.yaml` создан claim `inference-data`. Команды `kubectl get pvc` и `kubectl describe pvc inference-data` показали статус Pending, StorageClass standard, Used By: <none> и событие WaitForFirstConsumer. Это ожидаемо: provisioner ещё не выделил PV, поскольку нет Pod-потребителя.

## 8. Job: загрузка модели на PVC

Создан `k8s/job.yaml` с именем `model-download` (batch/v1). Job создаёт Pod, который монтирует claim inference-data в /models для записи и скачивает ONNX-файл из того же URL Hugging Face, что и scripts/download_model.py.

Используем уже проверенный диагностический образ curlimages/curl:8.12.1. Shell запускается с -e (остановка при ошибке) и -c (выполнение переданного сценария). curl следует редиректам, проверяет HTTP-ошибки, ограничивает время запроса и повторяет временно неудачные попытки. Скачивание идёт во временный файл, проверяется его ненулевой размер, затем файл переименовывается в titanic.onnx в пределах того же тома. Это предотвращает появление частично скачанного файла под финальным именем, но не проверяет контрольную сумму или валидность ONNX.

restartPolicy: Never означает, что kubelet не перезапускает завершившийся контейнер в том же Pod. Job controller может создавать новые Pod при неудаче; backoffLimit: 3 ограничивает повторные попытки. Успешный exit code 0 приводит к завершению Job.

Проверки:

```bash
kubectl apply -f k8s/job.yaml
kubectl get pvc
kubectl get pv
kubectl get pods -l job-name=model-download
kubectl wait --for=condition=complete job/model-download --timeout=180s
kubectl logs job/model-download
```

Если Job не завершится, проверить describe job/model-download и логи его Pod. Возможные причины: доступ к Hugging Face, права записи на том, загрузка образа. PVC не удалять для повторной диагностики.

- [x] PVC применён, подтверждён ожидаемый Pending до появления потребителя.
- [x] Создан манифест Job.
- [x] Job применён и завершён.
- [x] PVC перешёл в Bound, PV создан динамически.
- [x] Файл модели подтверждён по логам Job.
- [x] Deployment подключён к PVC read-only.

Пока не меняем работающий Deployment и Dockerfile: сначала проверяем отдельный этап загрузки модели. Позже потребуется учесть запуск всех манифестов в чистом namespace, когда Job и Deployment могут стартовать одновременно.


### 8.1. Фактический результат Job и PVC

Пользователь применил `k8s/job.yaml`. Первый моментальный вывод `kubectl get jobs` показал `Running`, а Pod уже отображался как `Completed`; это был переходный момент между завершением Pod и обновлением статуса Job controller. Команда ожидания подтвердила успешное завершение:

```bash
kubectl wait --for=condition=complete job/model-download --timeout=180s
```

Результат: `job.batch/model-download condition met`.

PVC перешёл в `Bound`:

```text
inference-data   Bound   pvc-3388554a-dd08-4c8b-9e42-d08f988b1e14   100Mi   RWO   standard
```

Динамически создан PV:

```text
pvc-3388554a-dd08-4c8b-9e42-d08f988b1e14   100Mi   RWO   Delete   Bound   default/inference-data   standard
```

Pod загрузчика `model-download-b4prt` завершился со статусом `Completed`, без рестартов. Логи Job:

```text
-rw-r--r-- 1 curl_user curl_group 435 Dec 6 15:22 /models/titanic.onnx
```

Локальный файл `models/titanic.onnx` в репозитории также имеет размер 435 bytes. Job использовал тот же Hugging Face URL, что и `scripts/download_model.py`. Совпадение размера и источника подтверждает ожидаемый результат загрузки, но не является криптографической проверкой совпадения содержимого.

### 8.2. Перевод Deployment на модель с PVC

После успешной загрузки обновлены конфигурационные файлы:

1. В `k8s/configmap.yaml` значение `MODEL_PATH` изменено на `/models/titanic.onnx`.
2. В `k8s/deployment.yaml` добавлен volume `model-storage`, ссылающийся на PVC `inference-data`.
3. Обе реплики монтируют volume в `/models` с `readOnly: true`.
4. В `Dockerfile` удалён `COPY models ./models`.
5. В `.dockerignore` добавлена папка `models/`, чтобы модель не попадала в build context.

Теперь Docker image содержит приложение и зависимости, а ONNX-файл поставляется отдельно через PVC. Абсолютный `MODEL_PATH=/models/titanic.onnx` не зависит от `PROJECT_ROOT`: при вычислении `PROJECT_ROOT / settings.model_path` абсолютный правый путь остаётся абсолютным.

### 8.3. Readiness и liveness probes

В `k8s/deployment.yaml` также добавлены две HTTP probes, опирающиеся на существующие endpoints приложения:

- readiness: `GET /v2/health/ready` — возвращает 503, пока `ModelRuntime.is_loaded == False`, и 200 после загрузки модели;
- liveness: `GET /v2/health/live` — проверяет, что HTTP-приложение отвечает.

Readiness определяет, можно ли направлять трафик на Pod. Liveness определяет, следует ли Kubernetes перезапустить контейнер при неработоспособности приложения. Это разные проверки, поэтому они используют разные endpoints.

Настройки сейчас: readiness initialDelay 5s / period 5s / timeout 2s / failureThreshold 3; liveness initialDelay 10s / period 10s / timeout 2s / failureThreshold 3.

### 8.4. Следующий порядок действий

Поскольку Dockerfile изменён и модель исключена из build context, нужно собрать новый образ `inference-server:hw2-config` и загрузить его в kind. Затем применить ConfigMap и Deployment (PVC и Job уже созданы и завершены):

```bash
uv export --frozen --no-dev --no-emit-project -o requirements.txt
docker build -t inference-server:hw2-config .
kind load docker-image inference-server:hw2-config --name mlops
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl rollout status deployment/inference
```

После rollout проверить:

```bash
kubectl get pods -l app=inference
kubectl describe pods -l app=inference
kubectl get endpointslices -l kubernetes.io/service-name=inference
kubectl port-forward service/inference 8000:8000
```

Затем выполнить metadata и inference запросы через port-forward и через Service из отдельного Pod. Проверить, что обе реплики Ready, probes проходят, а удаление Pod приводит к созданию новой реплики, которая использует уже загруженный файл с PVC без повторного запуска Job.

### 8.5. Статус хранения модели и probes

- [x] PVC `inference-data` перешёл в Bound.
- [x] PV создан динамически через StorageClass `standard`.
- [x] Job `model-download` завершился успешно.
- [x] В логах подтверждён файл `/models/titanic.onnx` размером 435 bytes.
- [x] ConfigMap настроен на `MODEL_PATH=/models/titanic.onnx`.
- [x] Deployment монтирует PVC в `/models` с `readOnly: true`.
- [x] Dockerfile больше не копирует модель в image.
- [x] `.dockerignore` исключает `models/` из build context.
- [x] ReadinessProbe и LivenessProbe добавлены в Deployment manifest.
- [x] Новый image `inference-server:hw2-config` собран и загружен в kind.
- [x] Обновлённый Deployment применён; rollout завершился успешно, обе реплики Ready.
- [x] Inference через Service успешно выполнен после подключения PVC.
- [x] Пересоздание Pod проверено: тот же PVC, Job не запускался повторно.
- [x] Изменение MODEL_NAME через ConfigMap и rollout restart подтверждено.
- [ ] Поведение probes при старте и после загрузки модели отдельно проверено по events.

### 8.6. Фактический результат обновления Deployment

Пользователь собрал образ `inference-server:hw2-config`. Сборка прошла успешно; Docker показал итоговый image ID:

```text
sha256:33d646ff537ee41695b5979582b4d1aefd627dda0c26806f378ccd9091fee67a
```

Образ загружен в kind-кластер `mlops`. Проверка через `crictl images` подтвердила, что на Node присутствуют оба тега: `hw1-final` и `hw2-config`.

ConfigMap применён, затем применён обновлённый Deployment. Команда `kubectl rollout status deployment/inference` завершилась сообщением:

```text
deployment "inference" successfully rolled out
```

После обновления пользователь увидел две новые реплики:

```text
inference-b87fb68c8-ckmxv   1/1   Running   0   15s
inference-b87fb68c8-vckd6   1/1   Running   0   22s
```

Статус `1/1` означает, что контейнер каждого Pod Ready. Так как readinessProbe настроена на endpoint `/v2/health/ready`, это подтверждает успешную готовность приложения, включая загрузку ModelRuntime. Ноль рестартов — положительный признак; окончательную проверку обеих probes дополняем через `kubectl describe pod` и события контейнера.

Следующие проверки:

```bash
kubectl describe pods -l app=inference
kubectl get endpointslices -l kubernetes.io/service-name=inference
kubectl get pods -l app=inference -o wide
```

Далее проверить metadata и inference через Service port-forward, затем DNS Service из отдельного Pod. Отдельно удалить одну реплику и убедиться, что новая реплика готова без повторного запуска Job.

- [x] Образ `hw2-config` собран.
- [x] Образ `hw2-config` загружен в kind.
- [x] ConfigMap применён.
- [x] Deployment обновлён, rollout успешен.
- [x] Две новые реплики Running и Ready (1/1), без рестартов на момент проверки.
- [x] Подтверждены актуальные EndpointSlice endpoints.
- [x] Metadata и inference проверены через Service port-forward.
- [x] Service DNS проверен из отдельного Pod (на предыдущем этапе).
- [x] После удаления Pod новая реплика использовала тот же PVC без повторного скачивания.
- [ ] Liveness/readiness events проверены отдельно.
### 8.7. Проверка новых Pod и EndpointSlice

EndpointSlice inference-m9rv2 теперь содержит 10.244.0.9 и 10.244.0.10 на порту 8000. Оба Pod inference-b87fb68c8-ckmxv и inference-b87fb68c8-vckd6 используют hw2-config, имеют Ready=True, Restart Count=0, requests 100m/256Mi и limits 1 CPU/1Gi. Describe подтверждает обе HTTP probes, ссылки на ключи ConfigMap и PVC inference-data.

В Mounts указано `/models from model-storage (ro)`, а в Volumes — `ReadOnly: false`. Это не противоречие: readOnly установлен на уровне volumeMount конкретного контейнера, а не источника volume. Приложение получает read-only mount.

Metadata и inference на localhost вернули HTTP 200 и labels [1,0], но в предоставленном терминальном выводе port-forward был остановлен Ctrl+C до curl. Поэтому происхождение ответов не подтверждено; не считаем их доказательством обращения к новому Deployment. Следующий эксперимент — прямые HTTP-запросы к каждому Pod из диагностического Pod, затем повторная проверка после удаления одной реплики.

- [x] EndpointSlice обновился после rollout.
- [x] Обе реплики Ready, подтверждены probes в спецификации и read-only mount.
- [ ] Подтверждён inference непосредственно на каждой новой реплике.
- [x] Подтверждён inference через действующий Service port-forward (пользователь уточнил, что port-forward работал в другом терминале).
- [ ] Проверено восстановление Pod с тем же PVC без повторного запуска Job.

### 8.8. Уточнение проверки port-forward

Пользователь подтвердил, что во время curl работал port-forward в другом терминале. Metadata и inference через Service port-forward вернули HTTP 200; inference вернул labels [1,0]. Повторять эту проверку не требуется. Прямой inference на каждой реплике отдельно пока не подтверждён.

Следующий эксперимент: удалить один inference Pod, дождаться восстановления двух Ready реплик, проверить неизменность PV и отсутствие повторного запуска Job, затем выполнить inference на новой реплике.

### 8.9. Проверка восстановления Pod при сохранении PVC

Пользователь удалил Pod `inference-b87fb68c8-ckmxv`. Deployment автоматически создал замену `inference-b87fb68c8-b2hb2`. Команда `kubectl rollout status deployment/inference` завершилась успешно.

После восстановления:

```text
inference-b87fb68c8-b2hb2   1/1   Running   0   9s
inference-b87fb68c8-vckd6   1/1   Running   0   5m26s

inference-data   Bound   pvc-3388554a-dd08-4c8b-9e42-d08f988b1e14   100Mi   RWO   standard

model-download   Complete   1/1   7s
```

Это подтверждает, что после удаления Pod Deployment восстановил две реплики, PVC остался Bound с тем же PV, а Job загрузки модели остался Complete и не запускался повторно. Значит, файл модели пережил пересоздание Pod и не зависит от файловой системы контейнера приложения.

- [x] Удалённый Pod автоматически заменён Deployment.
- [x] После восстановления две реплики Running и Ready.
- [x] PVC сохранил тот же PV и статус Bound.
- [x] Job остался Complete и повторно не запускался.
- [x] Проверено изменение MODEL_NAME через ConfigMap и rollout restart.
- [ ] Дополнительно выполнен inference на новой реплике после её восстановления.
### 8.10. Проверка изменения MODEL_NAME через ConfigMap

Пользователь изменил `MODEL_NAME` в `k8s/configmap.yaml` на `titanic-experiment`, применил ConfigMap и выполнил `kubectl rollout restart deployment/inference`. Rollout завершился успешно.

Во время пересоздания Pod существующий `kubectl port-forward service/inference 8000:8000` потерял соединение:

```text
error forwarding port 8000 to pod ... network namespace for sandbox ... is closed
error: lost connection to pod
```

Это ожидаемо при rollout: port-forward для Service проксирует соединение к одному из выбранных Pod. Если этот Pod завершается, его network namespace закрывается, и текущий туннель может оборваться. После завершения rollout port-forward нужно запустить заново.

Первый curl после rollout получил `Empty reply from server`, а повторный запрос уже успешно вернул HTTP 200 и metadata:

```json
{"name":"titanic-experiment","versions":["1"],"platform":"onnx_onnxv1"}
```

Запрос старого имени `titanic` вернул HTTP 404 с `{"error":"Model not found"}`. Затем пользователь восстановил `MODEL_NAME: "titanic"`, повторно применил ConfigMap и перезапустил Deployment. После rollout запрос к `/v2/models/titanic` вернул HTTP 200, а к `/v2/models/titanic-experiment` — HTTP 404.

Итог: критерий задания «MODEL_NAME и MODEL_PATH поступают из ConfigMap; после смены имени и перезапуска оно меняется в metadata» подтверждён. `MODEL_PATH` остаётся `/models/titanic.onnx`; образ не пересобирался.

- [x] Изменение `MODEL_NAME` через ConfigMap подтверждено metadata.
- [x] Старое имя во время эксперимента вернуло 404.
- [x] Исходное имя `titanic` восстановлено и снова возвращает 200.
- [x] Port-forward interruption во время rollout объяснён как ожидаемое поведение.

## 9. Сверка с критериями Homework 2

По описанию `hw_descriptions/hw2_task.md`, обязательные критерии — пять групп по 2 балла. Текущее подтверждённое состояние:

1. **Deployment (2 балла):** две реплики, фиксированный тег `inference-server:hw2-config`, CPU/RAM requests и limits заданы; после удаления Pod Deployment восстановил две Ready реплики.
2. **Service (2 балла):** ClusterIP Service создан; DNS Service `http://inference:8000/...` из отдельного Pod ранее успешно проверен; port-forward metadata и inference успешно проверены после перехода на PVC.
3. **ConfigMap (2 балла):** `MODEL_NAME` и `MODEL_PATH` читаются из ConfigMap; изменение MODEL_NAME и rollout изменили metadata, исходное значение восстановлено.
4. **PVC и Job (2 балла):** Job скачал модель на PVC; обе реплики используют PVC read-only и стали Ready; inference через Service работает; после удаления Pod новый Pod восстановился с тем же Bound PVC, Job остался Complete.
5. **Probes (2 балла):** readinessProbe и livenessProbe объявлены в Deployment; Pod Ready; после удаления Pod Deployment восстановил две Ready реплики.

Осталось сделать сдаваемый комплект воспроизводимым: проверить DNS именно на текущей версии Deployment, убедиться, что пример запроса находится в `k8s/inference-request.json`, подготовить `k8s/check.yaml` по формату проверяющего скрипта курса и прогнать манифесты в чистом namespace. В текущем каталоге `k8s/` файла `check.yaml` пока нет.

Дополнительные баллы (вторая версия образа + rollback, HPA, feature DB + Secret) пока не реализованы. Не включать их в `check.yaml`, пока не решим, какие из них действительно делаем.