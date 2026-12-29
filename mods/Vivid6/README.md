# Vivid6 - Vivid Visuals

[العربية](#العربية) | [English](#english)

**التنزيل / Download:** [Vivid6.zip](Vivid6.zip)

---

## العربية

### فكرة المود
مود إعدادات فقط: يضبط إعدادات الصورة في ملف `settings.ini` الخاص بمشغّل اللعبة، لتحصل على صورة فخمة وأداء ثابت. يستعمل DLSS بجودة Ultra Quality، وDLSS 5 (Neural Rendering)، وتوليد الإطارات DLSS 2x، والتوضيح AMD RCAS، والفلترة 16x. باقي الإعدادات على High أو Ultra، مع تخفيف خفيف لتفاصيل صغيرة لا تكاد تُرى، لراحة كرت الشاشة.

**ما لا يلمسه:** الحفظ والتقدم، وملفات اللعبة، والمودات الأخرى. لا يغيّر شيئًا في ويندوز، ولا يحذف أي ملف.

### الجهاز الذي جُرّب عليه
| القطعة | المواصفات |
|---|---|
| المعالج | AMD Ryzen 5 7600X |
| كرت الشاشة | NVIDIA RTX 5070 (12 GB VRAM) |
| الرام | 16 GB DDR5 |

- الأداء على هذا الجهاز ممتاز: **30 فريم حقيقي، تظهر 60 على الشاشة** بفضل توليد الإطارات، ثابتة بدون تقطيع يُذكر.
- **لا أعلم الأداء على الأجهزة الأخرى.**
- **الرام 16 GB:** قد تمتلئ أحيانًا امتلاءً بسيطًا جدًا. أغلق المتصفح والبرامج غير الضرورية قبل اللعب.
- **ذاكرة كرت الشاشة (VRAM):** اللعبة تستعمل نحو 8 GB منها مع هذا المود. كرت بذاكرة 12 GB أو أكثر يكفيها براحة، وهذا جيد. لكن ذاكرة الكرت لا تعوّض نقص الرام. وعلى كرت بذاكرة 8 GB قد يظهر بطء في تحميل الخامات أو تقطيع.
- **المطلوب:** كرت NVIDIA RTX من سلسلة 40 أو 50 لتوليد الإطارات، ومشغّل للعبة فيه ملفات توليد الإطارات من NVIDIA.

### التركيب التلقائي (موصى به)
1. أغلق اللعبة.
2. فك ضغط المجلد كاملًا.
3. افتح مجلد `Install` وشغّل `Install.bat`.
4. الصق مسار مجلد اللعبة (المجلد الذي فيه ملف تشغيلها)، ثم اضغط Enter. يمكنك بدل ذلك سحب مجلد اللعبة وإفلاته فوق `Install.bat`.
5. انتظر رسالة «تم التثبيت»، ثم شغّل اللعبة.

> إن ظهرت رسالة ويندوز «Windows protected your PC»، اضغط More info ثم Run anyway. الملف نصي، ويمكنك فتحه بالمفكرة وقراءته قبل تشغيله.

> قبل أي تغيير يحفظ المثبّت نسخة من إعداداتك في مجلد `vivid-visuals-backup` بجانب `settings.ini`. إن لم يجد ملف الإعدادات، شغّل اللعبة مرة حتى تصل للعالم، ثم أغلقها وأعد التثبيت.

### التركيب اليدوي
1. أغلق اللعبة.
2. افتح المجلد `data\7952987A` داخل مجلد مشغّل اللعبة. وإن لم تجده هناك فهو في `%LOCALAPPDATA%\larp\data\7952987A`.
3. انسخ `settings.ini` إلى مكان آمن كنسخة احتياطية.
4. افتح `Install\vivid-visuals.ini` و`settings.ini` في المفكرة (Notepad).
5. لكل سطر في `vivid-visuals.ini` بصيغة `الاسم = القيمة`، ابحث عن الاسم نفسه في `settings.ini` (Ctrl+F) وغيّر قيمته لتطابق. إن لم تجد الاسم فأضف السطر تحت القسم نفسه (`[picture]` أو `[untested]`).
6. احفظ `settings.ini` وشغّل اللعبة.

### إرجاع إعداداتك
1. أغلق اللعبة.
2. افتح مجلد `Restore` وشغّل `Restore.bat`.
3. الصق نفس مسار اللعبة واضغط Enter.

ترجع إعداداتك تمامًا كما كانت قبل التثبيت، ولا يُلمس أي شيء آخر. يدويًا: أعد نسختك الاحتياطية من `settings.ini` إلى مكانها.

---

## English

### What it is
A settings-only mod: it sets the picture options in the game runner's `settings.ini`, for a rich picture with steady performance. It uses DLSS Ultra Quality, DLSS 5 (Neural Rendering), DLSS frame generation 2x, AMD RCAS sharpening and 16x filtering. The rest is High or Ultra, with a light trim of small details that are hard to see, to give the graphics card some room.

**What it never touches:** saves and progress, game files, other mods. It changes nothing in Windows and deletes no file.

### Tested on
| Part | Spec |
|---|---|
| CPU | AMD Ryzen 5 7600X |
| GPU | NVIDIA RTX 5070 (12 GB VRAM) |
| RAM | 16 GB DDR5 |

- Excellent on this PC: **30 real frames, shown as 60** by frame generation, steady, with no stutter to speak of.
- **Performance on other PCs is not known.**
- **16 GB RAM:** it may now and then get very slightly full. Close the browser and programs you don't need before playing.
- **Graphics card memory (VRAM):** the game uses about 8 GB of it with this mod. A card with 12 GB or more holds that comfortably, which is good. But graphics card memory does not make up for too little system RAM. On an 8 GB card, textures may load slowly or stutter.
- **Needs:** an NVIDIA RTX 40 or 50 series card for frame generation, and a runner that has NVIDIA's frame generation files.

### Automatic install (recommended)
1. Close the game.
2. Extract the whole folder.
3. Open the `Install` folder and run `Install.bat`.
4. Paste the path of the game folder (the folder with its start program), then press Enter. You can also drag the game folder onto `Install.bat` instead.
5. Wait for "Installed", then start the game.

> If Windows shows "Windows protected your PC", click More info, then Run anyway. The file is plain text: you can open it in Notepad and read it first.

> Before changing anything, the installer keeps a copy of your settings in a `vivid-visuals-backup` folder next to `settings.ini`. If it cannot find the settings file, start the game once until you are in the world, close it, and run the installer again.

### Manual install
1. Close the game.
2. Open the `data\7952987A` folder inside the game runner's folder. If it is not there, it is in `%LOCALAPPDATA%\larp\data\7952987A`.
3. Copy `settings.ini` somewhere safe as a backup.
4. Open `Install\vivid-visuals.ini` and `settings.ini` in Notepad.
5. For each `name = value` line of `vivid-visuals.ini`, find the same name in `settings.ini` (Ctrl+F) and set the same value. If the name is missing, add the line under the same section (`[picture]` or `[untested]`).
6. Save `settings.ini` and start the game.

### Getting your settings back
1. Close the game.
2. Open the `Restore` folder and run `Restore.bat`.
3. Paste the same game path and press Enter.

Your settings come back exactly as they were before the install, and nothing else is touched. Manually: put your backup copy of `settings.ini` back in its place.
