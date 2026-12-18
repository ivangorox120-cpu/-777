# Что проверено

## Исходники и готовый APK

Проверен [Hector6729/reflux-player, v0.2.2](https://github.com/Hector6729/reflux-player/tree/v0.2.2). У тега и проверенной ветки main один SHA-256 коммита.

```text
6ae4144a93dbb8fd9de43f53b3a29e859fdc4fdd2a9a4f67222b2c3df192aca5
```

[README разработчика](https://github.com/Hector6729/reflux-player/blob/v0.2.2/README.md) отделяет исходники импортёра и нативных библиотек от готовых приложений. Исходников контроллера 3D-сцены и класса расчёта масштаба интерфейса в репозитории нет. Факты о плеере ниже получены из проверенного APK. Путь до Activity скрипт получает через aapt2.

| Проверка | Результат |
| --- | --- |
| AndroidManifest.xml | UE 5.8.4 Shipping, ASTC, пакет com.refluxplayer.app, minSdk 29, targetSdk 36, arm64-v8a |
| Старт приложения | com.epicgames.unreal.SplashActivity в classes13.dex, далее GameActivity |
| Изменённые элементы APK 0.2.2 | classes13.dex и assets/main.obb.png. В classes15.dex добавлен org.gusigame.welcome.Welcome |
| Сохранность | Побайтовое сравнение 566 неизменённых элементов через SHA-256. Бинарный манифест, ресурсы, исходный PAK, нативные библиотеки, остальные DEX и все 13 исходных элементов OBB сохранены |
| Подпись | Проверены apksigner verify и zipalign -c -P 16 4. Исходный APK извлекает сжатые SO при установке. Выравнивание ZIP не доказывает совместимость ELF со всеми устройствами |
| Дополнительные сборки | Локально собраны и проверены все пять версий в reports/versions.json. Проверены оба режима графики и обе схемы передачи ключа |
| Окно | Проверка строк и инструкций в обоих DEX через dexdump. JVM-тест проверил пропуск, возврат из внешнего приложения, отсутствие обработчика HTTPS, уничтожение окна и защиту от повторного запуска |
| GitHub Actions | В [сборке 50378942594](https://github.com/ivangorox120-cpu/-777/actions/runs/50378942594) прошли оба задания и загрузка артефактов. SHA-256 скачанного APK совпал с [отчётом](reports/build-50378942594.json) и журналом. Для резервного получения APK и обоих инструментов через GitHub API проверено побайтное совпадение файлов. |
| Android 11 | [Эмулятор](https://github.com/ivangorox120-cpu/-777/actions/runs/50379946367) установил именно этот APK. Экран 2400 × 1080, плотность 420 dpi. Обе кнопки высотой 48 dp. Ширина «Пропустить» составила 101,7 dp, «Подписаться на канал» 171,8 dp. [Границы](reports/window-50379946367.json) не пересекаются. Кнопка «Назад» и нажатие снаружи оставляют окно открытым. Пропуск передаёт управление GameActivity ровно один раз. |

На эмуляторе сеть была выключена. Переход по ссылке проверен на JVM с имитацией обработчика. Проверка запуска заканчивается на передаче управления GameActivity. Она не включает загрузку игровых файлов или 3D-сцены.

Для повторения теста логики окна нужны JDK 21 и каталог lib из [dex-tools 2.4](https://github.com/pxb1988/dex2jar/releases/tag/v2.4). Запусти `python3 tests/dialog_test.py my-test.apk /путь/к/dex-tools-v2.4/lib`. Тест выполняет преобразованный код нового DEX с имитацией Android API. Он не запускает игру, не открывает Telegram и не заменяет тест на смартфоне.

## Графика

В `assets/main.obb.png` находится ZIP с исходным `DrunkenGoddess/Content/Paks/DrunkenGoddess-Android_ASTC.pak`. Патчер добавляет рядом отдельный `DrunkenGoddess-Android_ASTC_1_P.pak`. Перед подписью и в готовом APK скрипты читают три INI обратно и сверяют их содержимое. Подключение PAK к запущенному движку и действующие значения переменных без устройства не подтверждены.

| Исходный файл | Путь в новом пакете |
| --- | --- |
| Config/DefaultEngine.ini | DrunkenGoddess/Config/Android/AndroidEngine.ini |
| Config/DefaultDeviceProfiles.ini | DrunkenGoddess/Config/Android/AndroidDeviceProfiles.ini |
| Config/DefaultScalability.ini | DrunkenGoddess/Config/Android/AndroidScalability.ini |

Это целевые изменения для Android. Патчер объединяет SystemSettings с исходным AndroidEngine.ini. Замена всего DefaultEngine.ini в проекте потеряла бы карту старта, настройку интерфейса и другие параметры. Сохраняются Vulkan, Mobile HDR, мобильный отложенный рендеринг, FXAA, CustomDepth и штатная настройка Electra. Настройки не компилируют шейдеры и не перекодируют готовые текстуры.

| Настройка | Исходный профиль Android 0.2.2 | Профиль optimized |
| --- | --- | --- |
| r.ScreenPercentage | 75 | 70 |
| r.ShadowQuality в SystemSettings | 3 | 1 |
| Карты теней, включая CSM | 1024 | 512 |
| Лимит кадров в добавленном профиле | Не задан в исходном AndroidEngine.ini | 60 |
| Размытие движения, глубина резкости, блики линз, SSAO и SSR | Зависит от уровня качества | Выключены |

В сборке используются 12 имён профилей из фактического BaseDeviceProfiles.ini. Варианты Vulkan наследуются от семейств. Для Mali-G57 в этой версии предусмотрено общее правило Android_Unknown_Vulkan. Оно может сработать и на других GPU. Правила выбора профилей и драйверы сохранены.

| Семейство | r.MobileContentScaleFactor | r.Streaming.PoolSize, МБ |
| --- | ---: | ---: |
| Adreno 6xx | 1,0 | 384 |
| Adreno 7xx | 1,25 | 512 |
| Adreno 8xx | 1,5 | 640 |
| Mali-G71, G72, общий профиль Vulkan | 0,9 | 320 |
| Mali-G76, G77 | 1,0 | 384 |
| Mali-G78, Gx | 1,0 | 448 |
| Mali-G710, G7xx, G9xx, Gx Ultra | 1,25 | 512 |

Пул касается потоковых текстур UE. Он не ограничивает всю память, которую расходуют импортированные материалы и видеодекодер. Настройки самой игры могут менять разрешение во время работы. Значения SystemSettings имеют приоритет над частью параметров Scalability. В частности, уровень sg.ShadowQuality=0 не гарантирует полного исчезновения теней. Цель в 45–60 FPS соответствует 22,2–16,7 мс на кадр. Реальных измерений на Redmi Note 11 Pro 5G нет.

Справочные материалы Epic о [приоритете конфигураций](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.8), [профилях Android](https://dev.epicgames.com/documentation/en-us/unreal-engine/customizing-device-profiles-and-scalability-in-unreal-engine-projects-for-android?application_version=5.8) и [патчах PAK](https://dev.epicgames.com/documentation/en-us/unreal-engine/how-to-create-a-patch-in-unreal-engine?application_version=5.8).

## Ввод и размеры кнопок

В libUnreal.so найдены Android API для числа касаний, идентификатора пальца и действия. В DefaultInput.ini указаны EnhancedInput, DefaultTouchInterface=None, bUseMouseForTouch=False и сброс на потере фокуса. Это подтверждает доступные интерфейсы. Разделение движения и поворота камеры между пальцами зависит от кода сцены.

В четырёх открытых JSON интерфейса в OBB 0.2.2 найдено 12 кнопок DG_Pick/B0…B11. У начальных слотов Left=-9999 и размер 10×10 в единицах макета. Эти значения допускают последующее перемещение виджетов кодом. Они не показывают фактическую сенсорную область на экране. Статические позиции не менялись. В плеере есть собственный DGScalingRule. [UiData.cs](https://github.com/Hector6729/reflux-player/blob/v0.2.2/Importer/Data/UiData.cs) извлекает деревья виджетов. [sprite.rs](https://github.com/nyawave/famswap/blob/6b6b9e00b4ffeacb7e4604d23aa1a118ae9833f2/src/sprite.rs) работает с геометрией спрайтов, по ней нельзя определить область нажатия.

| Проверка на телефоне | Критерий |
| --- | --- |
| Удерживать движение слева и вести вторым пальцем справа, потом поменять порядок | Оба действия выполняются одновременно |
| Поднять первый палец, продолжая вести вторым. Повторить в обратном порядке | Оставшееся действие продолжается без скачка камеры |
| Свернуть и развернуть во время касания | Движение и камера не залипают |
| Коснуться центра и краёв каждой кнопки, затем области рядом | Срабатывает только выбранная кнопка. Камера не двигается от нажатия на UI |
| Сравнить stock и optimized в одной сцене с одинаковым разрешением и яркостью | После прогрева сравнить три замера по 60 секунд в каждом режиме. Отдельно записать просадки и нагрев |

## Импортёр и русский язык

- Для Linux применяется [поправка CLI](tools/importer-cli.patch) к временной копии Import.cs. Флаг `--help` печатает справку и возвращает 0. При пустом вводе команда возвращает 1 с сообщением о недопустимой папке. Оригинальные файлы и Android-импортёр не меняются.
- Сборка `Importer/Importer.csproj` через .NET SDK 10.0.405 прошла. В исходниках есть предупреждения CS8625 и CS8604 в FamAnimData.cs и CA2014 в Bc.cs. Они не заблокировали сборку. Полный импорт пользовательских файлов не выполнялся.
- Кодировщик из native/reflux_astc.cpp и native/astcenc собран под Linux x86_64. Успешно закодированы тестовые блоки 4×4 и 6×6. [Tex.cs](https://github.com/Hector6729/reflux-player/blob/v0.2.2/Importer/Tex.cs) использует 4×4 для карт нормалей и 6×6 для остальных телефонных текстур.
- [TextData.cs](https://github.com/Hector6729/reflux-player/blob/v0.2.2/Importer/Data/TextData.cs) преобразует DA_LocalizeTextData_* в `Data/Text/<таблица>.json` с полями langs и rows. Код ru ищется в langs. Позиция не фиксирована. [text.rs](https://github.com/nyawave/famswap/blob/6b6b9e00b4ffeacb7e4604d23aa1a118ae9833f2/src/text.rs) подтверждает ту же модель данных.
- Тест использует исходный TextData.Build с синтетическими экспортами вместо игровых архивов. Запись проходит через настоящий Ctx.Write. В тесте сохранены три формы строки, включая LocalizedString и SourceString, кавычки, «ё», «й», переносы и подстановки. JSON прочитан как строгий UTF-8 без BOM.
- Проверен FontData.FontFile на тестовой обёртке шрифта DejaVu Sans. Байты TTF совпали. В шрифте нашлись 32 из 32 проверяемых символов теста. Это не подтверждает покрытие конкретных игровых шрифтов и порядок их подстановки.

Проверить каталог Data можно локально. Файлы игры остаются на устройстве.

```bash
python3 -m pip install fonttools==4.61.1
python3 tools/check_ru.py /путь/к/Pack/Data
```

Скрипт работает в режиме чтения. Он проверяет структуру строк, число языков, кодировку, повторяющиеся JSON-ключи и покрытие кириллицы в cmap каждого TTF. Покрытие по сумме шрифтов ещё не гарантирует отображение каждым виджетом. 

