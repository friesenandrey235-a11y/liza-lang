# Рабочая среда Liza

## Терминал

В корне проекта запустите ./liza-cli или python3 -m liza. Интерактивная консоль сохраняет объявленные функции и переменные. Голое выражение без точки с запятой печатает значение. Вызов print работает с точкой с запятой и без неё. Для многострочного ввода оставьте открытой скобку. Внутри блоков нужны точки с запятой.

Команды :help, :reset и :quit показывают справку, сбрасывают состояние и завершают работу. Ctrl+C отменяет текущий ввод. Внешние инструменты в консоли отключены. Каждая реплика имеет лимит в миллион инструкций. После ошибки значения переменных откатываются, уже напечатанный текст остаётся. Сессия хранится в памяти.

## PhpStorm

1. Откройте корень Project L. Откройте examples/first.liza и сохраните файл.
2. При наличии поддержки Shell Script выберите конфигурацию **Liza** из [.run](../.run/Liza.run.xml) и запустите её. Она передаёт текущий файл сценарию liza-cli.
3. Если конфигурация не появилась или макрос текущего файла не подставился, откройте встроенный терминал и выполните ./liza-cli run examples/first.liza. Ещё один вариант — Settings → Tools → External Tools → «+». Укажите поля ниже.

| Поле | Значение |
|---|---|
| Name | Liza Run |
| Program | $ProjectFileDir$/liza-cli |
| Arguments | run "$FilePath$" |
| Working directory | $ProjectFileDir$ |

Для подсветки через плагин TextMate Bundles откройте Settings → Editor → TextMate Bundles, добавьте каталог editors/liza-language и проверьте распознавание .liza. Если редактор закрепил расширение за Plain Text, проверьте привязку в File Types.

Документация JetBrains по [External Tools](https://www.jetbrains.com/help/phpstorm/configuring-third-party-tools.html) и [TextMate](https://www.jetbrains.com/help/phpstorm/textmate.html).

## VS Code

Откройте всю папку проекта, сохраните файл .liza и нажмите Ctrl+Shift+B. Задача Liza: run из [tasks.json](../.vscode/tasks.json) запускает сохранённый файл. В меню Terminal → Run Task доступны check, code, trace и repl. Для orchestra с явными разрешениями используйте команду из [README](../README.md) в терминале.

Подсветка оформлена как локальное декларативное расширение. В Linux с обычным VS Code из корня проекта однократно создайте ссылку, затем перезагрузите окно редактора. Команда ln без принудительной замены не перезаписывает существующий путь.

~~~sh
mkdir -p "$HOME/.vscode/extensions"
ln -s "$PWD/editors/liza-language" "$HOME/.vscode/extensions/developing-lab.liza-language-0.1.0"
~~~

Источники по [задачам](https://code.visualstudio.com/docs/debugtest/tasks) и [TextMate-грамматикам](https://code.visualstudio.com/api/language-extensions/syntax-highlight-guide).

## Что проверено

Запуск через терминал, синтаксис JSON/XML, регулярные выражения и команды задач проверены автоматически. Интерфейсы IDE, подстановка макросов и отображение цветов требуют отдельной проверки в конкретной установленной версии. Расширение не содержит сервера автодополнения или отладчика. Настройки редакторов за пределами проекта не менялись.
