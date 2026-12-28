# Liza 4.1.0 · Developing Lab

[Выпуск 4.1 и Betty 2.1](docs/LIZA-4.1.md) · [Liza Lab для Android](Lab/README.md) · [Journal](Journal/README.md) · [Написать свою виртуальную машину](docs/BUILD-YOUR-VM.md)

Liza — учебный язык серверной разработки с собственным компилятором и виртуальной машиной на Python. В комплекте есть локальный HTTP-сервер, JSON, SQLite и тестовый клиент.

**[Расширение VS Code 4.1.0](dist/liza-language-4.1.0.vsix)** · [Установка](docs/VSCODE.md) · [Изменения 3.5](docs/LIZA-3.5.md) · [Курс HTML](course35/Liza-3.5-Course.html) · [Курс PDF](course35/Liza-3.5-Course.pdf)

**Учебники PDF** · [Установка в VS Code](books/Liza-4.1-VSCode.pdf) · [Первый сайт](books/Liza-4.1-Web.pdf) · [Компилятор и виртуальная машина](books/Liza-4.1-Developer.pdf)

Требуется Python 3.10+ с SQLite. В VS Code выберите Extensions: Install from VSIX..., откройте свой файл hello.liza и нажмите ▶.

~~~liza
λname := "Лиза";
print("Привет, " + λname + "!");
~~~

Для запуска из корня исходников выполните `python3 -m liza run examples/profile.liza`. Расширение не требуется для терминала.

[Изучить классы, типы и замыкания](docs/LIZA-2.md) · [Введение](docs/INTRODUCTION.md)

~~~sh
./liza-cli run examples/classes.liza
./liza-cli run examples/functions.liza
~~~

Betty поставляется как отдельный проект. Ниже показан встроенный шаблон Liza Web. Историческая база сравнения — версия 1.0.0. [Технический аудит](docs/AUDIT-1.0.md) · [Создание REST API](docs/WEB.md) · [Работа в редакторах](docs/EDITORS.md)

~~~sh
./liza-cli new workshop --api
./liza-cli routes workshop/main.liza
./liza-cli test workshop/http_tests.liza --app workshop/main.liza
./liza-cli serve workshop/main.liza --db workshop/tasks.sqlite3
~~~

Откройте http://127.0.0.1:8080/tasks. Файл workshop/requests.http пригодится для запросов в PhpStorm. Остановите локальный сервер через Ctrl+C перед другими примерами.


Учебный язык для серверной разработки, математики и совместной работы программ. Реализация на Python 3.10+, собственный компилятор и виртуальная машина. Начните с терминала в корне проекта. Для самого языка достаточно Python без дополнительных пакетов.

~~~sh
./liza-cli --version
./liza-cli run examples/first.liza
./liza-cli
~~~

Последняя команда откроет консоль. Введите по одной строке.

~~~text
let стороны = [3, 4]
√(стороны[0]^2 + стороны[1]^2)
fn квадрат(x) { return x^2; }
квадрат(12)
:quit
~~~

Получатся 5.0 и 144. Если нет прав на запуск файла, используйте из корня проекта команду python3 -m liza вместо ./liza-cli. Путь к проекту может содержать пробелы. Для короткой команды в текущей сессии Bash можно выполнить следующее.

~~~sh
LIZA_HOME="$PWD"
liza() { "$LIZA_HOME/liza-cli" "$@"; }
~~~

## С чего начать

Полная книга для чтения без сети находится в файле docs/Liza-3.0.html. Скачайте исходники и откройте этот файл в браузере.

[Введение в язык](docs/INTRODUCTION.md) · [Открыть справочник](docs/LANGUAGE.md) · [Границы 1.0](docs/RELEASE.md) · [Apache 2.0](LICENSE)

~~~sh
./liza-cli new notes
./liza-cli test notes/checks.liza
./liza-cli serve notes/main.liza --db notes/notes.sqlite3
~~~

Откройте http://127.0.0.1:8080/notes. Остановите сервер через Ctrl+C перед запуском следующего примера. Команда new создаёт новый каталог и отказывается изменять существующий.

## Локальный веб-сервер

~~~sh
./liza-cli serve examples/tasks.liza --db liza-demo.sqlite3
~~~

Откройте [список задач](http://127.0.0.1:8080/tasks) в браузере. Первый ответ в новой базе — пустой массив. В [практикуме](docs/BACKEND.md) есть запросы для создания, фильтрации и изменения задач. Ctrl+C завершает сервер. Только для локальных учебных данных, без авторизации.

## Где что искать

- [Русский учебник с упражнениями](docs/TUTORIAL.md)
- [Запуск в терминале, PhpStorm и VS Code](docs/EDITORS.md)
- [Справочник языка и границы реализации](docs/LANGUAGE.md)
- [Версии, совместимость и дальнейшее развитие](CHANGELOG.md)

## Примеры

| Файл | Что проверить |
|---|---|
| [checks](examples/checks.liza) | Тесты на языке Liza, режим test |
| [shop](examples/shop/main.liza) | Локальная библиотека и liza.lock |
| [assistant](examples/assistant.liza) | ИИ по явному выбору модели через --ollama |
| [first](examples/first.liza) | Приоритет умножения, 14 |
| [math](examples/math.liza) | Множества, корень, синус, факториал |
| [matrix](examples/matrix.liza) | Матрица на вектор, [17, 39] |
| [graph](examples/graph.liza) | Достижимость в циклическом графе |
| [tape](examples/tape.liza) | Шесть переходов машины Тьюринга |
| [modules](examples/modules.liza) | Библиотека математики и графов |
| [summary](examples/summary.liza) | Перебор объектов и запасное значение |
| [hello](examples/hello.liza) | Первый HTTP-обработчик, режим serve |
| [tasks](examples/tasks.liza) | REST API с SQLite, режим serve |
| [files](examples/files.liza) · [data](examples/data.liza) | Файлы и SQL, запуск по [справочнику](docs/LANGUAGE.md) |
| [contracts](examples/contracts.liza) | Контракты тех же программ, что и в orchestra |
| [orchestra](examples/orchestra.liza) | Тот же граф через три программы |

Для двух последних работ нужны python3, node и php в PATH. Разрешения действуют только для данного запуска.

~~~sh
./liza-cli run examples/orchestra.liza \
  --tool read=examples/tools/read.py \
  --tool analyze=examples/tools/analyze.js \
  --tool verify=examples/tools/verify.php
~~~

Результат в обеих версиях графа — {A, B, C} и {D}. Внешние процессы имеют права текущего пользователя. Используйте только проверенные исходники и инструменты. Встроенной песочницы нет.

## Проверка версии

~~~sh
python3 -m unittest discover -s tests -v
~~~

Для HTTP-тестов нужен доступ к локальным портам. Для двух интеграционных тестов дополнительно нужны Node.js с PHP и GCC на Linux x86-64 соответственно. При их отсутствии тесты помечаются как пропущенные. Для установки в отдельное окружение предусмотрен pyproject.toml с командой liza. Обычный запуск установки не требует.
