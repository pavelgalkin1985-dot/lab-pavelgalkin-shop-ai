// Автоматически сгенерировано из data/catalog.json (bot/sync_catalog.py)
window.__LPG_CATALOG__ = {
  "shop": {
    "name": "Лаборатория Павла Галкина",
    "shortName": "Lab Павел Галкин",
    "subtitle": "Новогодняя распродажа AI-скиллов и рабочих пакетов для агентов",
    "salePrice": 150,
    "currency": "RUB",
    "currencySymbol": "₽",
    "promoDeadline": "2026-12-31T23:59:59+03:00",
    "promoLabel": "Новогодняя акция до 31 декабря",
    "telegramChannel": "https://t.me/photo_video_ai_moscow",
    "telegramChannelHandle": "@photo_video_ai_moscow",
    "botUsername": "lab_pavelgalkin_shop_bot",
    "siteUrl": "https://pavelgalkin1985-dot.github.io/lab-pavelgalkin-shop-ai/"
  },
  "categories": [
    {
      "id": "agents",
      "label": "3D, рост и дизайн (3)"
    },
    {
      "id": "all",
      "label": "Все продукты (5)"
    },
    {
      "id": "flagship",
      "label": "Флагманы (2)"
    },
    {
      "id": "audio",
      "label": "Озвучка"
    },
    {
      "id": "video",
      "label": "Видео и кино"
    }
  ],
  "products": [
    {
      "id": "voice-studio-2",
      "code": "vs2",
      "title": "Голосовая студия 2.0",
      "category": "audio",
      "categoryLabel": "Локальная AI-озвучка",
      "tier": "flagship",
      "featured": true,
      "basePrice": 2990,
      "price": 150,
      "image": "assets/img/voice-studio-2.png",
      "imageAlt": "Студийный конденсаторный микрофон в хвойном зимнем свете с латунной звуковой волной",
      "shortDesc": "Локальная веб-студия озвучки и клонирования голоса на русском без облачных подписок и лимитов. Запускается на вашем ПК.",
      "outcome": "Озвучивает сценарии вашим голосом с точными русскими ударениями, естественными паузами и автоматической очисткой шума.",
      "highlights": [
        "Клонирование голоса по 10–30 сек чистой речи на базе VoxCPM2 и русской модели Shtorm-VoxCPM2-RU",
        "Умные русские ударения (RUAccent), кликабельный редактор омографов и личный словарь произношений",
        "Встроенная очистка образца: отделение музыки Demucs, шумоподавление Fast-DPDFNet и DPDFNet 48 кГц, проверка гула 50/60 Гц",
        "Естественные паузы без нарезки вдохов, переозвучка одной выделенной фразы и сверка текста через faster-whisper",
        "Очередь озвучек на диске с экспортом готовых WAV, MP3 и JSON-отчёта"
      ],
      "inside": [
        "Чистая клиентская сборка веб-студии VoxCPM + voice-studio",
        "Ярлык запуска на Windows и локальный интерфейс 127.0.0.1:8766",
        "Скрипт автозагрузки открытых моделей VoxCPM2 и Shtorm-RU с HuggingFace",
        "Пошаговая инструкция развёртывания Python 3.11 + FFmpeg"
      ],
      "compatibility": [
        "Windows 10/11",
        "Python 3.11",
        "FFmpeg",
        "Локально на ПК"
      ],
      "deliveryFile": "products_private/01_voice_studio_2_client.zip",
      "formatLabel": "ZIP · Клиентская сборка + скрипт моделей"
    },
    {
      "id": "clip-director",
      "code": "cd",
      "title": "Режиссёр клипов",
      "category": "video",
      "categoryLabel": "AI-видеопродакшн",
      "tier": "flagship",
      "featured": true,
      "basePrice": 2490,
      "price": 150,
      "image": "assets/img/clip-director.png",
      "imageAlt": "Кинохлопушка и анаморфотный объектив с тёплым золотым бликом на хвойном фоне",
      "shortDesc": "Мульти-скилл плагин из 9 режиссёрских модулей: ведёт проект от трека и идеи до раскадровки, промптов и монтажа.",
      "outcome": "Превращает ИИ-агента в съёмочную группу с контролем физики, фотореализма, логотипов и экономией кредитов видеогенераторов.",
      "highlights": [
        "9 связанных модулей: Director Core 2.0, Драматург, Visual Art Director, Экшен, Реклама и Режиссёр монтажа",
        "7 профилей под актуальные видеогенераторы: Kling, Veo, Seedance, Wan, MiniMax/Hailuo, Gemini Omni Flash и MAGI-2",
        "Двойная проверка каждого промпта до выдачи, изоляция проектов и аварийная остановка при дефектах",
        "Карточка кадра VISUAL-16: композиция, оптика, свет, фактуры и раздельное описание героя и камеры",
        "Защита логотипов и QR-кодов, аудио-опора и алгоритм монтажной сборки с J/L-cut"
      ],
      "inside": [
        "Готовый плагин «Режиссёр клипов» v0.1.14 (9 SKILL.md модулей)",
        "30+ режиссёрских, операторских и монтажных справочников",
        "7 модельных профилей для генерации видео без слива токенов",
        "Скрипт проверки карточек check_state.py и русская инструкция установки"
      ],
      "compatibility": [
        "Antigravity",
        "Codex",
        "Claude Code",
        "Cursor"
      ],
      "deliveryFile": "products_private/02_clip_director.zip",
      "formatLabel": "ZIP · Плагин из 9 скиллов + 30 справочников"
    },
    {
      "id": "baku-blender-ai",
      "code": "baku",
      "title": "Baku — Blender для ИИ-агентов",
      "category": "agents",
      "categoryLabel": "3D + MCP / CLI",
      "tier": "tool",
      "featured": false,
      "basePrice": 990,
      "price": 150,
      "image": "assets/img/baku-blender.png",
      "imageAlt": "Геометрическая 3D-скульптура из матового стекла и латунных осей на тёмно-зелёной подставке",
      "shortDesc": "Скилл-пакет и быстрый запуск headless Blender от Anomaly: нейросеть строит 3D-сцены и анимацию без тяжёлого GUI.",
      "outcome": "Позволяет агенту собирать, освещать и анимировать 3D-объекты на Psychoscript со снимками состояния и откатом ошибок.",
      "highlights": [
        "Подключение к ИИ-агентам через встроенный MCP-сервер (ba mcp) или CLI",
        "Песочница Psychoscript на базе JavaScript с доступом к API Blender вместо небезопасного Python",
        "Снимки состояния сцены и точный откат изменений при неудачной генерации",
        "Постоянный «тёплый» процесс Blender — экономит ресурсы ПК и убирает перезагрузку сцен",
        "Работает на Windows, Linux и macOS на базе открытого движка Anomaly Baku"
      ],
      "inside": [
        "Авторский SKILL.md для управления Baku через MCP и Psychoscript",
        "Команды установки в 1 клик для Windows, macOS и Linux",
        "Готовый JSON-конфиг подключения MCP-сервера к агенту",
        "5 стартовых сценариев 3D-сцен и чек-лист работы со снимками отката"
      ],
      "compatibility": [
        "Windows / macOS / Linux",
        "MCP и CLI",
        "Antigravity / Claude Code / Codex"
      ],
      "sourceUrl": "https://anoma.ly/baku/",
      "deliveryFile": "products_private/03_baku_blender_ai_pack.zip",
      "formatLabel": "ZIP · Авторский SKILL.md + конфиг MCP"
    },
    {
      "id": "growth-teardown",
      "code": "gt",
      "title": "Growth Teardown — разбор конкурентов",
      "category": "agents",
      "categoryLabel": "Маркетинг и стратегия",
      "tier": "tool",
      "featured": false,
      "basePrice": 990,
      "price": 150,
      "image": "assets/img/growth-teardown.png",
      "imageAlt": "Латунный навигационный прибор и аккуратная рельефная диаграмма роста на тёплой бумаге",
      "shortDesc": "Скилл-пакет для разбора стратегии роста любой компании по одному запросу на базе 3 300+ инструментов данных.",
      "outcome": "Помогает проверить рынок, трафик и рекламу конкурентов ещё до написания первой строчки кода MVP.",
      "highlights": [
        "Разбор трафика и поисковых запросов конкурентов за последние 2 года",
        "Отслеживание рекламных кампаний, продуктовых запусков и партнёрских интеграций",
        "Сравнение конкурентов и выявление рабочих драйверов роста",
        "Формирование 5 конкретных стратегий развития под ваш продукт",
        "1 000 бесплатных кредитов ежемесячно на старте, работает в ChatGPT, Claude, Claude Code и Codex"
      ],
      "inside": [
        "Русский SKILL.md и пошаговая инструкция подключения Growth Teardown",
        "Шаблон сравнительной таблицы конкурентов и матрицы 5 стратегий",
        "Промпт-сценарии для проверки спроса перед сборкой MVP",
        "Чек-лист настройки в ChatGPT, Claude, Claude Code и Codex"
      ],
      "compatibility": [
        "ChatGPT",
        "Claude",
        "Claude Code",
        "Codex"
      ],
      "sourceUrl": "https://alexandria.firecrawl.dev/go/growth-teardown",
      "deliveryFile": "products_private/04_growth_teardown_pack.zip",
      "formatLabel": "ZIP · SKILL.md + промпт-матрица роста"
    },
    {
      "id": "juice-1-design",
      "code": "j1",
      "title": "Juice-1 — ИИ-дизайнер через MCP",
      "category": "agents",
      "categoryLabel": "Дизайн сайтов и UI",
      "tier": "tool",
      "featured": false,
      "basePrice": 990,
      "price": 150,
      "image": "assets/img/juice-1-design.png",
      "imageAlt": "Слои архитектурного макета интерфейса из матового стекла и латунных направляющих",
      "shortDesc": "Рабочий пакет подключения дизайн-модели Juice-1 к вашему ИИ-агенту: целостный дизайн и готовый HTML вместо шаблонов.",
      "outcome": "Агент сначала получает выверенную композицию, цвета и типографику от Juice-1, а затем собирает продакшн-код.",
      "highlights": [
        "Проектирует страницу целиком: композиция, типографика, палитра, графика и структура",
        "Предпросмотр концепции в браузере и выгрузка в чистый HTML-код",
        "Подключение к Claude Code, Codex и другим агентам через MCP",
        "Создана с упором на качество интерфейса (собственный бенчмарк Slop Off)",
        "Доступна бесплатная исследовательская версия в Playground на сайте проекта"
      ],
      "inside": [
        "Авторский SKILL.md пайплайна «Juice-1 концепт → чистый код агента»",
        "10 готовых дизайн-брифов для магазинов, лендингов и сервисов",
        "Инструкция подключения в Playground и через MCP",
        "Чек-лист переноса визуальной концепции в адаптивную вёрстку"
      ],
      "compatibility": [
        "Playground (веб)",
        "Claude Code (MCP)",
        "Codex (MCP)",
        "Antigravity"
      ],
      "sourceUrl": "https://tryjuice.ai/",
      "deliveryFile": "products_private/05_juice1_design_mcp_pack.zip",
      "formatLabel": "ZIP · SKILL.md + 10 дизайн-брифов MCP"
    }
  ]
};
