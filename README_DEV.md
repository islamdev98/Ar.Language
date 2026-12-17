# 🛠️ دليل المطوّر — سورس لغة ar (ltc) المُعاد بناؤه

> **ملاحظة مهمة:** السورس الأصلي للمشروع (كود المحرر والمترجم) لم يكن موجودًا في
> الريبو ولا على GitHub — الموجود كان فقط نسخ مترجمة بـ Nuitka (`AR_Editor.exe`).
> لذلك أُعيد بناء سورس كود مفتوح بالكامل متوافق مع الصياغة والمشاريع الموجودة،
> واستُخرجت جداول الكلمات المحجوزة من داخل النسخة المترجمة القديمة.

---

## 📁 هيكل المشروع

```
A:\Ar.Language\
├── ar.py                    # نقطة تشغيل اللغة (CLI)
├── AR_Editor.py             # نقطة تشغيل محرر AR Editor (PyQt6)
├── pyproject.toml           # إعدادات الحزمة (can pip install -e ".[editor]")
├── docs\spec\               # مواصفات اللغة (المرحلة 0)
│   ├── grammar.ebnf         # الصياغة الكاملة (EBNF)
│   ├── diagnostics.md       # رموز التشخيصات AR1xx/AR2xx/AR3xx
│   ├── types.md             # نظام الأنواع التدريجي (المرحلة 2)
│   ├── bytecode.md          # صيغة .arbc ومجموعة تعليمات الـ VM (المرحلة 3)
│   └── conformance.md       # قواعد اختبارات المطابقة
├── src\ar_lang\
│   ├── __init__.py
│   ├── keywords.py          # جداول الكلمات المحجوزة (المصدر الوحيد للحقيقة)
│   ├── normalize.py         # تطبيع الكلمات المحجوزة (همزات/تشكيل/تاء مربوطة)
│   ├── tokens.py            # تعريف Token وأنواع الرموز
│   ├── lexer.py             # المحلل المعجمي (NEWLINE/INDENT/DEDENT، f-strings)
│   ├── ast_nodes.py         # عقد الشجرة المجردة (AST) + TypeExpr + Span
│   ├── parser.py            # المحلل النحوي (recursive descent) → AST
│   ├── diagnostics.py       # Diagnostic + TranslationError + رموز ARxxx
│   ├── semantic.py          # التحليل الدلالي: النطاقات، أسماء غير معرّفة، سياق الجمل
│   ├── typesys.py           # تمثيل الأنواع وقواعد التوافق (Gradual Typing)
│   ├── typechecker.py       # فاحص الأنواع الساكن (استنتاج + فحص التعليقات)
│   ├── codegen.py           # مولّد كود Python من AST (Backend المرحلة 1)
│   ├── bytecode.py          # مترجم AST → bytecode + تسلسل .arbc (المرحلة 3)
│   ├── vm.py                # الآلة الافتراضية المستقلة (المرحلة 3)
│   ├── frontend.py          # خط أنابيب التحليل الموحّد (لكل التشخيصات)
│   ├── translator.py        # واجهة translate/translate_file عبر المسار الجديد
│   ├── runtime.py           # وقت التشغيل: الدوال المدمجة + tkinter + turtle + random + math...
│   ├── cli.py               # أوامر: run / compile / check / keywords
│   └── __main__.py
├── src\ar_editor\           # محرر AR Editor (PyQt6) — واجهة عربية RTL
│   ├── main.py / __main__.py # نقطة التشغيل
│   ├── mainwindow.py        # النافذة الرئيسية: قوائم، شريط أدوات، تبويبات، تشغيل، جلسة
│   ├── editor.py            # محرر الأكواد: أرقام أسطر، إكمال، طي/تعليق، بحث، أخطاء
│   ├── highlighter.py       # تلوين الصياغة (keywords + نصوص + تعليقات + دوال)
│   ├── explorer.py          # مستكشف المشروع + مخطط الرموز (Outline)
│   ├── finder.py            # شريط البحث والاستبدال
│   ├── console.py           # كونسول تشغيل مع إدخال تفاعلي (QProcess)
│   ├── problems.py          # لوحة المشاكل والأخطاء
│   ├── welcome.py           # صفحة الترحيب + الأمثلة + الملفات الأخيرة
│   ├── dialogs.py           # الإعدادات، الاختصارات، الانتقال لسطر، حول
│   ├── theme.py             # المظهر الداكن/الفاتح
│   └── icons.py             # أيقونات مرسومة برمجيًا
├── tests\
│   ├── test_ar_lang.py      # اختبارات اللغة الأساسية (15)
│   ├── test_frontend.py     # lexer/parser/semantic/CLI check (21)
│   ├── test_types.py        # نظام الأنواع التدريجي (20)
│   ├── test_conformance.py  # مشغّل اختبارات المطابقة (5)
│   ├── test_vm.py           # اختبارات bytecode والـ VM المستقل (17)
│   ├── conformance\valid\   # حالات صحيحة .ar + .out
│   ├── conformance\invalid\ # حالات خاطئة .ar + .codes
│   └── test_ar_editor.py    # اختبارات المحرر (14) — تعمل بدون شاشة
├── projects ( .ar)\         # المشاريع والأمثلة
├── AR_Editor.dist\          # النسخة القديمة المترجمة (مرجع فقط)
├── README.md
└── ar.language.syntax.md
```

---

## 🚀 أوامر التشغيل والبناء الكاملة

> تحتاج Python 3.10+ (تم الاختبار على 3.12). جميع الأوامر تُنفَّذ من داخل `A:\Ar.Language`.

### 1) تجهيز البيئة (مرة واحدة)

```powershell
python -m pip install --upgrade pip
python -m pip install PyQt6
# اختياري: تثبيت الحزمة والأوامر ar-lang و ar-editor
python -m pip install -e ".[editor]"
```

### 2) تشغيل اللغة ar (ltc)

```powershell
# تشغيل ملف .ar
python ar.py run "projects ( .ar)\calculator.ar"

# تشغيل ملف .ar مع تمرير وسائط للبرنامج
python ar.py run "projects ( .ar)\calculator.ar" arg1 arg2

# تحويل ملف .ar إلى Python قابل للتشغيل
python ar.py compile "projects ( .ar)\calculator.ar" -o calculator.py

# فحص ملف أو أكثر (معجمي + صياغي + دلالي + أنواع) وعرض الأخطاء برموز ARxxx
python ar.py check "projects ( .ar)\calculator.ar"
python ar.py check "projects ( .ar)\*.ar"

# عرض كل الكلمات المحجوزة والمكتبات
python ar.py keywords

# بعد التثبيت بـ pip install -e ".[editor]" يمكن استخدام:
ar-lang run "projects ( .ar)\calculator.ar"
ar-lang compile "projects ( .ar)\calculator.ar"
ar-lang check "projects ( .ar)\calculator.ar"
ar-lang keywords
```

### 3) تشغيل محرر AR Editor

```powershell
# تشغيل المحرر مباشرة من السورس
python AR_Editor.py

# أو فتح ملف معين مباشرة
python AR_Editor.py "projects ( .ar)\calculator.ar"

# أو بعد التثبيت بـ pip
ar-editor
ar-editor "projects ( .ar)\calculator.ar"
```

### 4) تشغيل الاختبارات (92 اختبارًا)

```powershell
# اختبارات اللغة الأساسية
python -m unittest tests.test_ar_lang -v

# اختبارات الواجهة الأمامية (lexer/parser/semantic) ونظام الأنواع
python -m unittest tests.test_frontend tests.test_types -v

# اختبارات bytecode والـ VM المستقل
python -m unittest tests.test_vm -v

# اختبارات المطابقة (conformance) — تشمل مسار Python ومسار الـ VM
python -m unittest tests.test_conformance -v

# اختبارات المحرر فقط (تعمل في وضع بدون شاشة)
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest tests.test_ar_editor -v

# كل الاختبارات
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests -v
```

### 4.1) بناء وتشغيل bytecode مستقل (`.arbc`)

المسار الافتراضي لـ `ar run` أصبح يمر عبر `AST → bytecode → VM` ولا يولّد
ملف Python للتنفيذ. يمكن حفظ الـ bytecode وتشغيله لاحقًا:

```powershell
# بناء ملف قابل للتشغيل بواسطة ar
python ar.py build "projects ( .ar)\calculator.ar" -o calculator.arbc

# تشغيل المصدر أو الـ bytecode مباشرة
python ar.py run "projects ( .ar)\calculator.ar"
python ar.py run calculator.arbc
```

الإصدار الحالي من الـ VM يدعم: القيم الأساسية، القوائم/القواميس/المجموعات
والتفكيك النجمي، الإسناد المركّب (بتقييم الهدف مرة واحدة)، العمليات
والمقارنات المتسلسلة، الشروط، الحلقات مع `وإلا` و`break/continue` عبر
`try/finally` و`with`، الدوال (القيم الافتراضية، `*args`، `**kwargs`،
kwonly، الإغلاقات، decorators)، الأصناف والطرق والوراثة، الاستيراد
(بما فيه `*`)، `try/except/else/finally` المتداخلة، `with` متعدد العناصر
مع كتم الاستثناءات، تعبيرات الفهم (list/set/dict) والمولّدات الكسولة،
و`f-strings`. التفاصيل الكاملة في `docs/spec/bytecode.md`.

القيود المتبقية: `async/await` و`lambda` و`global/nonlocal` و`yield` كجملة
دالة غير مدعومة (بينما `GeneratorExp` مدعوم)، و`FSTRING` تُقيَّم مرجعيًا
عبر نطاق الإطار، ووسائط الصنف (`metaclass`) غير مدعومة. يظل أمر `compile`
متاحًا لتحويل المصدر إلى Python عند الحاجة.

### 5) بناء ملفات تنفيذية (.exe) بـ PyInstaller (اختياري)

```powershell
python -m pip install pyinstaller

# (أ) بناء مشغّل اللغة ar.exe (كونسول)
pyinstaller --noconfirm --clean --onefile --console --name "ar" `
  --paths src `
  --hidden-import tkinter --hidden-import tkinter.ttk --hidden-import turtle `
  --collect-submodules ar_lang ar.py
# الناتج: dist\ar.exe

# (ب) بناء المحرر AR_Editor.exe (نافذة) مع تضمين ar.exe والأمثلة معه
pyinstaller --noconfirm --clean --onedir --windowed --name "AR_Editor" `
  --paths src `
  --add-binary "dist\ar.exe;." `
  --add-data "projects ( .ar);projects ( .ar)" `
  AR_Editor.py
# الناتج: dist\AR_Editor\AR_Editor.exe
# ملاحظة: الفاصلة المنقوطة ; في --add-binary و --add-data خاصة بـ Windows.
```

> في النسخة المبنية يبحث المحرر عن `ar.exe` بجوار `AR_Editor.exe` أو داخل مجلد الحزمة
> (`_internal`) لتشغيل ملفات `.ar`، وإن لم يجده يستدعي نفسه بالوضع الداخلي `--run-ar`.

> بديل أسرع من PyInstaller: يمكن تغليف التشغيل بملف دفعي بسيط `تشغيل.bat`:
> `@echo off` ثم `python "%~dp0AR_Editor.py" %*`.

---

## ⚙️ كيف يعمل المترجم؟ (المراحل 1 + 2 + 3)

المترجم لم يعد يستبدل كلمات داخل كود Python مباشرة؛ أصبح له خط أنابيب مستقل:

```
كود .ar
  → normalize (تطبيع الكلمات المحجوزة: همزات/تشكيل/تاء مربوطة/تطويل)
  → lexer.py (Tokens: NAME/KEYWORD/NUMBER/STRING/OP/NEWLINE/INDENT/DEDENT/EOF)
  → parser.py (AST مستقل في ast_nodes.py مع Span لكل عقدة)
  → semantic.py (نطاقات، أسماء غير معرّفة مع اقتراحات، return/break/continue/yield)
  → typechecker.py + typesys.py (نظام أنواع تدريجي عربي، AR3xx)
  ├─ ar run   → bytecode.py (AST → bytecode + .arbc) → vm.py (تنفيذ مستقل)
  └─ ar compile → codegen.py (توليد كود Python مكافئ) → runtime.py
```

- **`ar run`** ينفّذ عبر `AST → bytecode → VM` دون توليد Python.
- **`ar compile`** يصدّر Python عبر `codegen.py` للتوافق مع المحرر والأدوات.
- **`runtime.py`** يُحقن في مساحة أسماء البرنامج ويضيف أسماء عربية إلى
  موديولات `tkinter` / `random` / `math` / `time` / `turtle`، ويستدعيه الـ VM
  كجسر للمكتبة القياسية والواجهات.

1. **التطبيع** يُطبَّق فقط عند مطابقة الكلمات المحجوزة؛ أسماء المتغيرات التي يكتبها
   المستخدم تبقى كما هي (`قيمه` ≠ `قيمة`).
2. **الـ lexer** مستقل تمامًا عن `tokenize` القياسي: يتعامل مع الإزاحة (INDENT/DEDENT)،
   النصوص الثلاثية وf-strings، الفاصلة العربية `،` والفاصلة المنقوطة `؛`، والكلمات
   المحجوزة السياقية (`من`/`استورد`/`استخرج`)، ويُخرج رموزًا قياسية للـ parser.
3. **الـ parser** يبني شجرة AST كاملة (جمل، تعبيرات، تعليقات نوعية `TypeExpr`)،
   ويرفع `TranslationError` برمز `ARxxx` ورقم سطر وعمود واقتراح عند الخطأ.
4. **التحليل الدلالي** يتحقق من تعريف الأسماء قبل الاستخدام، النطاقات (ملف/دالة/صنف/
   فهم ضمني/إغلاقات)، وسياق الجمل (`ارجع`, `كسر`, `استمرار`, `انبعث`)، ويُصدر
   تحذيرًا `AR202` عند إعادة تعريف دالة/صنف بنفس الاسم.
5. **فاحص الأنواع التدريجي** اختياري التعليقات: `س: عدد = 5` و
   `دالة جمع(أ: عدد, ب: عدد) -> عدد:`؛ يستنتج الأنواع للكود غير المعلَّم ويعتبر
   `أي` متوافقًا مع كل شيء. التفاصيل في `docs/spec/types.md`.
6. **codegen** (لمسار `compile`) يولّد Python مع الحفاظ على الأسماء العربية، ويحوّل طرق مثل `.أضف()`
   و`.احصل()` ووسائط الواجهات عبر `ATTR_MAP` / `KWARG_NAMES`، ويضيف
   `from __future__ import annotations` عند وجود تعليقات نوع.
7. **bytecode + VM** (لمسار `run`): `bytecode.py` يحوّل AST إلى تعليمات مكدس
   قابلة للتسلسل بصيغة `.arbc` (JSON)، و`vm.py` ينفّذها بإطارات نطاق وكتل
   استثناءات/`with`/`finally` دون `exec` لمصدر Python. راجع
   `docs/spec/bytecode.md`.
8. **runtime.py** يُحقن في مساحة أسماء البرنامج ويضيف أسماء عربية إلى موديولات
   `tkinter` / `random` / `math` / `time` / `turtle`.

> `translator.translate` ما زالت الواجهة المتوافقة القديمة، لكنها الآن تستدعي
> lexer → parser → codegen. أمر `ar check` يستدعي `frontend.analyze_source`
> ليعرض كل التشخيصات مرة واحدة.

### مواصفات اللغة (المرحلة 0)

- `docs/spec/grammar.ebnf` — الصياغة الكاملة.
- `docs/spec/diagnostics.md` — كل رموز التشخيصات ومعانيها.
- `docs/spec/types.md` — نظام الأنواع التدريجي وقواعده.
- `docs/spec/bytecode.md` — صيغة `.arbc` ومجموعة تعليمات الـ VM والقيود.
- `docs/spec/conformance.md` — بنية اختبارات المطابقة.

---

## 🧩 قواعد مهمة في الصياغة

| الصياغة | المعنى |
|---|---|
| `اذا شرط:` / `أو شرط:` / `وإلا:` | `if` / `elif` / `else` (`أو` في أول السطر = elif، وفي وسط التعبير = or) |
| `و` / `او` / `أو` | `and` / `or` |
| `يساوي، لا_يساوي، أكبر، أصغر، أكبر_أو_يساوي، أصغر_أو_يساوي` | `== != > < >= <=` |
| `زائد، ناقص، ضرب، قسمة، باقي، أس` | `+ - * / % **` |
| `دالة` / `داله`، `منشئ` | `def`، `__init__` |
| `فئة`، `ذاتية`، `كائن_أساسي` | `class`، `self`، `super` |
| `حاول / امسك / أخيراً`، `مع ... كال`، `تجاوز`، `احذف` | `try/except/finally`، `with ... as`، `pass`، `del` |
| `استورد X كال Y`، `من X استخرج *` | `import X as Y`، `from X import *` |
| `لكل س في كرر(5):` | `for س in range(5):` |
| `س: عدد = 5`، `ق: قائمة[عدد]`، `د: قاموس[نص, عدد]` | تعليقات نوع تدريجية (فحص ساكن فقط) |
| `دالة جمع(أ: عدد, ب: عدد) -> عدد:` | دالة بأنواع معاملات وإرجاع |
| `عدد | لاشيء` أو `عدد أو لاشيء` | نوع اتحاد (Union) |
| `دالة(عدد, عدد) -> عدد` | نوع دالة (Higher-order) |

---

## 🗺️ خطوات التطوير المقترحة (Roadmap)

- [x] **المرحلة 0 — المواصفات واختبارات المطابقة**: `docs/spec/*` + `tests/conformance/`.
- [x] **المرحلة 1 — واجهة أمامية حقيقية**: lexer/parser/AST/semantic مستقلون + codegen من AST
  (مع الحفاظ على توافق كل مشاريع `.ar` التسعة والاختبارات القديمة).
- [x] **المرحلة 2 — نظام أنواع تدريجي**: أنواع عربية (`عدد`, `نص`, `قائمة[T]`, ...) وفحص ساكن
  برموز `AR3xx` مع استنتاج تلقائي للكود غير المعلَّم.
- [x] **مفسّر/VM مستقل (المرحلة 3)**: `AST → bytecode → VM` لتنفيذ `ar run`، وحفظ/تحميل `.arbc`،
  ودعم الاستثناءات والـ `with` والفهم الضمني والمولّدات الكسولة والديكوريشن والاستيراد.
- [ ] **دعم `من ... إلي ...` و`كرر` بخطوة** في الحلقات وصياغات عربية إضافية.
- [ ] **توسعة نظام الأنواع**: توريث الأصناف، Generics متقدمة، lambda/async في الـ parser.
- [ ] **ربط لوحة المشاكل في المحرر برموز `ARxxx`** من `frontend.analyze_source`.
- [x] **رسائل أخطاء بالعربية** مع رقم السطر واسم الملف (فحص الصياغة + أخطاء التشغيل داخل المحرر).
- [x] **إعادة بناء المحرر (AR Editor)** بـ PyQt6: واجهة عربية RTL، مظهر داكن/فاتح، تلوين صياغة،
  إكمال تلقائي، بحث/استبدال، مستكشف مشروع، مخطط رموز، كونسول تفاعلي، لوحة مشاكل، تصدير Python، جلسة محفوظة.
- [ ] **دعم الوسائط العربية `kwargs` في `ttk`** وباقي ودجات tkinter.
- [ ] **أداة بناء exe** لمشاريع .ar (PyInstaller).
- [ ] **مكتبة قياسية عربية إضافية** (ملفات JSON، تواريخ، شبكات...).
- [ ] **توثيق كامل** لكل كلمة محجوزة في `ar.language.syntax.md`.

---

## ⚠️ فروق/ملاحظات توافق

- `صفيف` حاليًا تساوي `list` (يمكن ربطها بـ `array.array` لاحقًا).
- بعض الكلمات الموجودة في النسخة القديمة لم تُستخدم في المشاريع التسعة (مثل `صنف`،
  `طريقة_ساكنة`، `ملف`...)، وتم دعم المعقول منها وإدراجه في `runtime.py`.
- الـ `AR_Editor.dist` والـ Setup القديمان مبقِيان كمرجع/نسخة قديمة فقط.
