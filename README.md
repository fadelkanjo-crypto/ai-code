# AI Code

**لغة برمجة تجريبية بالعربي والإنكليزي: ملف واحد قصير بيطلع منه صفحة ويب كاملة، أو سيرفر صغير مع واجهته.**
**An experimental programming language: one short file becomes a full offline web page, or a small server with its own interface.**

فكرة وتطوير المشروع: **فاضل كنجو**
Concept and project: **Fadel Alkanjo (فاضل كنجو)**

الإصدار الحالي: **0.8.1** · بايثون 3.10 أو أحدث · بدون أي مكتبة خارجية

[العربية](#العربية) · [English](#english)

---

## العربية

### شو هي AI Code؟

AI Code لغة برمجة تجريبية، كتابتها قريبة من Dart، ومترجمها مكتوب ببايثون. بتكتب ملف `.aic` من كم سطر، وAI Code بتحوّله لصفحة ويب جاهزة بتشتغل بدون إنترنت، أو لسيرفر محلي كامل مع النماذج والصلاحيات. ما بتحتاج تنزّل أي حزمة: بايثون لحاله بيكفي.

مثال: هالسبع أسطر بيطلع منها تطبيق ملاحظات عربي كامل بصفحة HTML واحدة:

```text
notes "دفتر أفكاري" {
  locale "ar";
  storage "notes-demo";
  input "ملاحظتك";
  save "احفظ الملاحظة";
  list "افتح القائمة";
}
```

### الميزات

1. **لغة بأنواع واضحة:** `int` و`text` و`bool`، ودوال بأنواع، ومتغيرات `final` ثابتة، ونقطة بداية `void main()`.
2. **حماية الأسرار قبل التشغيل:** لكل نوع نسخة `secret`. المترجم بيفحص البرنامج كله قبل ما يشتغل، وإذا حاولت تطبع قيمة سرية بيرفضه بالخطأ `E_SECRET_OUTPUT` وما بيطبع ولا حرف.
3. **صفحة ويب بأمر واحد:** `build_web.py` بيحوّل ملف `.aic` لملف HTML واحد بيشتغل بدون سيرفر وبدون إنترنت، بالعربي من اليمين لليسار أو بالإنكليزي.
4. **تطبيق ملاحظات جاهز:** شاشتين (كتابة وقائمة)، تخزين داخل المتصفح بس، لحد 40 ملاحظة كل وحدة 240 حرف، وسياسة أمان (CSP) بتمنع أي اتصال خارجي.
5. **سيرفر كامل من 5 أسطر:** `build_fullstack.py` بيطلع سيرفر بايثون مستقل فيه نموذج طلبات عربي، ودور مقدّم الطلب ودور المراجع، وكل مكتب بيشوف طلباته بس.
6. **أمان مبني بالسيرفر:** بيشتغل على جهازك بس (127.0.0.1)، كود دخول لمرة وحدة لكل مستخدم، جلسات بتنتهي، فحص المصدر ورمز لكل جلسة قبل أي تعديل، واستعلامات SQL آمنة.
7. **حفظ وسجل تدقيق:** قاعدة بيانات SQLite على القرص، سجل مربوط بيكشف أي تعديل من برّا، ونقطة تحقق (checkpoint) للنسخ الاحتياطي والاسترجاع.
8. **محرر مرئي بدون إنترنت:** صفحة `preview/private-studio.html` بتضيف فيها الشاشة والحقل والأدوار باللمس أو الكيبورد أو السحب، وبتصدّر ملف `service.aic`.
9. **بوابة جودة للاقتراحات:** `quality_gate.py` بيقارن لحد 4 نسخ مقترحة من التطبيق، وبيقبل بس النسخة اللي فعلاً أحسن وما كسرت شي.
10. **عقد نيّة لأدوات الذكاء الاصطناعي:** `app_contract.py` بيحوّل طلبك المكتوب لعقد واضح ببصمة SHA-256، وما بيمرّر اقتراح أداة الذكاء الاصطناعي إلا إذا طابق العقد اللي وافقت عليه.
11. **سياسة "loopback-only" من المترجم نفسه:** أي سياسة تانية مرفوضة قبل ما يطلع الكود.

### التشغيل

بدك بايثون 3.10 أو أحدث، وبس.

```sh
git clone https://github.com/fadelkanjo-crypto/ai-code.git
cd ai-code
python aicode.py run examples/hello.aic          # بيطبع تحية والرقم 26
python aicode.py run examples/denied.aic         # بيرفض البرنامج لأنه بيسرّب قيمة سرية
python build_web.py examples/notes.aic notes.html
python build_fullstack.py examples/service.aic my-service.py
python my-service.py --lab
python -m unittest -v                            # كل الاختبارات
```

لتجربة صفحة الملاحظات مع الحفظ، افتحها من سيرفر محلي:

```sh
python -m http.server 8787 --bind 127.0.0.1
```

وبعدين افتح `http://127.0.0.1:8787/notes.html`.

### حدود هالإصدار

- هاد مشروع تجريبي، مو جاهز لبيانات حقيقية أو حساسة، ومو سيرفر للإنترنت.
- اللغة لسا ما فيها `if` ولا حلقات تكرار.
- الواجهات المولّدة صفحات ويب، مو تطبيقات أندرويد أو آيفون أصلية.
- ما في TLS ولا نظام هويات حقيقي ولا مراجعة أمنية مستقلة.
- التفاصيل التقنية الكاملة بالإنكليزي موجودة بملف [TECHNICAL.md](TECHNICAL.md).

### المساهمة

جرّبها، وافتح Issue بأي خطأ أو فكرة.

---

## English

### What is AI Code?

AI Code is an experimental programming language with a Dart-inspired syntax and a Python front end. You write a short `.aic` file, and AI Code turns it into a ready offline web page, or a complete local server with forms and permissions. No packages to install: Python is enough.

### Features

1. **Typed language:** `int`, `text`, `bool`, typed functions, immutable `final` variables, `void main()` entry point.
2. **Secrets checked before running:** every type has a `secret` counterpart. The whole program is checked first; printing a secret value is rejected with `E_SECRET_OUTPUT` and nothing is printed.
3. **Web page in one command:** `build_web.py` compiles a `.aic` file into one standalone HTML file that runs without a server or internet, Arabic right-to-left or English left-to-right.
4. **Notes app profile:** two views (write and list), browser-only storage, up to 40 notes of 240 characters, and a strict Content Security Policy with no outside connections.
5. **Full server from five lines:** `build_fullstack.py` generates a standalone Python server with an Arabic request form, applicant and reviewer roles, and per-office visibility.
6. **Security in the server:** loopback-only (127.0.0.1), single-use access codes per user, expiring sessions, origin and per-session token checks on every change, parameterized SQL.
7. **Durable records and audit:** on-disk SQLite, a linked audit chain that reveals outside edits, and checkpoints for backup and restore.
8. **Offline visual editor:** `preview/private-studio.html` lets you add the screen, field and roles by tap, keyboard or drag, then export `service.aic`.
9. **Quality gate:** `quality_gate.py` compares up to four proposed versions and only accepts one that is strictly better and breaks nothing.
10. **Intent contract for AI tools:** `app_contract.py` turns a written brief into a SHA-256-fingerprinted contract and only accepts AI-proposed changes that match what you approved.
11. **Compiler-owned "loopback-only" policy:** any other policy is rejected before code is generated.

### Quick start

Requires Python 3.10 or newer, nothing else.

```sh
git clone https://github.com/fadelkanjo-crypto/ai-code.git
cd ai-code
python aicode.py run examples/hello.aic
python aicode.py run examples/denied.aic
python build_web.py examples/notes.aic notes.html
python build_fullstack.py examples/service.aic my-service.py
python my-service.py --lab
python -m unittest -v
```

### Limits of this version

- Experimental: not for real or sensitive data, not an internet-facing server.
- No `if` or loops in the core language yet.
- Generated interfaces are web pages, not native Android or iOS apps.
- No TLS, real identity system or independent security review.
- Full technical notes: [TECHNICAL.md](TECHNICAL.md).

---

© فاضل كنجو · Fadel Alkanjo. Apache License 2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).
