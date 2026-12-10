# أدوات Claude المثبّتة (من بوست malik.ai.tech — 60 أداة / 10 فرق)

**المفتاح:** ✅ تم تثبيتها الآن · ✔️ كانت موجودة من قبل · 🔑 تحتاج مفتاح API أو حساب منك عشان تشتغل

| # | الفريق | الأداة | الحالة |
|---|---|---|---|
| 1 | التصميم | Taste | ✅ مهارة `design-taste-frontend` |
| | | UI UX Pro Max | ✅ 7 مهارات (`ui-ux-pro-max`, `design`, `brand`, `slides`…) |
| | | Archify | ✅ `archify`, `archify-pr` |
| | | Impeccable | ✅ `impeccable` |
| | | Diagram Design | ✅ `diagram-design` |
| | | Understand Anything | ✅ 9 مهارات `understand-*` |
| 2 | البحث | Last 30 Days | ✅ `last30days` |
| | | Agent Reach | ✔️ |
| | | Firecrawl | ✔️ (موصول كـ MCP) |
| | | Graphify | ✔️ |
| | | Context7 | ✅ MCP (بدون مفتاح) |
| | | Exa | ✅ MCP (النسخة المجانية بدون مفتاح) |
| 3 | المكتب | Ponytail | ✅ 6 مهارات |
| | | Superpowers | ✅ 15 مهارة |
| | | Caveman | ✅ 22 مهارة |
| | | Skills by Anthropic | ✔️ (docx / pdf / pptx / xlsx موجودة) |
| | | Google Workspace | ✔️ عن طريق موصّلات Gmail و Google Drive |
| | | Claude-Mem | ✅ إضافة + الخدمة شغّالة، باقي إعداد أول مرة (تحت) |
| 4 | السيو | Claude Blog | ✅ 33 مهارة `blog-*` |
| | | Claude SEO | ✅ 29 مهارة `seo-*` |
| | | Open SEO | ✅ 8 مهارات |
| | | GEO-SEO | ✅ 16 مهارة `geo-*` |
| | | DataForSEO | 🔑 حساب DataForSEO (المهارة `seo-dataforseo` مثبتة) |
| | | Search Console MCP | 🔑 ربط حساب Google (المهارة `seo-google` مثبتة) |
| 5 | التسويق | Humanizer | ✅ `humanizer` |
| | | Marketing Skills | ✅ 53 مهارة |
| | | AI Marketing Skills (Eric Siu) | ✅ 47 مهارة |
| | | AI Marketing (Zubair) | ✅ 15 مهارة `market-*` + 5 وكلاء |
| | | PostHog | 🔑 مفتاح PostHog |
| | | Resend | 🔑 مفتاح Resend |
| 6 | الإعلانات | Claude Ads | ✅ 34 مهارة `ads-*` |
| | | Ads Audit | ✅ 18 مهارة |
| | | Meta Ads MCP / Facebook Ads MCP | 🔑 توكن Meta (المهارة `ads-meta` تحلل من تصدير CSV بدونه) |
| | | Google Ads MCP | 🔑 حساب Google Ads + Developer Token |
| | | Google Analytics MCP | 🔑 ربط GA4 |
| 7 | السوشال ميديا | Social Media Skills | ✅ 17 مهارة |
| | | Viral Content | ✅ 7 مهارات `viral-*` |
| | | HyperFrames | ✔️ |
| | | Remotion | ✔️ |
| | | Postiz | 🔑 حساب Postiz |
| | | ElevenLabs | 🔑 مفتاح ElevenLabs |
| 8 | الأتمتة | n8n Skills | ✅ 15 مهارة `n8n-*` |
| | | n8n MCP | ✅ MCP (التوثيق والتحقق شغّالين، والبناء على حسابك يحتاج رابط n8n ومفتاحه) |
| | | Playwright MCP | ✅ MCP (متصفح Chromium) |
| | | Browser Use | 🔑 مفتاح Browser Use |
| | | Composio | 🔑 مفتاح Composio |
| | | Activepieces | 🔑 حساب Activepieces |
| 9 | النمو | Knowledge Work | ✅ 10 إضافات: marketing, sales, small-business, finance, customer-support, productivity, design, brand-voice, data, operations |
| | | Wondel Skills | ✅ 66 مهارة |
| | | Hormozi Audit | ✅ `hormozi-report`, `ask-hormozi` |
| | | Shopify | ✅ MCP `shopify-dev` (بدون مفتاح) |
| | | Stripe | 🔑 مفتاح Stripe |
| | | Twenty CRM | 🔑 حساب Twenty |
| 10 | الخبراء | Council Skill / LLM Council | ✅ مهارة `llm-council` (قل: "council this") |
| | | Cold Outreach | ✅ `cold-outreach-board`, `alex-hormozi-pitch` (مهارة وحدة من الثلاث فيها خطأ في ملفها وما انقرت) |
| | | Hormozi Skills | ✅ 18 مهارة |
| | | 100+ Subagents (VoltAgent) | ✅ 10 إضافات، 158 وكيل |
| | | The Agency | ✅ 271 وكيل باسم `agency-*` |

## وين انحفظت
- المهارات: `.claude/skills/` ومسجّلة في `skills-lock.json`. للتحديث: `npx skills update -p`
- الوكلاء: `.claude/agents/`
- الإضافات (Claude-Mem, VoltAgent, Knowledge Work): مسجّلة في `.claude/settings.json` وتنزل تلقائياً مع كل جلسة
- خوادم MCP بدون مفتاح: `.mcp.json`

## باقي خطوتين منك
1. **وافق على خوادم MCP** (context7, exa, playwright, shopify-dev, n8n-mcp): أول ما تفتح جلسة جديدة بيطلع لك طلب موافقة، أو اكتب `/mcp`.
2. **أدوات 🔑:** أرسل لي أسماء اللي تبيها، وأنا أطلب المفتاح عن طريق نموذج الحفظ الآمن. لا تلصق أي مفتاح في المحادثة.

ملاحظة: ذاكرة Claude-Mem محفوظة داخل الحاوية السحابية، وهذي تنمسح لما تنتهي الجلسة. يعني الذاكرة تشتغل داخل الجلسة الوحدة بس، إلا إذا ثبّتها على جهازك.
