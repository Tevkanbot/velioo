# Velioo

An open-source Cyrillic extension of Josh Puckett’s Allo v1.0.3, adapted for interfaces, websites and design work. Available as a three-axis variable TTF/WOFF2, 18 desktop and web styles, a Friendly web font, a compact UI font, and an Office quartet. SIL OFL 1.1.

Open `Velioo.html` offline to test all the axes, faces and OpenType features. [Download the ready-to-use files](https://github.com/Tevkanbot/velioo/releases/latest) or [download the standalone specimen](https://github.com/Tevkanbot/velioo/releases/latest/download/Velioo.html).

Кириллическое расширение Allo Джоша Пакетта для интерфейсов, сайтов и макетов. Редакция **1.0.3-ru.2** поддерживает русский, украинский, белорусский и казахский набор. Установочные семейства называются **Velioo** и **Velioo Variable**. Они могут стоять рядом с Allo.

## Open the specimen / Открыть спесимен

Откройте `Velioo.html` в браузере. Шрифты, сравнение с Allo и примеры встроены в файл. Во вкладке «Сценарии» собраны поиск, многоязычный интерфейс, заголовок и документ. Для разработки исходного спесимена можно запустить `start.cmd` или `python3 serve.py --open` на loopback.

## Downloads / Выбор файла

| Для чего | Что взять | Доступные настройки |
|---|---|---|
| Редактор с поддержкой вариативных шрифтов | `fonts/variable/VeliooVariable.ttf` | Три оси |
| Вариативный шрифт для сайта | `fonts/webfonts/VeliooVariable.woff2` | Три оси |
| Более лёгкий веб-файл | `fonts/webfonts/VeliooVariableFriendly.woff2` | Вес и оптический размер, скругление зафиксировано на 50 |
| Установочные статические начертания | `fonts/otf/` | 9 прямых и 9 Oblique, каждая пара отдельного веса |
| Статические веб-начертания | `fonts/webfonts/Velioo-*.woff2` | Те же 18 начертаний |
| Первый экран и поисковая выдача | `fonts/ui/VeliooUI.woff2` и `velioo-ui.css` | Вес 400–700, оптический размер 14, скругление 50 |
| Документы со встраиванием | `fonts/office/VeliooOffice-*.ttf` | TrueType Regular, Bold, Oblique и Bold Oblique |

У полного файла ось `wght` идёт от 100 до 900 с базовым весом 400. У `opsz` диапазон 9–32 и базовый размер 14. У `ROND` диапазон 0–100 и базовое скругление 50. Статика соответствует Text / Friendly. Для наклона выберите отдельный Oblique нужного веса. Вариативные файлы прямые.

## Web usage / На сайте

Скопируйте `velioo.css` и `fonts/webfonts/`, сохраняя их взаимное расположение. Подключите таблицу стилей и назначьте класс.

```html
<link rel="stylesheet" href="/assets/velioo.css">
<p class="velioo">PDF готов — счёт № 104 на 1 290 ₽</p>
```

CSS-семейства называются `Velioo`, `Velioo Friendly` и `Velioo Static`. В первые два также подключены девять статических Oblique с дескриптором `font-style: italic`. Для каждой сборки спесимен выдаёт самостоятельный копируемый блок CSS и точное имя файла. Автоматический оптический размер выбирает браузер. Ручной `opsz` задаётся через `font-variation-settings`.

Для компактного интерфейса подключите `velioo-ui.css` вместе с `fonts/ui/`. Назначьте `velioo-ui` контейнеру, `velioo-literal` полям запроса и формулам, `velioo-id` идентификаторам. Указывайте `lang` на разметке. Для RTL укажите направление отдельно. Шрифт первого экрана объединяет латиницу и кириллицу в одном файле, чтобы сохранить подстановки и кернинг в смешанной строке. CSS задаёт диапазон по реальному `cmap`, запасную Arial с поправкой метрик там, где она установлена, и языковые цепочки для других письменностей.

### Документы и слайды

Для редактируемого PPTX установите четыре файла **Velioo Office** на компьютерах автора и получателя. Их Regular, Bold, Oblique и Bold Oblique связаны одним семейством. Сценарий был проверен в PowerPoint 16 на предыдущей сборке до переименования семейства. При открытии слайда только со встроенным шрифтом PowerPoint искажал часть кириллицы и подменял рисунок. Для передачи точного вида используйте проверенный экспорт из браузера в PDF или контуры SVG. Для вариативного заголовка доступен прямой файл **Velioo Variable**. Команда для контуров — `python export_outline.py "Фф Жж · Тёмная тема" proof.svg`.

## Рисунок и правка

Редактируйте `sources/Velioo.designspace`, 48 UFO в `sources/masters/` и 18 независимых UFO в `sources/static/`. В designspace также подключены 8 разреженных слоёв для тяжёлых соединений. Общие формы, включая А, О, е, ё и вариант а в ss01, используют компоненты Allo. Для остальных русских букв за основу взяты прямые и наклонные контуры Inter. Вес подбирался по вертикальному штриху H каждого мастера. Высоты, ширины, скругления наружных углов и внутренних стыков согласованы с оптическими мастерами Allo. У Oblique использованы отдельные наклонные рисунки и размеры соответствующего статического Allo.

В `proofs/pilot.png` показаны пробные 11 пар до развёртки. На пробах расширены Жж и Фф. В тяжёлом Display исправлены высота строчных и интервалы рядом с т. В статических начертаниях объединены пересекающиеся контуры новых букв, чтобы стыки Ф, ь и Щ оставались закрашенными.

Кириллица подключена к GSUB и GPOS, включая контекст прописных, защиту стрелок внутри непрерывной строки, парные интервалы и позиционирование ударения. Для новых пар используются подходящие латинские исключения и контроль просвета по контурам. Точки Ёё разнесены, а над ними используется компактное ударение. Для строк с высокими метками в обрезаемой рамке проверен интерлиньяж 1,5.

## Build / Воспроизвести сборку

Для Windows подготовлен запуск с Python 3.12. Команда создаёт окружение в папке проекта, устанавливает зафиксированные зависимости и компилирует имеющиеся UFO.

```powershell
.\rebuild.cmd
```

В других системах создайте venv на Python 3.12, активируйте его, выполните `python -m pip install -r requirements.txt`, затем `python build.py`. В основе лежит сборщик Allo с ufo2ft, FontTools и автоподсказками AFDKO. Дата исходников и порядок хеширования закреплены. Результат — 44 файла в `fonts/`, SHA-256, интерфейсный CSS и компактный архив. Для сравнения чистых сборок укажите другой каталог через `--output`. Генератор `prepare.py` нужен для повторного получения проектных исходников и перезаписывает кириллические глифы в текущем дереве.

## Verification / Проверить результат

В разделе «Фичи и покрытие» есть 22 переключаемых пары, таблица Unicode и протокол с SHA-256 каждого файла. Численные результаты находятся в `demo/report.json`, использованные браузером шрифты — в `demo/browser.json`. В `ACCEPTANCE.md` разобраны 12 пунктов Red Team и границы проверки.

Для повторной проверки сравнений нужен эталонный Allo. В активированном окружении из этой папки выполните следующие команды. На Windows имена программ сборки должны быть доступны из `.venv\Scripts`.

```powershell
git clone --depth 1 --branch v1.0.3 https://github.com/joshpuckett/allo.git upstream
git -C upstream rev-parse HEAD
python -m pip install -r requirements-qa.txt
$env:PYTHONUTF8 = "1"
python upstream/build.py
python verify.py
python export_specimen.py
python check_offline.py --report
python export_specimen.py
```

`check_offline.py` проверяет локальный файл в Edge с заблокированными сетевыми запросами. Для пробы Firefox выполните `python -m playwright install firefox`, затем `python check_offline.py --channel firefox`. Перед упаковкой соберите контрольный SVG командой `python export_outline.py "Фф Жж · Тёмная тема" proofs/outline.svg`. Команда `python package_release.py` собирает полный архив. Для восстановления рисунка из исходного Allo и двух зафиксированных файлов Inter запустите `python prepare.py --upstream upstream` в отдельной копии перед сборкой.

## Provenance and license / Происхождение и лицензия

Allo v1.0.3 зафиксирован на коммите `60992c5e12a4ad5cad41c54cd8dba370163a4828`. Эталон для сравнений собран из этого тега штатным `build.py`. В `demo/reference/` лежат его 20 веб-файлов. [Официальный исходник](https://github.com/joshpuckett/allo/tree/v1.0.3) · [Авторский спесимен](https://allo.joshpuckett.me/)

Прямой и наклонный Inter взяты из `docs/font-files/` на коммите `353b61b9f4430d5f420d56605a6e7993e0941470`. Копии и их лицензия лежат в `references/`. Хеши источников указаны в `PROVENANCE.json`. [Исходники Inter](https://github.com/rsms/inter/tree/353b61b9f4430d5f420d56605a6e7993e0941470)

Copyright 2026 Josh Puckett (https://joshpuckett.me). Copyright (c) 2016 The Inter Project Authors (https://github.com/rsms/inter). Файлы шрифтов и модифицированные исходники распространяются по SIL Open Font License 1.1. Исходные уведомления сохранены в шрифтах, `OFL.txt`, `LICENSE.txt` и `references/Inter-OFL.txt`.
