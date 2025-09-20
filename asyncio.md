# Как работает Event Loop в asyncio

## Что такое таймеры в asyncio и их связь с корутинами

Прежде чем углубляться в детали, важно понять что такое таймеры и как они связаны с обычными корутинами.

### Таймеры — это отложенные callbacks

**Таймеры** — это механизм для выполнения действий в определённое время в будущем. Они создаются при вызове:

```python
# Эти функции создают таймеры:
await asyncio.sleep(1.0)          # Таймер на 1 секунду
loop.call_later(5.0, callback)    # Таймер на 5 секунд
loop.call_at(time + 10.0, callback)  # Таймер на конкретное время
```

### Как таймеры связаны с корутинами

**Ключевой момент**: `asyncio.sleep()` — это НЕ блокирующая пауза, а создание таймера!

```python
# Что происходит внутри asyncio.sleep():

async def sleep(delay):
    if delay <= 0:
        await __sleep0()  # Передаём управление немедленно
        return

    # 1. Создаём Future для результата
    future = loop.create_future()

    # 2. Создаём таймер, который установит результат в Future
    handle = loop.call_later(delay, _set_result_unless_cancelled, future, None)

    try:
        # 3. Ждём когда таймер сработает и установит результат
        return await future
    except:
        handle.cancel()  # Отменяем таймер при исключении
        raise
```

### Практический пример связи:

```python
async def my_coroutine():
    print("Начало корутины")

    # Эта строка создаёт таймер и приостанавливает корутину
    await asyncio.sleep(1.0)

    print("Корутина возобновилась через 1 секунду")

# Что происходит пошагово:
# 1. Корутина выполняется до await asyncio.sleep(1.0)
# 2. asyncio.sleep() создаёт таймер на время t + 1.0 секунды
# 3. Корутина приостанавливается, управление передаётся event loop
# 4. Event loop ждёт в selector.select() с timeout=1.0
# 5. Через 1 секунду таймер срабатывает
# 6. Корутина возобновляется с места await
```

### Структура таймера в памяти:

```python
class TimerHandle:
    def __init__(self, when, callback, args):
        self._when = when           # Время срабатывания (timestamp)
        self._callback = callback   # Функция для вызова
        self._args = args          # Аргументы функции
        self._cancelled = False    # Флаг отмены
```

Таймеры хранятся в куче `_scheduled`, отсортированной по времени срабатывания (`_when`).

### Разница между типами задач в event loop:

```python
# 1. Немедленные callbacks (выполняются в текущей итерации)
loop.call_soon(callback)           # Добавляется в _ready

# 2. Таймеры (выполняются в будущем)
loop.call_later(1.0, callback)     # Добавляется в _scheduled

# 3. I/O callbacks (выполняются при готовности данных)
reader.read()                      # Регистрируется в selector

# 4. Корутины объединяют всё это:
async def complex_coroutine():
    # Немедленное выполнение
    print("Сразу выполняется")

    # Создание таймера
    await asyncio.sleep(1.0)

    # I/O операция
    data = await reader.read()

    # Снова немедленное выполнение
    print("Обработка завершена")
```

Теперь, понимая эти основы, перейдём к детальному разбору работы event loop.

## Архитектура Event Loop

Event loop можно разделить на две основные части:

1. **Multiplexer** (мультиплексор) — отвечает за уведомления о I/O событиях
2. **Event Loop proper** — обёртка над мультиплексором с функциональностью планирования callbacks

```
┌─────────────────────────────────────────────────────────┐
│                    Event Loop                           │
├─────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐  │
│  │   _ready    │  │ _scheduled  │  │    _selector    │  │
│  │   queue     │  │    heap     │  │  (multiplexer)  │  │
│  │             │  │             │  │                 │  │
│  │ callbacks   │  │ timer       │  │ file descriptors│  │
│  │ готовые к   │  │ callbacks   │  │ socket events   │  │
│  │ выполнению  │  │             │  │                 │  │
│  └─────────────┘  └─────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

## Основной цикл: метод `_run_once()`

Метод `_run_once()` — это сердце event loop. Он выполняет одну полную итерацию цикла событий. Давайте разберём каждый этап подробно:

### 1. Очистка отменённых таймеров

**Проблема**: Когда задачи отменяются, их Handle объекты остаются в куче `_scheduled`, занимая память и замедляя работу.

**Решение**: Периодическая очистка, когда доля отменённых таймеров превышает 50%:

```python
def _run_once(self):
    # Подсчитываем общее количество запланированных таймеров
    sched_count = len(self._scheduled)

    # Если таймеров много И большая часть отменена - очищаем
    if (sched_count > _MIN_SCHEDULED_TIMER_HANDLES and
        self._timer_cancelled_count / sched_count >
            _MIN_CANCELLED_TIMER_HANDLES_FRACTION):

        # Создаём новый список только с активными таймерами
        new_scheduled = []
        for handle in self._scheduled:
            if handle._cancelled:
                handle._scheduled = False  # Помечаем как не запланированный
            else:
                new_scheduled.append(handle)

        # Восстанавливаем свойства кучи (heap)
        heapq.heapify(new_scheduled)
        self._scheduled = new_scheduled
        self._timer_cancelled_count = 0
```

**Почему так сложно?** Операция очистки всей кучи дорогая (O(n)), поэтому она выполняется только при критическом накоплении "мусора".

### 2. Вычисление timeout для selector

**Цель**: Определить, как долго можно ждать I/O событий, не пропустив запланированные таймеры:

```python
    timeout = None

    # Случай 1: Есть готовые callbacks или loop завершается
    if self._ready or self._stopping:
        timeout = 0  # Не ждём совсем - сразу обрабатываем готовые задачи

    # Случай 2: Есть запланированные таймеры
    elif self._scheduled:
        # Берём самый ранний таймер (вершина кучи)
        timeout = self._scheduled[0]._when - self.time()

        # Ограничиваем максимальное время ожидания
        if timeout > MAXIMUM_SELECT_TIMEOUT:
            timeout = MAXIMUM_SELECT_TIMEOUT  # 24 часа максимум
        elif timeout < 0:
            timeout = 0  # Таймер уже должен был сработать

    # Случай 3: timeout остаётся None - ждём I/O событий бесконечно
```

**Логика timeout'а**:
- `0` = не блокироваться, немедленно вернуть готовые события
- `положительное число` = ждать указанное время или до первого события
- `None` = ждать до первого I/O события (без ограничения времени)

### 3. **Ключевой момент: Блокирующий системный вызов**

**Это единственное место где event loop блокируется!**

```python
    # Блокируемся на системном вызове (epoll/select/kqueue/IOCP)
    event_list = self._selector.select(timeout)

    # Обрабатываем полученные I/O события
    self._process_events(event_list)
```

**Что происходит на уровне ОС и интерпретатора:**

#### Интерпретатор Python:
1. **Вызывает системный вызов** (например, `epoll_wait()` на Linux)
2. **Освобождает GIL** — другие Python потоки могут работать!
3. **Переводит поток в состояние ожидания** (WAITING/BLOCKED)
4. **Поток "засыпает"** и не потребляет CPU

#### Операционная система:
1. **Добавляет процесс в очередь ожидания** соответствующих событий
2. **Мониторит зарегистрированные file descriptors** на предмет I/O активности
3. **При наступлении события или timeout** — будит процесс
4. **Возвращает список готовых file descriptors** интерпретатору

#### Типы событий, которые могут разбудить selector.select():

**1. Данные готовы для I/O** (основной случай):
```python
# Примеры корутин, создающих I/O события:
await reader.read()           # Ждём данные на сокете
await writer.write(data)      # Ждём готовность к отправке
await asyncio.open_connection() # Ждём установку соединения
```

**2. Timeout истёк**:
```python
# Когда наступает время ближайшего таймера:
await asyncio.sleep(1.0)      # Создаёт таймер
loop.call_later(5.0, callback) # Создаёт таймер
```

**3. Сигнал получен** (только Unix):
```python
# Сигналы используются для:
# - Graceful shutdown приложения (SIGTERM, SIGINT)
# - Перезагрузка конфигурации (SIGUSR1, SIGUSR2)
# - Завершение дочерних процессов (SIGCHLD)

loop.add_signal_handler(signal.SIGTERM, graceful_shutdown)
loop.add_signal_handler(signal.SIGINT, handle_keyboard_interrupt)
loop.add_signal_handler(signal.SIGUSR1, reload_config)
```

**Сигналы в asyncio нужны для:**
- **Корректного завершения** приложения без потери данных
- **Перезагрузки конфигурации** без перезапуска
- **Управления дочерними процессами** в серверных приложениях

**Важно**: На этом этапе НЕ происходит активного ожидания (busy waiting)! Поток полностью неактивен и не тратит CPU циклы на проверку событий в цикле.

### 4. Обработка "готовых" таймеров

**Цель**: Переместить таймеры, время которых наступило, из `_scheduled` в `_ready`:

```python
    # Определяем текущий момент с учётом точности часов
    end_time = self.time() + self._clock_resolution

    # Проходим по кучи таймеров (отсортированы по времени)
    while self._scheduled:
        handle = self._scheduled[0]  # Самый ранний таймер

        # Если время ещё не наступило - прекращаем
        if handle._when >= end_time:
            break

        # Время наступило - перемещаем в готовые к выполнению
        handle = heapq.heappop(self._scheduled)
        handle._scheduled = False
        self._ready.append(handle)
```

**Почему `end_time` с погрешностью?** Системные часы имеют ограниченную точность, поэтому мы обрабатываем все таймеры в пределах одного "тика" часов.

### 5. Выполнение всех готовых callbacks

**Самый важный этап** - здесь происходит вся полезная работа:

```python
    # Сохраняем текущий список готовых callbacks
    ready = self._ready
    self._ready = collections.deque()  # Создаём новую пустую очередь

    # Выполняем все готовые callbacks
    for handle in ready:
        if not handle._cancelled:
            try:
                # ВОТ ЗДЕ вызываются все наши async функции!
                handle._run()  # Может вызвать корутину, I/O callback, таймер
            except Exception as exc:
                # Обрабатываем исключения, не останавливая event loop
                context = {
                    'message': 'Exception in callback {}'.format(handle),
                    'exception': exc,
                    'handle': handle,
                }
                self.call_exception_handler(context)
```

**Важные детали**:

- **Callbacks выполняются синхронно** один за другим
- **Если callback блокируется** - весь event loop останавливается
- **Исключения изолированы** - ошибка в одном callback не влияет на другие
- **Новые callbacks**, добавленные во время выполнения, попадут в новую `_ready` очередь и выполнятся в следующей итерации

### Визуализация одной итерации

```
┌─────────────────────────┐
│ 1. Очистка отменённых   │ ← Оптимизация памяти
│    таймеров (иногда)    │
└─────────────────────────┘
            │
┌─────────────────────────┐
│ 2. Вычисление timeout   │ ← Логика планирования
│    для selector         │
└─────────────────────────┘
            │
┌─────────────────────────┐
│ 3. selector.select()    │ ← ЕДИНСТВЕННАЯ блокировка
│    [БЛОКИРОВКА]         │
└─────────────────────────┘
            │
┌─────────────────────────┐
│ 4. Перенос готовых      │ ← Подготовка к выполнению
│    таймеров в _ready    │
└─────────────────────────┘
            │
┌─────────────────────────┐
│ 5. Выполнение всех      │ ← Полезная работа
│    callbacks из _ready  │
└─────────────────────────┘
            │
            ▼
    (повтор цикла)
```

Эта схема повторяется бесконечно, пока event loop не получит команду на завершение.

## Как работают блокирующие системные вызовы

### Selector API (Unix/Linux)

На Unix системах asyncio использует различные механизмы I/O multiplexing:

- **select()** — старый, но универсальный
- **poll()** — более эффективный
- **epoll()** — самый эффективный для Linux
- **kqueue()** — для BSD/macOS

```python
# Пример работы с сокетом
async def sock_recv(self, sock, n):
    try:
        return sock.recv(n)  # Пробуем немедленно
    except (BlockingIOError, InterruptedError):
        pass  # Данных нет - регистрируем в selector

    fut = self.create_future()
    fd = sock.fileno()

    # Регистрируем callback для чтения
    handle = self._add_reader(fd, self._sock_recv, fut, sock, n)
    fut.add_done_callback(
        functools.partial(self._sock_read_done, fd, handle=handle))

    return await fut  # Ждём результата
```

### Что происходит внутри `_add_reader()`:

```python
def _add_reader(self, fd, callback, *args):
    handle = events.Handle(callback, args, self, None)

    try:
        key = self._selector.get_key(fd)
    except KeyError:
        # Новый file descriptor
        self._selector.register(fd, selectors.EVENT_READ, (handle, None))
    else:
        # Обновляем существующий
        mask, (reader, writer) = key.events, key.data
        mask |= selectors.EVENT_READ
        self._selector.modify(fd, mask, (handle, writer))

    return handle
```

### Процесс обработки I/O события:

1. **Системный вызов блокируется** на `selector.select(timeout)`
2. **Ядро уведомляет** когда данные готовы для чтения/записи
3. **Event loop просыпается** и получает список готовых file descriptors
4. **Вызываются соответствующие callbacks**

## Кооперативная многозадачность

### Принцип работы:

```python
async def cooperative_task():
    print("Начало задачи")

    # Имитация I/O операции
    await asyncio.sleep(1)  # ✅ Передаёт управление event loop'у

    print("Продолжение после I/O")

    # CPU-интенсивная работа БЕЗ передачи управления
    for i in range(1000000):  # ❌ Блокирует event loop
        pass

    print("Конец задачи")
```

### Как `asyncio.sleep()` работает изнутри:

```python
async def sleep(delay):
    if delay <= 0:
        await __sleep0()  # Передаём управление немедленно
        return

    future = loop.create_future()

    # Планируем callback на будущее время
    handle = loop.call_later(delay, _set_result_unless_cancelled, future, None)

    try:
        return await future  # Блокируемся до выполнения callback'а
    except:
        handle.cancel()
        raise
```



## Различия по платформам

### Unix/Linux - SelectorEventLoop
```python
class _UnixSelectorEventLoop(BaseSelectorEventLoop):
    def __init__(self, selector=None):
        if selector is None:
            selector = selectors.DefaultSelector()  # epoll/kqueue
        super().__init__(selector)
```

**Селекторы по приоритету:**
1. `epoll` (Linux) — самый эффективный
2. `kqueue` (BSD/macOS) — аналог epoll
3. `poll` — универсальный
4. `select` — самый базовый

### Windows - ProactorEventLoop
```python
class ProactorEventLoop(BaseProactorEventLoop):
    def __init__(self, proactor=None):
        if proactor is None:
            proactor = IocpProactor()  # I/O Completion Ports
        super().__init__(proactor)
```

**IOCP (I/O Completion Ports)** — асинхронная модель Windows:
- Операции запускаются немедленно
- Уведомления приходят при завершении
- Более эффективен для большого количества соединений

## Практические примеры работы Event Loop

Давайте посмотрим, как event loop обрабатывает различные сценарии с реальными I/O операциями:

### Пример 1: Две I/O корутины (настоящий сетевой I/O)

```python
import asyncio
import aiohttp

async def fetch_data(session, url, delay_ms):
    print(f"📡 Начинаем HTTP запрос: {url}")

    # Реальный HTTP запрос - это I/O операция!
    async with session.get(f"https://tools-httpstatus.pickup-services.com/200?sleep={delay_ms}") as response:
        data = await response.text()
        print(f"✅ Завершён HTTP запрос: {url}, получено {len(data)} байт")
        return data

async def main():
    async with aiohttp.ClientSession() as session:
        # Запускаем две I/O корутины конкурентно
        task1 = asyncio.create_task(fetch_data(session, "api1", 2000))  # 2 сек
        task2 = asyncio.create_task(fetch_data(session, "api2", 1000))  # 1 сек

        results = await asyncio.gather(task1, task2)
        print(f"Результаты получены")

asyncio.run(main())
```

**Последовательность выполнения в event loop (Python ↔ ОС):**

```
t=0s:
📡 Python: Начинаем HTTP запрос: api1
📡 Python: Начинаем HTTP запрос: api2

        ОС: DNS резолвинг для pickup-services.com
        ОС: Создание TCP сокетов
        ОС: Попытка connect() → возвращает EINPROGRESS
        Python: Сокеты переводятся в неблокирующий режим
        Python: Сокеты регистрируются в selector для EVENT_WRITE
        Python: selector.select(timeout=None) → освобождение GIL
        ОС: Поток засыпает, ждёт событий на сокетах

t=~0.1s:
        ОС: TCP handshake завершён для обоих соединений
        ОС: Сокеты готовы для записи → будит Python поток
        Python: selector.select() возвращает готовые сокеты
        Python: HTTP запросы отправляются через send()
        Python: Сокеты регистрируются для EVENT_READ
        Python: selector.select(timeout=None) → освобождение GIL
        ОС: Поток снова засыпает, ждёт входящих данных

t=~1s:
        ОС: Данные пришли от api2 (sleep=1000ms истёк на сервере)
        ОС: Сокет готов для чтения → будит Python поток
        Python: selector.select() возвращает готовый сокет
        Python: recv() читает HTTP ответ от api2
✅ Python: Завершён HTTP запрос: api2, получено ~50 байт
        Python: selector.select(timeout=None) → ждём api1
        ОС: Поток засыпает, ждёт данные от api1

t=~2s:
        ОС: Данные пришли от api1 (sleep=2000ms истёк на сервере)
        ОС: Сокет готов для чтения → будит Python поток
        Python: selector.select() возвращает готовый сокет
        Python: recv() читает HTTP ответ от api1
✅ Python: Завершён HTTP запрос: api1, получено ~50 байт
        Python: Результаты получены
```

**Важное отличие от таймеров**:
- Таймеры: event loop знает точное время срабатывания
- I/O: event loop не знает когда придут данные, зависит от внешних факторов

### Пример 2: I/O корутина + CPU задача + таймер

```python
import asyncio
import aiohttp

async def io_task():
    print("🌐 I/O: начинаем HTTP запрос")
    async with aiohttp.ClientSession() as session:
        async with session.get("https://tools-httpstatus.pickup-services.com/200?sleep=1000") as response:
            data = await response.text()
    print("🌐 I/O: HTTP запрос завершён")

async def cpu_task():
    print("⚙️  CPU: начинаем вычисления")
    # ❌ ПРОБЛЕМА: блокирует event loop
    result = sum(i * i for i in range(1000000))
    print(f"⚙️  CPU: вычисления завершены, результат: {result}")

async def timer_task():
    print("⏰ Таймер: начинаем ожидание")
    await asyncio.sleep(0.5)  # Таймер на 0.5 секунды
    print("⏰ Таймер: ожидание завершено")

async def main():
    await asyncio.gather(io_task(), cpu_task(), timer_task())

asyncio.run(main())
```

**Что происходит в реальности (Python ↔ ОС):**

```
t=0.000s:
🌐 Python: I/O: начинаем HTTP запрос
        ОС: DNS резолвинг, создание TCP сокета
        ОС: connect() → EINPROGRESS (неблокирующий режим)
        Python: Сокет регистрируется в selector для записи
        Python: await session.get() приостанавливает io_task()

⚙️  Python: CPU: начинаем вычисления
        Python: Синхронный цикл sum(i*i for i in range(1000000))
        ОС: Процессор занят вычислениями ~0.050s
        [❌ event loop заблокирован - selector НЕ проверяется!]
        [❌ TCP соединение готово (~t=0.010s), но Python об этом не знает]

t=0.050s:
⚙️  Python: CPU: вычисления завершены

⏰ Python: Таймер: начинаем ожидание
        Python: Создаётся таймер на текущее_время + 0.5s = 0.050 + 0.5 = 0.550s
        Python: Таймер добавляется в _scheduled heap

        Python: selector.select(timeout=0.5)
        ОС: TCP соединение УЖЕ готово (готово с t=0.010s)
        ОС: selector немедленно возвращает готовый сокет
        Python: HTTP запрос отправляется
        Python: Сокет регистрируется для чтения
        Python: selector.select(timeout=0.5)
        ОС: Поток засыпает, ждёт HTTP ответ + таймер

t=0.550s:
        ОС: Таймер истёк → будит Python поток
        Python: selector.select() возвращает timeout
⏰ Python: Таймер: ожидание завершено
        Python: selector.select(timeout=None)
        ОС: Поток засыпает, ждёт только HTTP ответ

t=~1.050s:
        ОС: HTTP ответ пришёл (1000ms + задержки)
        ОС: Будит Python поток
        Python: recv() читает данные
🌐 Python: I/O: HTTP запрос завершён
```

**Ключевые моменты:**
1. **CPU задача заблокировала event loop на 0.050s**
2. **Таймер создается только в t=0.050s**, поэтому завершается в t=0.550s
3. **TCP соединение готово в t=0.010s, но обрабатывается только в t=0.050s**
4. **HTTP запрос отправился с задержкой в 0.040s**
5. **Общее время выполнения: ~1.050s вместо 1.000s**

**Проблема**: CPU задача задержала обработку I/O и таймера!

### Пример 3: Смешанный случай - файловый I/O + сетевой I/O + таймер

```python
import asyncio
import aiohttp
import aiofiles

async def file_io_task():
    print("📁 Начинаем чтение файла")
    async with aiofiles.open('/etc/passwd', 'r') as f:
        content = await f.read()
    print(f"📁 Файл прочитан: {len(content)} символов")

async def network_io_task():
    print("🌐 Начинаем сетевой запрос")
    async with aiohttp.ClientSession() as session:
        async with session.get("https://tools-httpstatus.pickup-services.com/200?sleep=800") as response:
            data = await response.text()
    print(f"🌐 Сетевой запрос завершён: {len(data)} символов")

async def timer_task():
    print("⏰ Запускаем таймер на 0.3 секунды")
    await asyncio.sleep(0.3)
    print("⏰ Таймер сработал")

async def main():
    await asyncio.gather(file_io_task(), network_io_task(), timer_task())

asyncio.run(main())
```

**Последовательность с реальными I/O операциями (Python ↔ ОС):**

```
t=0s:
📁 Python: Начинаем чтение файла
        ОС: open("/etc/passwd", O_RDONLY | O_NONBLOCK)
        ОС: Файл в кэше → немедленно готов для чтения
        Python: Файл дескриптор регистрируется в selector

🌐 Python: Начинаем сетевой запрос
        ОС: DNS резолвинг, создание TCP сокета
        ОС: connect() → EINPROGRESS
        Python: Сокет регистрируется в selector для записи

⏰ Python: Запускаем таймер на 0.3 секунды
        Python: Таймер добавляется в _scheduled heap
        Python: selector.select(timeout=0.3)
        ОС: Поток засыпает, мониторит файл + сокет, таймер на 0.3s

t=~0.001s:
        ОС: Файл готов для чтения (из кэша)
        ОС: Будит Python поток
        Python: selector.select() возвращает файловый дескриптор
        Python: read() читает весь файл за один вызов
📁 Python: Файл прочитан: 1234 символов
        Python: selector.select(timeout=0.3) → обратно в ОС
        ОС: Поток засыпает, ждёт TCP соединение + таймер

t=~0.1s:
        ОС: TCP соединение установлено
        ОС: Будит Python поток
        Python: selector.select() возвращает сокет для записи
        Python: HTTP запрос отправляется
        Python: Сокет переключается на EVENT_READ
        Python: selector.select(timeout=0.2) → в ОС
        ОС: Поток засыпает, ждёт HTTP ответ + таймер

t=0.3s:
        ОС: Таймер истёк → будит Python поток
        Python: selector.select() возвращает timeout
        Python: Обрабатывается таймер из _scheduled
⏰ Python: Таймер сработал
        Python: selector.select(timeout=None) → в ОС
        ОС: Поток засыпает, ждёт только HTTP ответ

t=~0.8s:
        ОС: HTTP ответ пришёл (800ms на сервере)
        ОС: Будит Python поток
        Python: recv() читает HTTP данные
🌐 Python: Сетевой запрос завершён
```

**Важные наблюдения:**
1. **Файловый I/O** обычно очень быстрый (данные в кэше ОС)
2. **Сетевой I/O** непредсказуем по времени
3. **Таймеры** срабатывают точно в срок
4. **Event loop эффективно переключается** между ожиданием разных типов событий

## Развенчание мифа об "активном ожидании"

### ❌ Миф: "Пока одна корутина ждёт I/O, другая делает полезную работу"

**Проблема этого утверждения**: Оно создаёт ложное впечатление, что event loop может **одновременно** ждать I/O и выполнять код корутин.

### ✅ Реальность: Event loop НЕ может делать две вещи одновременно

**Фундаментальное ограничение**: В едином потоке невозможно одновременно:
- Выполнять код Python (полезную работу)
- Ждать I/O события (блокироваться на системном вызове)

### Как на самом деле работает "конкурентность"

```python
async def task_a():
    print("A1: начинаем работу")
    await asyncio.sleep(1)    # Создаёт таймер, НЕ выполняет полезную работу
    print("A2: продолжаем")   # Выполнится через 1 секунду

async def task_b():
    print("B1: начинаем работу")
    await asyncio.sleep(0.5)  # Создаёт таймер, НЕ выполняет полезную работу
    print("B2: продолжаем")   # Выполнится через 0.5 секунды
```

**Реальная последовательность в event loop:**

```
Итерация 1 (активная работа):
  - Python выполняет: A1, B1
  - Python создаёт таймеры на t=0.5s и t=1s
  - Python переходит к selector.select(timeout=0.5)

Блокировка (НЕТ полезной работы):
  - Python поток СПИТ на системном вызове
  - ОС мониторит таймеры
  - [❌ Никакой полезной работы НЕ выполняется!]

Итерация 2 (t=0.5s, активная работа):
  - Python просыпается от timeout
  - Python выполняет: B2
  - Python переходит к selector.select(timeout=0.5)

Блокировка (НЕТ полезной работы):
  - Python поток снова СПИТ
  - [❌ Никакой полезной работы НЕ выполняется!]

Итерация 3 (t=1s, активная работа):
  - Python просыпается от timeout
  - Python выполняет: A2
```

### Ключевое понимание: Два режима работы

**Event loop работает в одном из двух взаимоисключающих режимов:**

1. **Активный режим** - выполняет callbacks Python кода
2. **Режим ожидания** - спит на `selector.select()`, полезной работы НЕТ

**Переключение между режимами:**
```
Активно → Ждёт → Активно → Ждёт → Активно → ...
  ↑         ↑       ↑         ↑       ↑
Код       I/O     Код       I/O     Код
```

### Почему asyncio эффективен (правильное понимание)

**❌ НЕ потому что**: "выполняет работу во время ожидания I/O"

**✅ А потому что**:
1. **Избегает активного ожидания** - поток спит вместо проверки в цикле
2. **Быстрое переключение контекста** - между корутинами через простой вызов функции
3. **Эффективное I/O multiplexing** - ОС мониторит множество дескрипторов одновременно
4. **Отсутствие overhead'а потоков** - нет затрат на переключение потоков

### Сравнение с альтернативами

**Блокирующий подход (плохо):**
```python
# Последовательное выполнение
response1 = requests.get(url1)  # Блокируется на 1s
response2 = requests.get(url2)  # Блокируется на 1s
# Общее время: 2s
```

**Активное ожидание (ужасно):**
```python
# Постоянная проверка в цикле
while not socket.ready():
    pass  # ❌ 100% CPU, постоянные системные вызовы
```

**Asyncio подход (эффективно):**
```python
# Корутины регистрируют интерес к событиям
task1 = asyncio.create_task(aiohttp.get(url1))
task2 = asyncio.create_task(aiohttp.get(url2))
# Поток спит на selector.select() - 0% CPU
# ОС будит поток когда данные готовы
# Общее время: ~1s (максимум из двух)
```

### Практический пример неправильного понимания

**❌ Неправильное мышление:**
> "Пока первый HTTP запрос ждёт ответа, asyncio обрабатывает второй запрос"

**✅ Правильное понимание:**
> "Asyncio быстро регистрирует оба HTTP запроса в ОС, затем эффективно спит до готовности любого из них"

### Заключение

**Магия asyncio** не в параллельном выполнении, а в:
- **Кооперативном мультиплексировании** - корутины добровольно передают управление
- **Эффективном ожидании** - поток спит вместо активной проверки
- **Batch-обработке событий** - множество I/O операций мониторятся одним системным вызовом

**Asyncio = эффективное ожидание, а не параллельное выполнение.**

## Типичные проблемы производительности

### 1. Блокировка Event Loop
```python
# ❌ ПЛОХО - блокирует event loop
async def bad_cpu_task():
    result = 0
    for i in range(10_000_000):  # Долгие вычисления
        result += i * i
    return result

# ✅ ХОРОШО - периодически передаём управление
async def good_cpu_task():
    result = 0
    for i in range(10_000_000):
        result += i * i
        if i % 100_000 == 0:
            await asyncio.sleep(0)  # Передаём управление
    return result

# ✅ ЕЩЁ ЛУЧШЕ - выносим в отдельный процесс
async def best_cpu_task():
    loop = asyncio.get_event_loop()

    def heavy_computation():
        result = 0
        for i in range(10_000_000):
            result += i * i
        return result

    # Выполняем в отдельном процессе
    result = await loop.run_in_executor(None, heavy_computation)
    return result
```

### 2. Слишком много мелких задач
```python
# ❌ ПЛОХО - создаём много мелких задач
async def bad_many_tasks():
    tasks = []
    for i in range(10000):
        task = asyncio.create_task(small_operation(i))
        tasks.append(task)

    await asyncio.gather(*tasks)

# ✅ ХОРОШО - батчинг операций
async def good_batched_tasks():
    semaphore = asyncio.Semaphore(100)  # Ограничиваем конкурентность

    async def limited_operation(i):
        async with semaphore:
            return await small_operation(i)

    tasks = [limited_operation(i) for i in range(10000)]
    await asyncio.gather(*tasks)
```

## Заключение

Event loop в asyncio — это сложная система, которая эффективно управляет асинхронными операциями через:

1. **Единый поток выполнения** с кооперативной многозадачностью
2. **Блокирующие системные вызовы** только в selector.select() с освобождением GIL
3. **Эффективное I/O multiplexing** через epoll/kqueue/IOCP
4. **Планирование callbacks и таймеров** через очереди и кучи
5. **Обработку сигналов** для graceful shutdown и управления

**Важно понимать**: Event loop обеспечивает конкурентность (concurrent), а не параллелизм (parallel). Корутины выполняются по очереди, перемежаясь во времени, но никогда не работают одновременно.

Понимание этих принципов помогает писать эффективный асинхронный код и избегать распространённых ошибок производительности.
