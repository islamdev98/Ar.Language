# bytecode الـ VM المستقل — ar language (ltc)

يصف هذا الملف المسار التنفيذي المستقل **AST → bytecode → VM** الذي يستخدمه
`ar run` لتنفيذ ملفات `.ar` و`.arbc` دون توليد كود Python. يبقى `ar compile`
ومولّد `codegen.py` متاحين للتصدير إلى Python ولتوافق المحرر.

## 1) نموذج التنفيذ

- الـ VM آلة مكدس (stack machine) ذات إطارات استدعاء (`Frame`) لكل دالة أو
  صنف أو فهم ضمني أو مولّد.
- لكل إطار: `globals` مشتركة، `locals` خاصة، `stack` للقيم، `ip` كمؤشر
  التعليمات، `blocks` لكتل الحماية (except/finally/with)، و`is_class` للصنف.
- القراءة من النطاق (`GET`/`LOAD`) تبحث في: locals الإطار الحالي، ثم الآباء
  مع **تخطي إطارات الأصناف** (كما في Python: métodos لا ترى خصائص الصنف دون
  `ذاتية.`)، ثم globals، ثم ترفع `NameError`.
- `CALL` يدعم: positional، `*args`، keyword، `**kwargs`، القيم الافتراضية،
  `posonly`، `vararg`، `kwonly`، `kwarg`، والتحقق من التكرار والمعاملات
  المجهولة. دوال الـ VM (`ArFunction`) قابلة للاستدعاء من كود Python أيضًا
  (لذلك تعمل callbacks مع `مرتب`/`طبق`/`صفي` وواجهات tkinter).
- لا يوجد تتبّع ذيل ولا خيوط متزامنة؛ التنفيذ متسلسل داخل `VM.execute`.

## 2) صيغة `.arbc`

ملف `.arbc` هو JSON بترميز UTF-8:

```json
{
  "format": "arbc",
  "version": 1,
  "code": {
    "name": "<module>",
    "params": [],
    "defaults": 0,
    "param_kinds": [],
    "default_flags": [],
    "instructions": [
      {"op": "CONST", "arg": 42, "line": 1, "col": 5},
      {"op": "STORE", "arg": "ن", "line": 1, "col": 1},
      {"op": "RETURN", "arg": null, "line": 1, "col": 1}
    ]
  }
}
```

- `params`: أسماء المعاملات بالترتيب.
- `param_kinds`: نوع كل معامل (`arg`, `posonly`, `vararg`, `kwonly`, `kwarg`).
- `default_flags`: هل للمعامل قيمة افتراضية.
- `defaults`: عدد القيم الافتراضية (للتوافق مع الإصدار الأول من الترميز).
- `line`/`col`: موقع التعليمة في ملف المصدر لتقارير الأخطاء.
- قيم `arg` الخاصة:
  - `{"$tuple": [...]}`: tuple قد تتضمن عناصر مُرمّزة.
  - `{"$code": {...}}`: كود متداخل (دالة/فئة/فهم ضمني).
  - `{"$bytes": [..]}`: ثابت `bytes`.

`bytecode.load` يتحقق من `format` و`version` ويرفض غير المتوافق برسالة
`ملف bytecode غير متوافق`.

## 3) مجموعة التعليمات

### الثوابت والمكدس
| الأمر | المعنى |
|---|---|
| `CONST arg` | دفع ثابت |
| `POP` | حذف أعلى المكدس |
| `DUP` | تكرار الأعلى |
| `SWAP` | تبديل أعلى قيمتين |
| `DUP2` | تكرار أعلى قيمتين (للإسناد المركّب على عنصر) |
| `ROT3` | تدوير `[a,b,c] → [c,a,b]` |

### الأسماء والخصائص والعناصر
| الأمر | المعنى |
|---|---|
| `LOAD name` | قراءة اسم من النطاق |
| `STORE name` | كتابة اسم في `locals` الحالي |
| `DELETE name` | حذف اسم (يرفع `NameError` إن لم يوجد) |
| `GET_ATTR / SET_ATTR / DELETE_ATTR attr` | خصائص الكائن |
| `GET_ITEM / SET_ITEM / DELETE_ITEM` | فهرسة `obj[key]` |
| `SLICE` | بناء `slice(lower, upper, step)` |

### بناء القيم والتفكيك
| الأمر | المعنى |
|---|---|
| `BUILD_LIST/TUPLE/SET n` | بناء تسلسل من `n` قيمة |
| `BUILD_DICT n` | بناء قاموس من `n` زوج مفتاح/قيمة |
| `LIST_APPEND_TOP / SET_ADD_TOP` | إضافة قيمة لأعلى المكدس (قائمة/مجموعة) |
| `LIST_EXTEND_TOP / SET_UPDATE_TOP` | فرد/تحديث من iterable (`*` داخل القوائم/المجموعات) |
| `DICT_SET_TOP / DICT_UPDATE_TOP` | إضافة/دمج قاموس (`**` داخل القاموس) |
| `LIST_TO_TUPLE` | تحويل قائمة إلى tuple |
| `UNPACK n` | تفكيك iterable إلى `n` قيمة ودفعها |
| `UNPACK_EX (before, after)` | تفكيك نجمي مع قائمة وسطى |

### العمليات والمقارنات
| الأمر | المعنى |
|---|---|
| `BINARY op` | عملية ثنائية (`+ - * / // % ** & | ^ << >>`) |
| `AUG_BINARY op` | عملية مركّبة في-المكان (`+=`, `*=`...) |
| `UNARY op` | أحادي (`+ - ~ not`) |
| `COMPARE op` | مقارنة واحدة |
| `COMPARE_KEEP op` | مقارنة في سلسلة مع الإبقاء على الطرف الأيمن للاختصار |

### القفز والحلقات
| الأمر | المعنى |
|---|---|
| `JUMP target` | قفز غير مشروط |
| `JUMP_IF_FALSE / JUMP_IF_TRUE target` | قفز مع استهلاك الشرط |
| `JUMP_IF_FALSE_KEEP / JUMP_IF_TRUE_KEEP target` | قفز مع إبقاء الشرط (لـ `و`/`أو` والاختصار) |
| `ITER` | تحويل أعلى المكدس إلى iterator |
| `FOR_ITER target` | جلب العنصر التالي أو القفز عند النهاية |

### الاستدعاء والتعريف والاستيراد
| الأمر | المعنى |
|---|---|
| `CALL (pos_flags, kw_names)` | استدعاء دالة/صنف مع دعم `*` و`**` |
| `MAKE_FUNCTION code` | بناء `ArFunction` مع سحب القيم الافتراضية من المكدس |
| `MAKE_CLASS (name, code, base_count)` | تنفيذ جسم الصنف وبناء النوع |
| `IMPORT (module, target)` | `import` |
| `IMPORT_FROM (module, name, target)` | `from ... import name` و`*` |
| `FSTRING source` | تقييم f-string عبر نطاق الإطار (مرجعي حاليًا) |

### الفهم الضمني والمولّدات
| الأمر | المعنى |
|---|---|
| `RUN_COMP (kind, code)` | تشغيل كود فهم ضمني؛ `kind` = `list/set/dict/gen` |
| `COMP_APPEND` | إضافة عنصر للقائمة/المجموعة الناتجة |
| `COMP_SETITEM` | إضافة زوج مفتاح/قيمة للقاموس الناتج |
| `COMP_YIELD` | إيقاف إطار مولّد مؤقتًا وإرجاع عنصر (تعبير `GeneratorExp` كسول) |

### الاستثناءات والكتل و`with`
| الأمر | المعنى |
|---|---|
| `SETUP_EXCEPT handler` | تسجيل كتلة `except` بقفزة إلى المعالج |
| `SETUP_FINALLY handler` | تسجيل كتلة `finally` بقفزة إلى جسمها |
| `ENTER_FINALLY` | دخول جسم `finally` من المسار العادي (بدون pending) |
| `POP_BLOCK` | إنهاء أعلى كتلة وحذف ما فوق عمق المكدس المحفوظ |
| `EXCEPT_MATCH` | فحص `isinstance(exc, exc_type)` |
| `RERAISE` | إعادة رفع الاستثناء مع الحفاظ على التغليف الأصلي |
| `END_FINALLY` | إنهاء جسم `finally`: إعادة رفع استثناء معلّق أو إرجاع قيمة معلّقة |
| `WITH_ENTER` | استدعاء `__enter__` وتسجيل كتلة `with` |
| `WITH_EXIT` | استدعاء `__exit__(None, None, None)` للمسار العادي |
| `RAISE 0/1` | رفع استثناء (مع `cause` اختياري في `1`) |
| `RAISE_ASSERT` | رفع `AssertionError` مع رسالة `assert` |

### الإرجاع
| الأمر | المعنى |
|---|---|
| `RETURN` | إرجاع أعلى المكدس بعد تنفيذ كتل `with/finally` المعلّقة |

## 4) كتل `try/finally` و`with` بالتفصيل

- دفتر الكتل (`blocks`) يحتوي أنواعًا: `except`، `finally_guard`،
  `finally_body`، `with`.
- عند استثناء داخل `try`:
  - `except`: تُحذف الكتلة وتُدفع نسخة غير مغلّفة من الاستثناء إلى المكدس
    للانتقال إلى المعالج، مع حفظ التغليف في `exc_wrappers` لإعادة الرفع.
  - `with`: يُستدعى `__exit__(type, exc, tb)`؛ إن أرجع قيمة صادقة يُستأنف
    التنفيذ من `resume` (وهو موضع خروج المدير الخارجي التالي أو نهاية جملة
    `with`)، فيُستدعى خروج الخارجي بقيم `None` كما في Python.
  - `finally_guard`: تُستبدل بكتلة `finally_body` تحمل `pending=الاستثناء`
    ويقفز التنفيذ إلى جسم `finally`.
- عند `return` يُمرّ عبر كتل `with` (باستدعاء `__exit__(None, None, None)`)؛
  وعند الوصول إلى `finally_guard` تُستبدل بكتلة `finally_body` تحمل
  `pending=("return", value)`.
- `END_FINALLY` يعيد الاستثناء المعلّق أو ينفّذ الإرجاع المعلّق بعد انتهاء
  جسم `finally`. إذا وقع استثناء جديد أو `return` جديد داخل جسم `finally`
  فتُحذف الكتلة المعلّقة ويُلغى المعلّق القديم (كما في Python).
- `break`/`continue` داخل جسم `finally` يلغي المعلّق عبر `POP_BLOCK` قبل
  القفز. المترجم يُدرج جسم `finally` عند الخروج بـ `break`/`continue` من
  `try` مع عزل مؤقت لكتل المترجم كي لا تتكرر المعالجة.
- اسم الاستثناء في `except ... as name` يُحذف بعد انتهاء المعالج (المسار
  العادي) مثل Python.

## 5) القيود المعروفة حاليًا

- الدوال والمولّدات (`انبعث` كجملة `yield`) غير مدعومة في الـ VM بعد؛
  تعبيرات المولّد `(س لكل س في ...)` مدعومة وكسولة.
- `async`/`await` و`lambda` و`global`/`nonlocal` غير مدعومة في الـ parser
  وبالتالي في الـ VM.
- `FSTRING` تُقيَّم عبر `eval` على نسخة من نطاق الإطار (مرجعي للتوافق مع
  الصياغات الحالية).
- وسائط الصنف (`metaclass` وغيرها) غير مدعومة في `MAKE_CLASS`.
- بعض الميزات المتقدمة في Python مثل `@` (matmul) و`match` غير موجودة في
  صياغة اللغة أصلًا.
- مكتبة وقت التشغيل (`runtime.py` وواجهات tkinter/turtle) ما زالت جسرًا إلى
  Python؛ الـ VM يتولى تنفيذ كود اللغة نفسه.
