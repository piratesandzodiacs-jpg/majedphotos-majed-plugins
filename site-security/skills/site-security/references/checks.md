# الفحوص بالتفصيل

لكل فحص: **دوّر** (وين وشو تدوّر)، **صلّح** (حسب الإطار)، **تأكد** (كيف تثبت إنه انحلّ).
أوامر البحث أمثلة. استعمل Grep على المشروع، واستثني `node_modules` و`vendor` و`dist` و`.next`.

---

## 1. تسجيل الدخول والجلسات و2FA

**دوّر**
- مصادقة مكتوبة باليد: `jwt.sign`، `bcrypt.compare` جوّا route، `req.session.user =`، جداول `users` فيها `password` ومنطق دخول خاص.
- مدة الجلسة: `maxAge`، `expiresIn`، `SESSION_COOKIE_AGE`، `session.lifetime`. بلا قيمة أو قيمة طويلة كتير (شهور) = مشكلة.
- 2FA: `totp`، `otplib`، `speakeasy`، `pyotp`، `two_factor`.

**صلّح**
- استعمل مكتبة موثوقة بدل الكود اليدوي:
  - Next.js: Auth.js (NextAuth)، Clerk، أو Supabase Auth / Firebase Auth إذا المشروع عليهم.
  - Express: Passport أو مزوّد خارجي.
  - Django: `django.contrib.auth` + `django-allauth` / `django-otp`.
  - Laravel: Fortify / Breeze (فيهم 2FA جاهز).
- انتهاء الجلسة:
  - مطلقة: 7 أيام كحد أقصى للمواقع العادية، أقل للأدمن (8–12 ساعة).
  - بعد عدم نشاط: 30 دقيقة للأدمن.
  - إبطال الجلسة بالسيرفر عند الخروج وعند تغيير كلمة السر.
  - تجديد معرّف الجلسة بعد الدخول (session fixation).
- 2FA بـ TOTP (Google Authenticator / Authy):
  - صفحة تفعيل: QR + سر TOTP مخزّن مشفّر بالقاعدة.
  - تأكيد برمز قبل التفعيل.
  - 10 رموز احتياطية مخزّنة كـ hash.
  - بعد كلمة السر الصحيحة، إذا 2FA مفعّل: الجلسة "نص مسجّلة" لحد ما يدخل الرمز.
  - rate limit على إدخال الرمز (فحص 12).
  - إجباري للأدمن، اختياري للباقي.
  - مع Supabase Auth: `supabase.auth.mfa.enroll/challenge/verify`، وتحقق من `aal2` بالسيرفر وبالـ RLS للجداول الحساسة.

**تأكد**
- سجّل دخول، استنى انتهاء المدة (أو قصّرها بالتجربة)، وتأكد إنه الطلب التالي بيرجع 401 أو تحويل لصفحة الدخول.
- بعد الخروج: الكوكي القديم ما بيشتغل إذا رجّعته يدوياً.
- مع 2FA: الدخول بكلمة السر بس ما بيفتح الصفحات المحمية.

**اشرح للمستخدم** شو تغيّر بجمل قصيرة: "صار الدخول عن طريق X بدل الكود اليدوي، الجلسة بتنتهي بعد Y، وفي خيار 2FA من صفحة الإعدادات".

---

## 2. مفاتيح وكلمات سر بالكود

**دوّر**
- شغّل `python3 scripts/scan-secrets.py <dir>`.
- وكمان يدوياً: `apiKey:`، `secret`، `password =`، `Bearer `، `sk_live_`، `sk-`، `AIza`، `ghp_`، `xox`، `-----BEGIN`، روابط قواعد بيانات فيها كلمة سر (`postgres://user:pass@`، `mongodb+srv://user:pass@`).
- ملفات بتوصل للمتصفح: كل شي تحت `src/`، `app/`، `pages/`، `components/`، `public/`، وأي ملف عليه `"use client"`. وبعد البناء: `dist/`، `.next/static/`، `build/`.

**صلّح**
- انقل القيمة لـ `.env` (محلياً) ومتغيرات البيئة بالاستضافة (Vercel/Netlify/السيرفر).
- بالكود: `process.env.STRIPE_SECRET_KEY` / `os.environ["…"]` / `env('…')`.
- أي طلب بيحتاج السر لازم يصير بالسيرفر: API route، server action، edge function. المتصفح بيطلب من السيرفر، والسيرفر بيطلب من المزوّد.
- ضيف الاسم (بلا قيمة) لـ `.env.example`.
- المفتاح يلي كان بالكود **اعتبره مكشوف** ← فحص 25.

**تأكد**
- `npm run build` (أو ما يعادله)، وبعدين دوّر بملفات البناء الموجهة للمتصفح على أول حروف كل مفتاح: `grep -r "sk_live_" .next/static dist build`. لازم ما يطلع شي.

---

## 3. صلاحيات قاعدة البيانات

**دوّر**
- **Supabase / Postgres:**
  ```sql
  select schemaname, tablename, rowsecurity
  from pg_tables where schemaname = 'public' order by tablename;
  select * from pg_policies where schemaname = 'public';
  ```
  - `rowsecurity = false` = الجدول مفتوح لأي حد معه anon key.
  - سياسة `using (true)` على select/update/delete = مفتوح كمان.
  - إذا عندك أداة Supabase MCP: `list_tables` و`get_advisors` (security) بيطلعوا نفس الشي.
- **Firebase:** `firestore.rules` / `storage.rules`. `allow read, write: if true;` أو `if request.auth != null` لحالها (أي مستخدم مسجّل بيقرا بيانات الكل) = مشكلة.
- **ORM بالسيرفر (Prisma/Sequelize/Django/Eloquent):** كل استعلام لبيانات مستخدم لازم فيه `where userId = <المستخدم من الجلسة>`. دوّر على `findUnique({ where: { id: params.id } })` بلا فحص المالك (IDOR).

**صلّح**
- Supabase، لكل جدول فيه `user_id`:
  ```sql
  alter table public.orders enable row level security;
  create policy "own rows: select" on public.orders for select using ((select auth.uid()) = user_id);
  create policy "own rows: insert" on public.orders for insert with check ((select auth.uid()) = user_id);
  create policy "own rows: update" on public.orders for update using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
  create policy "own rows: delete" on public.orders for delete using ((select auth.uid()) = user_id);
  ```
- جداول عامة للقراءة (منتجات، مقالات): `for select using (true)` بس، والكتابة للأدمن فقط.
- جداول داخلية: RLS مفعّل وبلا أي سياسة = مسكّرة للمتصفح، مفتوحة لـ service role بالسيرفر بس.
- `service_role` key بالسيرفر بس، أبداً بالمتصفح.
- Firebase: `allow read, write: if request.auth != null && request.auth.uid == resource.data.userId;`
- ORM: ضيف فحص المالك بكل route، أو طبقة وحدة (`getOrderForUser(userId, orderId)`).
- **نفّذ على قاعدة حية بس بموافقة المستخدم.** جهّز ملف migration، اشرحه، واستنى "تمام".

**تأكد**
- بحسابين تجريبيين A وB: B يحاول يقرا/يعدّل صف لـ A (بالـ API أو بـ supabase-js مع anon key). لازم يرجع فاضي أو 403.
- بدون دخول: نفس الشي.

**التقرير:** لائحة بكل جدول كان مفتوح (اسمه، شو كان مفتوح: قراءة/كتابة/الكل، وشو صار).

---

## 4. HTTPS بس + HSTS

**دوّر:** `python3 scripts/probe-site.py https://domain` (بيطلب `http://` وبيشوف التحويل والهيدر).

**صلّح**
- Vercel / Netlify / Cloudflare Pages: HTTPS والتحويل تلقائي. HSTS: ضيفه بالهيدرز (فحص 14). Cloudflare: SSL/TLS ← Edge Certificates ← Always Use HTTPS + HSTS.
- Nginx:
  ```nginx
  server { listen 80; server_name example.com; return 301 https://$host$request_uri; }
  add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
  ```
- Express خلف proxy: `app.set('trust proxy', 1)` + تحويل إذا `req.secure` غلط، أو `helmet.hsts()`.
- Django: `SECURE_SSL_REDIRECT = True`، `SECURE_HSTS_SECONDS = 63072000`، `SECURE_HSTS_INCLUDE_SUBDOMAINS = True`، `SECURE_PROXY_SSL_HEADER` إذا خلف proxy.
- Laravel: `URL::forceScheme('https')` بالإنتاج + middleware أو إعداد السيرفر.
- ابدأ بـ `max-age` قصير (يوم) إذا مش متأكد إنه كل الدومينات الفرعية فيها HTTPS، وبعدين كبّره. لا تضيف `preload` بدون ما تشرح للمستخدم إنه صعب يرجع عنه.

**تأكد:** `curl -sI http://domain` ← 301/308 لـ `https://`. `curl -sI https://domain` ← فيه `strict-transport-security`.

---

## 5. تشفير كلمات السر

**دوّر**
- `md5(`، `sha1(`، `sha256(` على كلمة سر، `createHash`، تخزين `password` مباشرة، `base64` لكلمة السر.
- سجلات: `console.log(req.body)`، `logger.info(user)`، `print(request.POST)`، أي log لكائن فيه `password`.

**صلّح**
- Node: `argon2` (المفضّل) أو `bcrypt` (cost ≥ 12). Python: `argon2-cffi` أو `passlib`؛ Django بيستعمل PBKDF2 افتراضياً، خلّي `Argon2PasswordHasher` الأول بـ `PASSWORD_HASHERS`. Laravel: `Hash::make` (bcrypt/argon2 جاهزين).
- كلمات السر القديمة: rehash عند الدخول الناجح التالي (قارن بالطريقة القديمة، وخزّن بالجديدة).
- السجلات: احذف `password`/`token`/`secret` قبل الطباعة (redact list بالـ logger، مثل `pino({ redact: ['req.body.password', '*.password', '*.token'] })`).
- مع Supabase/Firebase/Auth.js: التشفير عند المزوّد. تأكد بس إنه ما في جدول خاص فيه كلمات سر.

**تأكد:** سجّل حساب تجريبي، وشوف الصف بالقاعدة: لازم يبدأ بـ `$argon2` أو `$2b$`. ودوّر بالسجلات على كلمة السر التجريبية: ما لازم تطلع.

---

## 6. فحص النماذج بالسيرفر

**دوّر:** كل route/action بيستقبل `req.body` / `formData` / `request.POST` ويستعمله مباشرة. فحص بالمتصفح بس (`required`، `min`، `pattern` بالـ HTML) ما بيحمي شي.

**صلّح**
- مخطط فحص بالسيرفر لكل نموذج: Zod / Valibot (JS)، Pydantic أو Django Forms (Python)، `$request->validate()` (Laravel).
  ```ts
  const OrderInput = z.object({
    productId: z.string().uuid(),
    quantity: z.number().int().min(1).max(100),
    note: z.string().trim().max(500).optional(),
    size: z.enum(["S", "M", "L"]),
  }).strict();
  const parsed = OrderInput.safeParse(body);
  if (!parsed.success) return Response.json({ error: "بيانات غير صحيحة" }, { status: 400 });
  ```
- ارفض الحقول الزايدة (`.strict()`) حتى ما حدا يبعت `role: "admin"` أو `price`.
- إيميل، هاتف، تاريخ: صيغة + حد منطقي.

**تأكد:** ابعت بـ curl: كمية `-1`، `0`، `1e9`، نص بدل رقم، حقل زايد `isAdmin: true`. كلهم لازم يرجعوا 400 وما يتخزّنوا.

---

## 7. XSS: نص المستخدم ينعرض كنص

**دوّر**
- `dangerouslySetInnerHTML`، `innerHTML =`، `outerHTML`، `insertAdjacentHTML`، `document.write`، `v-html`، `{@html` (Svelte)، `|safe` و`mark_safe` (Django)، `{!! !!}` (Laravel Blade)، `<%-` (EJS)، `Markup(` (Jinja).
- روابط من المستخدم بـ `href` (ممكن `javascript:`).

**صلّح**
- الافتراضي بـ React/Vue/Django/Blade (`{{ }}`) آمن. شيل الاستثناءات أو نضّف قبلها.
- إذا لازم HTML (محرّر نصوص، markdown): DOMPurify (`isomorphic-dompurify` بالسيرفر) أو `sanitize-html`، أو `nh3`/`bleach` بـ Python، مع قائمة وسوم مسموحة قصيرة.
- روابط: اسمح بس بـ `http:`/`https:`/`mailto:`.
- CSP (فحص 14) طبقة حماية تانية.

**تأكد:** احفظ تعليق/اسم فيه `<img src=x onerror=alert(1)>` و`<script>alert(1)</script>`، وافتح الصفحة: لازم ينعرض كنص وما يطلع alert.

---

## 8. صفحات ومسارات الأدمن

**دوّر**
- كل route تحت `/admin`، `/dashboard`، `/api/admin`، أو بيعمل حذف/تعديل لكل المستخدمين.
- فحص بالمتصفح بس: `if (user.role === 'admin')` جوّا component، أو إخفاء زر، أو middleware بيفحص وجود كوكي بس بدون صلاحية.
- Next.js: middleware لحاله ما بيكفي (ممكن يتجاوز). لازم فحص جوّا كل route handler / server action / صفحة سيرفر.

**صلّح**
- دالة وحدة `requireAdmin()` بتقرا الجلسة بالسيرفر، وبتجيب الدور من القاعدة (مش من كوكي أو JWT claim بيعدّله المستخدم)، وبترجع 401 (بدون دخول) أو 403 (مش أدمن).
- استدعيها بأول كل handler أدمن.
- RLS (فحص 3): عمليات الأدمن عن طريق السيرفر بـ service role بعد `requireAdmin()`، أو سياسات بتفحص جدول أدوار.

**تأكد**
- `python3 scripts/probe-site.py https://domain --admin-paths "/admin /api/admin/users"` (بدون دخول ← لازم 401/403/تحويل لصفحة الدخول، مش 200 مع بيانات).
- بحساب عادي تجريبي: نفس الطلبات بالكوكي تبعه ← لازم 403.

---

## 9. سجل الأحداث والتنبيه

**صلّح**
- جدول أو سجل منظّم `security_events`: `type` (login_failed / login_success / password_changed / password_reset_requested / admin_access / mfa_failed)، `user_id` أو الإيميل المجزّأ (hash)، `ip`، `user_agent`، `created_at`. **بلا كلمات سر وبلا توكنات.**
- سجّل بالسيرفر عند كل حدث.
- تنبيه: إذا أكتر من 10 محاولات فاشلة لنفس الحساب أو نفس IP خلال 15 دقيقة ← ابعت إيميل/Slack/Telegram/WhatsApp للمستخدم (مرة وحدة لكل نافذة، مش لكل محاولة).
  - كيف: cron/scheduled function كل 5 دقايق بيعدّ الصفوف، أو فحص مباشر عند كل فشل.
  - اسأل المستخدم وين بدّه التنبيه، وحط الـ webhook أو الإيميل بمتغير بيئة.
- الاحتفاظ: 90 يوم كفاية.

**تأكد:** اعمل 11 محاولة غلط بحساب تجريبي ← صفوف بالسجل + تنبيه واحد وصل.

---

## 10. SQL injection

**دوّر**
- دمج نصوص بالاستعلام: `` `SELECT … ${x}` ``، `"… WHERE id = " + id`، `f"SELECT … {x}"`، `"%s" % x`، `.format(` جوّا SQL، `DB::raw("… $x")`، `whereRaw("… $x")`، `$queryRawUnsafe`، `sequelize.query(` بنص مدموج، `.extra(` و`.raw(` بـ Django.
- كمان أسماء الأعمدة والترتيب (`ORDER BY ${sort}`).

**صلّح**
- معاملات: `db.query('SELECT * FROM users WHERE id = $1', [id])`، Prisma `` $queryRaw`… ${id}` `` (template آمن، مش `Unsafe`)، `cursor.execute("… WHERE id = %s", (id,))`، `whereRaw('id = ?', [$id])`.
- أسماء الأعمدة وترتيب الفرز: قائمة مسموحة (`["created_at", "price"].includes(sort)`).

**تأكد:** ابعت `' OR '1'='1` و`1; --` للحقول يلي تصلّحت ← خطأ فحص 400 أو نتيجة فاضية، مش كل الصفوف ومش خطأ SQL.

---

## 11. متغيرات البيئة: عامة ولا سرية

**دوّر**
- البادئات يلي بتوصل للمتصفح: `NEXT_PUBLIC_`، `VITE_`، `REACT_APP_`، `EXPO_PUBLIC_`، `PUBLIC_` (SvelteKit/Astro)، `NUXT_PUBLIC_`، `GATSBY_`.
- أي متغير بهالبادئات واسمه فيه `SECRET`، `SERVICE_ROLE`، `PRIVATE`، `PASSWORD`، `TOKEN`، أو مفتاح سري (Stripe `sk_`، OpenAI، …) = تسريب.
- `git ls-files | grep -E '(^|/)\.env'` (غير `.env.example`) = `.env` مرفوع.
- `python3 scripts/scan-secrets.py` بيعمل الاتنين.

**صلّح**
- اعمل جدول بكل متغير: الاسم، عام ولا سري، وين بينستعمل.
  - **عام (مسموح بالمتصفح):** رابط Supabase، anon/publishable key، Stripe `pk_`، Firebase web config، Google Maps key (مقيّد بالدومين).
  - **سري (سيرفر بس):** service role، Stripe `sk_`/`whsec_`، مفاتيح AI، SMTP، روابط قاعدة البيانات، JWT secret.
- شيل البادئة العامة عن السري، وانقل استعماله للسيرفر.
- `.gitignore`: `.env`، `.env.*`، `!.env.example`.
- إذا `.env` كان مرفوع: `git rm --cached .env` + كل يلي فيه يعتبر مكشوف (فحص 24/25).

**تأكد:** بناء الإنتاج، وبحث بملفات المتصفح عن كل قيمة سرية (فحص 2).

---

## 12. Rate limiting

**دوّر:** endpoints الدخول، التسجيل، استرجاع كلمة السر، إدخال رمز 2FA، وكل `/api/*`. دوّر على `express-rate-limit`، `@upstash/ratelimit`، `django-ratelimit`، `throttle:` (Laravel)، أو إعداد عند الاستضافة (Cloudflare/Vercel Firewall).

**صلّح**
- الدخول: 5 محاولات فاشلة لنفس الحساب أو IP ← حظر 15 دقيقة (429 مع `Retry-After`). العدّاد يرجع صفر بعد دخول ناجح.
- التسجيل واسترجاع كلمة السر: 5 بالساعة لكل IP.
- API عام: 60–100 بالدقيقة لكل مستخدم/IP.
- Serverless (Vercel/Netlify): الذاكرة ما بتنحفظ بين الطلبات، استعمل Redis/Upstash أو جدول بالقاعدة. Supabase Auth: فيه حدود مدمجة بـ Auth ← Rate Limits، تأكد منها.
- رسالة الحظر عامة: "محاولات كتيرة، جرّب بعد شوي".

**تأكد:** بموافقة المستخدم وحساب تجريبي: `python3 scripts/probe-site.py https://domain --rate https://domain/api/login --email test@…` ← المحاولة السادسة أو السابعة لازم 429.

---

## 13. CORS

**دوّر:** `cors()` بلا خيارات، `origin: '*'`، `origin: true`، `Access-Control-Allow-Origin: *` مع `credentials`، رد بيرجّع أي `Origin` بيوصله، `CORS_ALLOW_ALL_ORIGINS = True`، `config/cors.php` فيه `'*'`.

**صلّح**
- قائمة دومينات بالضبط: `https://example.com`، `https://www.example.com`، ودومين التطوير محلياً بس (`http://localhost:3000` حسب `NODE_ENV`).
- `credentials: true` بس إذا بتحتاجه، وأبداً مع `*`.
- إذا الـ API والموقع على نفس الدومين: ما بتحتاج CORS أصلاً، شيله.

**تأكد:** `curl -sI -H "Origin: https://evil.example" https://domain/api/…` ← لازم ما يرجع `access-control-allow-origin: https://evil.example` ولا `*`. (`probe-site.py` بيعمله.)

---

## 14. هيدرز الحماية

**صلّح**
- القيم البداية:
  ```
  Content-Security-Policy: default-src 'self'; img-src 'self' data: https:; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' https://<supabase/api>; frame-ancestors 'none'; base-uri 'self'; form-action 'self'
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Strict-Transport-Security: max-age=63072000; includeSubDomains
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  ```
- CSP بيكسر شغلات (سكربتات خارجية، analytics، خطوط). ابدأ بـ `Content-Security-Policy-Report-Only`، افتح كل الصفحات وشوف الكونسول، ضيف المصادر المطلوبة، وبعدين حوّله للإجباري.
- Next.js: `headers()` بـ `next.config.js` (أو middleware مع nonce للسكربتات). Express: `helmet()`. Django: `SecurityMiddleware` + `django-csp`. Vercel: `vercel.json` ← `headers`. Netlify: `_headers`. Nginx: `add_header … always;`.

**تأكد:** `probe-site.py` أو `curl -sI https://domain`، وافتح الصفحات الرئيسية بالمتصفح وتأكد ما في أخطاء CSP بالكونسول.

---

## 15. كوكيز الجلسة

**دوّر:** `res.cookie(`، `cookies().set(`، `Set-Cookie`، `SESSION_COOKIE_*`، `config/session.php`، `document.cookie =` لتوكن الجلسة، تخزين التوكن بـ `localStorage`.

**صلّح**
- `HttpOnly; Secure; SameSite=Lax; Path=/` (أو `Strict` إذا ما في دخول من روابط خارجية). Django: `SESSION_COOKIE_SECURE/HTTPONLY = True`، `SESSION_COOKIE_SAMESITE = "Lax"`، ونفسهم لـ `CSRF_COOKIE_SECURE`.
- بادئة `__Host-` لاسم الكوكي إذا ممكن.
- توكن الجلسة مش بـ `localStorage` (أي XSS بيسرقه). مع Supabase: `@supabase/ssr` بيحط الجلسة بكوكيز.

**تأكد:** `probe-site.py` بيطبع الكوكيز، أو DevTools ← Application ← Cookies: علامة HttpOnly وSecure وSameSite على كوكي الجلسة. `document.cookie` بالكونسول ما لازم يبيّنه.

---

## 16. CSRF

**دوّر:** كل POST/PUT/PATCH/DELETE بيستعمل جلسة كوكي. إذا المصادقة بـ `Authorization: Bearer` بس (مش كوكي)، CSRF مش مشكلة هون.

**صلّح**
- Django/Laravel/Rails: الحماية مدمجة. تأكد إنها مش مسكّرة (`@csrf_exempt`، `$except` بـ `VerifyCsrfToken`، `skip_forgery_protection`) إلا لـ webhooks الدفع (يلي بتنفحص بالتوقيع، فحص 19).
- Next.js Server Actions: بتفحص `Origin` تلقائياً. Route handlers بكوكي: توكن CSRF (double-submit أو synchronizer)، أو فحص `Origin`/`Sec-Fetch-Site` بالسيرفر + `SameSite=Lax`.
- Express: `csrf-csrf` أو `csrf-sync` (`csurf` قديمة ومش مدعومة).
- لا تستعمل GET لأي عملية بتغيّر بيانات.

**تأكد:** ابعت POST من curl بالكوكي بس، بلا التوكن وبـ `Origin: https://evil.example` ← لازم 403.

---

## 17. استرجاع كلمة السر

**صلّح**
- توكن عشوائي 32 بايت (`crypto.randomBytes(32)` / `secrets.token_urlsafe(32)`)، مخزّن كـ **hash** بالقاعدة.
- صالح 15–30 دقيقة، ولمرة وحدة (امسحه أو علّمه مستعمل بعد الاستعمال، وامسح أي توكن قديم لنفس الحساب).
- نفس الرد ونفس وقت الرد تقريباً سواء الإيميل مسجّل ولا لا: "إذا الإيميل مسجّل، بيوصلك رابط".
- بعد التغيير: إبطال كل الجلسات + إيميل "تغيّرت كلمة السر" + سجل (فحص 9).
- rate limit (فحص 12).
- الرابط على الدومين الصحيح (لا تبني الرابط من هيدر `Host` يلي بيبعته المستخدم).
- Supabase/Firebase/Auth.js: إعدادات مدة الرابط عند المزوّد. تأكد منها، ومن رسالة الواجهة.

**تأكد:** اطلب رابط لإيميل مسجّل ولإيميل مش مسجّل ← نفس الرسالة. استعمل الرابط مرتين ← التانية بتفشل. رابط قديم ← بيفشل.

---

## 18. رفع الملفات

**دوّر:** `multer`، `formidable`، `busboy`، `request.FILES`، `$request->file(`، `supabase.storage.from(…).upload`، `<input type="file"`.

**صلّح**
- قائمة أنواع مسموحة (مثلاً JPEG/PNG/WebP/PDF).
- حد أقصى (مثلاً 5MB) بالسيرفر **وقبل** ما يتقرا الملف كله (`limits.fileSize` بـ multer، `client_max_body_size` بـ Nginx).
- النوع الحقيقي من أول بايتات الملف: `file-type` (Node)، `python-magic`/`filetype` (Python)، `finfo` (PHP). مش من الامتداد ولا `Content-Type` يلي بيبعته المتصفح.
- اسم جديد عشوائي (UUID) + امتداد من النوع الحقيقي. لا تستعمل اسم المستخدم للمسار (`../`).
- الحفظ برا مجلد الكود ومش بمجلد بينفّذ سكربتات: object storage (S3/R2/Supabase Storage) أو مجلد برا `public/` بيتخدّم عن طريق route بيفحص الصلاحية.
- الصور: إعادة ترميز (sharp/Pillow) بتشيل أي شي مخبّى وبيانات الموقع (EXIF).
- SVG وHTML: ممنوعين أو بينخدموا بـ `Content-Disposition: attachment`.
- Supabase Storage: سياسات على `storage.objects` (كل مستخدم بمجلده)، و`allowed_mime_types` و`file_size_limit` على الـ bucket.

**تأكد:** ارفع: ملف `.php`/`.html` باسم `x.jpg`، ملف أكبر من الحد، اسم `../../x.png` ← كلهم مرفوضين.

---

## 19. الأسعار والدفع

**دوّر:** `price`، `amount`، `total`، `unit_amount` جاي من `req.body`/`formData`. Stripe `checkout.sessions.create` بـ `price_data.unit_amount` من المتصفح. webhooks بلا `constructEvent`/فحص توقيع. تحديث الطلب لـ "مدفوع" من صفحة النجاح بالمتصفح.

**صلّح**
- المتصفح بيبعت `productId` و`quantity` بس. السيرفر بيجيب السعر من القاعدة، بيحسب المجموع (مع الخصم والضريبة والشحن)، وبيبعته للمزوّد. أو استعمل `price` IDs جاهزة عند Stripe.
- كوبونات: الفحص بالسيرفر (صالح، مش منتهي، مش مستعمل أكتر من المسموح).
- Webhook:
  - Stripe: `stripe.webhooks.constructEvent(rawBody, sig, process.env.STRIPE_WEBHOOK_SECRET)` (الـ body الخام، مش JSON بعد التحليل).
  - PayPal: verify-webhook-signature API.
  - غيرهم (Thawani، Tap، Paymob، …): التوقيع/HMAC حسب توثيقهم، أو استعلام عن الدفع من API المزوّد قبل ما تعلّم الطلب مدفوع.
- الطلب "مدفوع" بس من الـ webhook المتحقق منه، مش من صفحة النجاح.
- قارن المبلغ المدفوع بمجموع الطلب بالقاعدة.
- Idempotency: نفس الحدث مرتين ما بيعمل طلبين.

**تأكد:** بالسلة، عدّل السعر/الكمية بالطلب (DevTools أو curl) ← السيرفر بيتجاهله أو بيرفض. ابعت webhook مزوّر بلا توقيع ← 400. (بيئة الاختبار عند المزوّد، مش دفع حقيقي.)

---

## 20. debug ورسائل الخطأ

**دوّر:** `DEBUG = True`، `APP_DEBUG=true`، `NODE_ENV` مش `production` بالإنتاج، `app.use(errorhandler())`، `res.status(500).json({ error: err.message, stack: err.stack })`، رسائل فيها `err` كامل، source maps عامة (`productionBrowserSourceMaps: true`).

**صلّح**
- debug مسكّر بمتغيرات بيئة الإنتاج.
- معالج أخطاء عام: للزائر "صار خطأ، جرّب بعد شوي" + رقم مرجع. التفاصيل بالسجل بالسيرفر (مع رقم المرجع).
- صفحات 404/500 مخصّصة.
- Source maps: ما تنشرها للعامة (أو ارفعها لـ Sentry بس).

**تأكد:** `probe-site.py` بيطلب صفحة مش موجودة وطلب مكسور، وبيدوّر على `stack`، `Traceback`، `SQLSTATE`، `node_modules`، `Exception`، مسارات ملفات.

---

## 21. ثغرات المكتبات

**دوّر:** `npm audit --omit=dev` / `pnpm audit` / `yarn npm audit`، `pip-audit`، `composer audit`، `bundle audit`، `govulncheck ./...`.

**صلّح**
- حدّث الحرجة والعالية أول. `npm audit fix` (بدون `--force` إلا بعد ما تقرا شو بيكسر).
- تحديث رئيسي (major): اقرا الـ changelog وصلّح الكود.
- ما في تحديث؟ بديل للمكتبة، أو وثّق ليش الثغرة ما بتأثر (مثلاً مكتبة dev بس).

**تأكد:** بعد التحديث: `npm ci && npm run build && npm test` (والـ lint إذا موجود)، وشغّل الموقع محلياً وافتح الصفحات الرئيسية (دخول، صفحة منتج، دفع تجريبي). أعد الـ audit.

---

## 22. مكتبات مش مستعملة

**دوّر:** `npx knip` أو `npx depcheck` (JS)، `deptry` (Python). تأكد يدوياً بـ Grep قبل الحذف: بعض المكتبات بتنستعمل بالإعدادات بس (plugins، `postcss`، `eslint`، types).

**صلّح:** `npm uninstall <pkg>` (بيحدّث `package-lock.json`).

**تأكد:** build + test + تشغيل محلي.

---

## 23. ملفات حساسة مكشوفة

**دوّر:** `probe-site.py` بيطلب: `/.env`، `/.env.local`، `/.env.production`، `/.git/HEAD`، `/.git/config`، `/backup.zip`، `/backup.sql`، `/dump.sql`، `/db.sqlite`، `/database.sqlite`، `/.DS_Store`، `/config.json`، `/wp-config.php.bak`، `/composer.json`، `/package.json`، `/.vscode/settings.json`، `/phpinfo.php`.
- بالمشروع: أي ملف من هدول بـ `public/` أو `static/` أو جذر الموقع المخدوم.

**صلّح**
- شيل الملفات من المجلد العام.
- Nginx: `location ~ /\.(?!well-known) { deny all; return 404; }` + منع امتدادات `sql|bak|zip|sqlite|log|env`.
- Apache: `.htaccess` بـ `RedirectMatch 404 /\..*$`.
- السيرفر لازم يخدّم من `public/`/`dist/` بس، مش من جذر المشروع.

**تأكد:** كل الروابط ← 404 (أو 403). انتبه: بعض المواقع بترجع 200 بصفحة HTML عادية لكل رابط (SPA). السكربت بيفحص المحتوى كمان.

---

## 24. تاريخ Git

**دوّر**
- `python3 scripts/scan-secrets.py <dir> --history`. إذا `gitleaks` منصّب، السكربت بيستعمله كمان.
- يدوياً: `git log --all -p -S'sk_live_'`، `git log --all --diff-filter=D --name-only -- '*.env*'`.
- المستودع لازم يكون كامل (مش shallow): `git fetch --unshallow`.

**التقرير:** لائحة: نوع المفتاح، أول 4 حروف، الملف، الـ commit والتاريخ، هل لسا موجود بالكود الحالي، وهل المستودع عام.

**مهم:** حذف المفتاح من التاريخ (`git filter-repo`) **ما بيكفي** إذا المستودع كان عام أو انسحب لأي مكان. الحل الوحيد: إلغاؤه (فحص 25). تنظيف التاريخ خطوة إضافية اختيارية، وبتحتاج force push وتنسيق مع كل حد عنده نسخة. اسأل قبل.

---

## 25. إلغاء وتجديد المفاتيح المكشوفة

لكل مفتاح: **(1) اعمل الجديد ← (2) حطّه بمتغيرات البيئة (محلياً والاستضافة) ← (3) انشر وتأكد إنه الموقع شغّال ← (4) ألغِ القديم ← (5) راجع سجلات المزوّد عن استعمال غريب.**
بهالترتيب، حتى ما يوقف الموقع.

| المزوّد | وين |
|---|---|
| Stripe | Dashboard ← Developers ← API keys ← Roll key (فيه خيار تأجيل انتهاء القديم). Webhook secret: Webhooks ← endpoint ← Roll secret |
| Supabase | Project Settings ← API Keys: اعمل secret key جديد واحذف القديم. إذا JWT secret القديم (anon/service_role) انكشف: JWT Keys ← rotate (بيطلّع كل المستخدمين) |
| Firebase / Google Cloud | Google Cloud Console ← APIs & Services ← Credentials ← Regenerate/Delete. Service account: IAM ← Service Accounts ← Keys ← Add key، وبعدين Delete للقديم |
| OpenAI | platform.openai.com ← API keys ← Create، وRevoke للقديم |
| Anthropic | console.anthropic.com ← API Keys ← Create، وDisable/Delete للقديم |
| AWS | IAM ← Users ← Security credentials ← Create access key، Deactivate وبعدين Delete للقديم. راجع CloudTrail |
| GitHub token | Settings ← Developer settings ← Personal access tokens ← Regenerate/Delete |
| Twilio / SendGrid / Mailgun / Resend | Dashboard ← API Keys ← Create، Delete للقديم |
| قاعدة بيانات (رابط فيه كلمة سر) | غيّر كلمة سر المستخدم بالقاعدة، وحدّث `DATABASE_URL` |
| JWT / session secret خاص بالموقع | قيمة عشوائية جديدة (`openssl rand -base64 48`). كل المستخدمين رح يطلعوا |

أسماء القوائم بتتغيّر عند المزوّدين. إذا ما لقيتها، دوّر بتوثيقهم على "rotate API key".
بالكود: تأكد إنه كل مكان بيقرا من متغير البيئة (فحص 2)، وإنه ما في نسخة قديمة مكتوبة بمكان تاني.
**المستخدم هو يلي بيعمل الإلغاء** من حسابه عند المزوّد. انت بتعطيه الخطوات، وبتحدّث الكود، وبتتأكد بعدين إنه الموقع شغّال.

---

## 26. مراجعة كاملة

امشِ على الفحوص 1–25 بالترتيب المكتوب بـ SKILL.md، واكتب التقرير من `report-template.md`، مرتّب حسب الخطورة. لكل فحص ما انعمل، اكتب ليش.

---

## 27. اختبار اختراق آمن

القواعد بـ SKILL.md ← "قواعد ما بتنكسر". قبل ما تبدأ، خد من المستخدم:
- الدومين (وتأكيد إنه إله).
- حسابين تجريبيين عاديين + (اختياري) حساب أدمن تجريبي.
- بيئة اختبار إذا في (staging أفضل من الإنتاج).
- موافقة على اختبار rate limit (بيقفل الحساب التجريبي مؤقتاً).

| الهجوم | كيف تجرّبه بأمان | نجاح الحماية |
|---|---|---|
| دخول بدون صلاحية | صفحات وAPI الأدمن بدون دخول وبحساب عادي (فحص 8) | 401/403 |
| بيانات مستخدم تاني (IDOR) | حساب B يطلب `/api/orders/<id لـ A>` أو يعدّل `user_id` بالطلب | 403/404 |
| تعديل الأسعار | تغيير `price`/`total`/`quantity: -1` بطلب السلة، وقف قبل الدفع | السيرفر بيتجاهل أو بيرفض |
| طلبات كتيرة | 7 محاولات دخول غلط بحساب تجريبي (`--rate`) | 429 |
| ملفات مكشوفة | `probe-site.py` | 404 |
| XSS | نص `<img src=x onerror=alert(1)>` بحقل بالحساب التجريبي | بينعرض كنص |
| SQL injection | `' OR '1'='1` بالبحث/الفلاتر | ما في خطأ SQL ولا بيانات زيادة |
| CSRF | POST بالكوكي من `Origin` غريب | 403 |
| CORS | `Origin: https://evil.example` | ما بيرجع بالهيدر |
| رفع ملفات | ملف HTML باسم `.jpg` | مرفوض |
| رسائل الخطأ | رابط مش موجود، JSON مكسور | رسالة عامة |
| استرجاع كلمة السر | إيميل مسجّل ومش مسجّل | نفس الرسالة |

**التقرير:** لكل هجوم: شو جرّبت (الطلب بدون أسرار)، شو صار، الخطورة، شو تصلّح، وإعادة التجربة بعد الإصلاح.
