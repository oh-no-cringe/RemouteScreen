# Remote Screen: компьютер А → компьютер Б

Программа работает в локальной сети. Компьютер А делает снимок своего рабочего стола, а компьютер Б отправляет команду и получает PNG-файл.

Используйте программу только на своих компьютерах или с разрешения владельца.

## Что находится в проекте

```text
agent_a.py          агент компьютера А
controller_b.py     окно управления компьютера Б
requirements.txt    зависимость для захвата экрана
build_windows.bat   сборка автономных EXE на Windows
README.md           эта инструкция
```

После сборки появится папка `dist`:

```text
dist\smss.exe
dist\ScreenController.exe
```

Старые BAT-файлы запуска не нужны. А запускается напрямую через `smss.exe`, Б — через `ScreenController.exe`.

## Вариант 1: сборка автономных EXE

На компьютере Windows, где установлен Python:

1. Скачайте проект с GitHub.
2. Откройте папку проекта в Проводнике.
3. Откройте терминал в этой папке: нажмите `Ctrl+L`, введите `powershell` и нажмите `Enter`.
4. Проверьте Python:

   ```powershell
   py --version
   ```

5. Запустите:

   ```text
   build_windows.bat
   ```

BAT-файл автоматически установит PyInstaller и зависимость `mss`, затем соберёт:

```text
dist\smss.exe
dist\ScreenController.exe
```

После сборки Python на компьютерах А и Б уже не нужен.

## Запуск компьютера А

Для текущего тестового режима без токена просто запустите двойным нажатием:

```text
dist\smss.exe
```

Если токен не передан, агент работает без проверки токена. Порт по умолчанию:

```text
5050
```

Для диагностики с журналом можно запустить из PowerShell:

```powershell
.\dist\smss.exe --log-file .\dist\agent_a.log
```

В этом режиме авторизация также отключена, потому что токен не указан.

## Запуск компьютера Б

Запустите:

```text
dist\ScreenController.exe
```

В окне укажите:

- IP компьютера А;
- порт `5050`;
- поле токена оставьте пустым в текущем тестовом режиме.

Нажмите «Сделать снимок компьютера А».

Снимки сохраняются на компьютере Б в:

```text
dist\screenshots
```

Настройки окна Б сохраняются автоматически в:

```text
dist\controller_config.json
```

## Как узнать IP компьютера А

На компьютере А выполните:

```powershell
ipconfig
```

Берите `IPv4 Address` активного Wi‑Fi или Ethernet-подключения, например:

```text
192.168.0.112
```

Не вводите на Б:

- `0.0.0.0` — это адрес прослушивания агента;
- `127.0.0.1` — это только для теста на одном компьютере;
- `Default Gateway` — это адрес роутера, а не компьютера А.

## Проверка процесса на А

Проверить, слушает ли агент порт `5050`:

```powershell
Get-NetTCPConnection -LocalPort 5050 -State Listen -ErrorAction SilentlyContinue
```

Если появилась строка — агент запущен и порт открыт. Если вывод пустой — агент не запущен.

Альтернативная команда:

```powershell
netstat -ano | findstr :5050
```

Посмотреть процесс исходной Python-версии:

```powershell
Get-CimInstance Win32_Process |
  Where-Object {$_.CommandLine -like "*agent_a.py*"} |
  Select-Object ProcessId, Name, CommandLine
```

Для собранного EXE можно проверить:

```powershell
Get-Process smss -ErrorAction SilentlyContinue
```

Внимание: имя `smss.exe` похоже на системный процесс Windows. Не завершайте процесс только по имени. Для остановки используйте PID владельца порта `5050`.

## Как остановить агент А

Найдите PID процесса, который слушает порт:

```powershell
Get-NetTCPConnection -LocalPort 5050 -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Остановите только найденный PID:

```powershell
Stop-Process -Id НОМЕР_PID -Force
```

Если команда проверки порта ничего не выводит, агент уже остановлен.

Контроллер Б закрывается обычным нажатием `X` на окне.

## Проверка связи с Б

На компьютере Б выполните, подставив IPv4 компьютера А:

```powershell
Test-NetConnection 192.168.0.112 -Port 5050
```

Ожидаемый результат:

```text
TcpTestSucceeded : True
```

`True` означает, что Б видит порт А. Полная проверка — нажать кнопку снимка и убедиться, что PNG появился в `screenshots`.

## Брандмауэр Windows

Если подключение не проходит, на А откройте PowerShell от имени администратора и выполните:

```powershell
New-NetFirewallRule -DisplayName "Remote Screenshot Agent" -Direction Inbound -Protocol TCP -LocalPort 5050 -Action Allow -Profile Private
```

В окне Windows Defender Firewall выбирайте только **Частные сети**. Не разрешайте доступ для общедоступных сетей без необходимости.

## Проверка на одном компьютере

1. Запустите `smss.exe`.
2. Запустите `ScreenController.exe`.
3. В контроллере укажите:

   ```text
   IP: 127.0.0.1
   Порт: 5050
   Токен: пусто
   ```

4. Нажмите кнопку снимка.

В этом режиме программа фотографирует экран того же компьютера.

## Частые ошибки и решения

### `py is not recognized` или Python не найден

Установите обычный Python для Windows и заново откройте терминал. Нужен полный Windows Installer, не `SBOM`, не `Sigstore` и не `Windows embeddable package`.

Проверьте:

```powershell
py --version
```

### `No module named pip`

Попробуйте:

```powershell
py -m ensurepip --upgrade
py -m pip install -r requirements.txt
```

Если `ensurepip` тоже не найден, установите полный Windows Installer Python заново.

### `No module named mss`

На компьютере, где выполняется сборка, запустите:

```powershell
py -m pip install -r requirements.txt
```

Обычным пользователям после сборки эта библиотека не нужна.

### `No module named tkinter`

Это относится к окну контроллера Б. Переустановите полный Python Installer и включите компонент `Tcl/Tk and IDLE`. Затем снова выполните сборку.

### `SyntaxError` в первой строке BAT-файла

BAT-файл нельзя запускать через Python.

Неправильно:

```powershell
py build_windows.bat
```

Правильно — двойной клик по BAT-файлу или запуск:

```powershell
.\build_windows.bat
```

### `TimedOut` при проверке связи

Проверьте:

1. Агент А запущен.
2. Введён IPv4 компьютера А, а не шлюз.
3. Порт указан `5050`.
4. Оба компьютера находятся в одной сети.
5. На А разрешён TCP-порт `5050` в брандмауэре.

### `Address already in use`

Порт уже занят старым экземпляром агента. Найдите владельца порта:

```powershell
Get-NetTCPConnection -LocalPort 5050 -State Listen |
  Select-Object OwningProcess
```

Затем остановите только указанный PID:

```powershell
Stop-Process -Id НОМЕР_PID -Force
```

### Контроллер Б долго пишет «Запрос отправляется»

На А проверьте журнал:

```powershell
Get-Content .\dist\agent_a.log -Wait
```

Также проверьте порт с Б через `Test-NetConnection`. Если порт доступен, но снимка нет, запустите А с журналом и посмотрите последнюю ошибку.

### «Неверный токен»

В текущем режиме поле токена на Б должно быть пустым, а агент запускается без `--token`. В будущем при возврате авторизации токен должен полностью совпадать на А и Б; после изменения токена агент нужно перезапустить.

### Снимок не появляется

Проверьте папку:

```text
dist\screenshots
```

Убедитесь, что экран А разблокирован и агент действительно слушает порт `5050`.

## Обновление проекта

После изменения Python-кода на Windows снова запустите:

```text
build_windows.bat
```

Старые файлы из `dist` заменятся новыми. На компьютеры А и Б нужно скопировать новые EXE.

Текущий режим без токена предназначен только для тестирования в доверенной сети. Перед реальным использованием добавьте токен и не открывайте порт в интернет.
