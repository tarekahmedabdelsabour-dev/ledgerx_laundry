# تطبيقات ليدجر إكس للموبايل (أندرويد)

خمس تطبيقات من نفس الكود، كل واحد بيفتح بوابته من الخادم، وله أيقونة على شاشة الموبايل:

| التطبيق | يفتح | الملف |
|---|---|---|
| عميل المغسلة | `/laundry` | `LedgerX-Laundry-Customer.apk` |
| مندوب المغسلة | `/laundry-staff` | `LedgerX-Laundry-Driver.apk` |
| بوابة الموظف | `/my-hr` | `LedgerX-Employee.apk` |
| مندوب المبيعات | `/salesman` | `LedgerX-Salesman.apk` |
| سائق ليدجر إكس (النقل) | `/driver` | `LedgerX-Fleet-Driver.apk` |

التطبيق غلاف بسيط: شاشة بتسأل عن عنوان الخادم مرة واحدة وتفتكره، وبعدها بتفتح البوابة. كل البيانات والدخول بيتم على الخادم نفسه. التطبيقات التلاتة الأخيرة بتطلب إذن الموقع (GPS) لما الصفحة تحتاجه.

## البناء (على GitHub، مفيش حاجة تتركّب على جهازك)
1. افتح المستودع على GitHub ← تبويب **Actions** ← **Build Android apps** ← **Run workflow**.
2. اتركه فاضي لحد ما يبقى عندك دومين. بعد الدومين اكتب `https://your-domain.com` وكده التطبيق بيتقفل عليه.
3. استنى حوالي 10 دقايق. هيظهر **Release** جديد فيه الملفين.

## التثبيت من الرابط
- عميل المغسلة: `https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry/releases/latest/download/LedgerX-Laundry-Customer.apk`
- مندوب المغسلة: `https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry/releases/latest/download/LedgerX-Laundry-Driver.apk`
- الموظف: `https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry/releases/latest/download/LedgerX-Employee.apk`
- مندوب المبيعات: `https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry/releases/latest/download/LedgerX-Salesman.apk`
- سائق النقل: `https://github.com/tarekahmedabdelsabour-dev/ledgerx_laundry/releases/latest/download/LedgerX-Fleet-Driver.apk`

على الموبايل: افتح الرابط، نزّل الملف، وافتحه. أول مرة أندرويد بيطلب تسمح للمتصفح بـ "تثبيت تطبيقات من مصادر غير معروفة".

## أول فتح
اكتب عنوان الخادم (مثلاً رابط النفق الحالي) واضغط اتصال. لتغيير الخادم بعدها اضغط **تغيير الخادم** في شاشة الاتصال.
رابط النفق المجاني بيتغيّر كل مرة، فلحد الدومين هتكتب الجديد كل مرة.

## التوقيع (مهم للتحديثات)
- من غير إعدادات، كل بناء بيتوقّع بمفتاح مؤقت، فتحديث التطبيق يحتاج حذف القديم الأول.
- لتحديث بدون حذف: في GitHub ← Settings ← Secrets ← Actions أضف بنفسك: `ANDROID_KEYSTORE_BASE64` و`KEYSTORE_PASSWORD` و`KEY_ALIAS` و`KEY_PASSWORD`. لا تبعتهم في أي محادثة.

## الحدود
- **iPhone:** مفيش APK لآيفون. الحل تثبيت الصفحة من سفاري (إضافة للشاشة الرئيسية) أو App Store بعد الدومين.
- جُرّب بناء تطبيق المغسلة وتثبيته وفتح شاشة الاتصال على موبايل فعلي. **لم يُجرَّب بعد:** تسجيل الدخول داخل التطبيق، والكاميرا ورفع الصور، وإذن الموقع (GPS) في التطبيقات التلاتة الجديدة، وبناؤها.
