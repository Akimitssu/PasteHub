# PasteHub

PasteHub — небольшое Windows-приложение для хранения и быстрой вставки команд, текстов и паролей.

## Возможности

- категории и шаблоны;
- создание, переименование и удаление категорий;
- поиск по шаблонам;
- навигация с клавиатуры: `Tab`, стрелки и `Enter`;
- глобальная горячая клавиша `Ctrl + Alt + Space`;
- проверка обновлений через GitHub Releases;
- автозапуск вместе с Windows.

## Установка

Скачайте `PasteHub.exe` в разделе [Releases](https://github.com/Akimitssu/PasteHub/releases/latest) и запустите его. Данные сохраняются в `%APPDATA%\PasteHub\data.json`.

При первом запуске список пуст. Пользовательский `data.json` не входит в репозиторий и не удаляется при замене приложения на новую версию.

## Сборка

```powershell
python -m pip install -r requirements.txt
pyinstaller --noconfirm --clean PasteHub.spec
```

Готовый файл появится в `dist\PasteHub.exe`.
