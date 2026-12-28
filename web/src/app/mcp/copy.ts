import type { Locale } from "@/lib/i18n/config";
import type { SnippetName, ToolName } from "./reference";

// The wording of the MCP page. Text in `backticks` is shown as code, left to right.

type Guide = {
  id: string;
  title: string;
  intro?: string;
  steps?: string[];
  snippets: { name: SnippetName; label: string }[];
  note?: string;
};

type Copy = {
  metaTitle: string;
  eyebrow: string;
  title: string;
  lead: string;
  endpoints: { heading: string; remote: string; remoteHint: string; facts: string[]; openapi: string; openapiHint: string; sse: string; sseHint: string };
  copy: { idle: string; copied: string; blocked: string };
  sections: { setup: string; corpus: string; tools: string; prompts: string; limits: string };
  onThisPage: string;
  setupLead: string;
  guides: Guide[];
  corpusLead: string;
  shelf: { count: number; label: string; detail: string }[];
  corpusFacts: { title: string; body: string }[];
  toolsLead: string;
  columns: { tool: string; use: string; parameters: string };
  noParameters: string;
  tools: Record<ToolName, string>;
  promptsLead: string;
  prompts: { title: string; text: string }[];
  limits: { title: string; body: string }[];
};

const en: Copy = {
  metaTitle: "Connect your AI (MCP)",
  eyebrow: "MCP and API access",
  title: "Connect your AI to the hadith library.",
  lead: "Give Claude, ChatGPT, Gemini or any other assistant the same research tools this library runs on. It searches the Arabic, traces the chains and cites the printed page, instead of answering from memory.",
  endpoints: {
    heading: "Server addresses",
    remote: "Remote MCP server",
    remoteHint: "This is the only address most apps need.",
    facts: ["No API key", "No account", "Read-only"],
    openapi: "OpenAPI schema",
    openapiHint: "For platforms that import REST actions.",
    sse: "Legacy SSE",
    sseHint: "Only for older MCP clients.",
  },
  copy: { idle: "Copy", copied: "Copied", blocked: "Select the text to copy" },
  sections: {
    setup: "Set it up",
    corpus: "What the engine searches",
    tools: "The 16 tools",
    prompts: "Prompts to start with",
    limits: "Before you rely on an answer",
  },
  onThisPage: "Choose your app",
  setupLead: "Setup takes about a minute. If an app asks how to sign in, choose no authentication.",
  guides: [
    {
      id: "claude",
      title: "Claude on web and mobile",
      steps: [
        "Open Settings → Connectors (`claude.ai/customize/connectors`).",
        "Choose Add, then Add custom connector.",
        "Paste the address below and continue. Name it `Usul16` and choose No sign-in.",
        "In a chat, make sure Usul16 is switched on in the tools menu. A connector added on the web also appears in the mobile app.",
      ],
      snippets: [{ name: "url", label: "Connector URL" }],
      note: "Custom connectors work on every plan. Free accounts can add one.",
    },
    {
      id: "claude-code",
      title: "Claude Code",
      steps: ["Run this in a terminal, then type `/mcp` in Claude Code to check the connection."],
      snippets: [{ name: "claudeCode", label: "Terminal" }],
      note: "Add `--scope user` before `usul16` to have it in every project.",
    },
    {
      id: "claude-desktop",
      title: "Claude Desktop",
      steps: [
        "Add it under Settings → Connectors, exactly as on the web.",
        "If you prefer the configuration file, open Settings → Developer → Edit Config, add the entry below and restart Claude. This route needs Node.js.",
      ],
      snippets: [
        { name: "url", label: "Connector URL" },
        { name: "claudeDesktop", label: "claude_desktop_config.json" },
      ],
    },
    {
      id: "chatgpt",
      title: "ChatGPT",
      steps: [
        "On the web, open Plugins (`chatgpt.com/plugins`).",
        "Choose the plus button, then Add custom MCP server.",
        "Name it `Usul16`, paste the address as the Server URL and choose No authentication.",
        "Accept the notice, choose Create as a plugin, and install it before using it in a chat.",
      ],
      snippets: [{ name: "url", label: "Server URL" }],
      note: "A workspace administrator may have to allow custom MCP servers. If you connected Usul16 earlier and new tools were added, refresh or reconnect the plugin in Plugins so ChatGPT reloads the 16-tool list.",
    },
    {
      id: "openapi",
      title: "Custom GPTs and OpenAPI actions",
      intro: "Any platform that imports an OpenAPI schema can use the same 16 tools as plain REST calls.",
      steps: [
        "In a GPT, open Configure → Actions → Import from URL and paste the address below.",
        "Leave Authentication on None.",
      ],
      snippets: [{ name: "openapi", label: "Schema URL" }],
      note: "OpenAI retired custom GPTs on 11 December 2026. This route remains only for workspaces with an approved extension; everyone else should use the plugin above.",
    },
    {
      id: "codex",
      title: "Codex CLI",
      steps: ["Run the command, or add the entry to the configuration file yourself."],
      snippets: [
        { name: "codex", label: "Terminal" },
        { name: "codexConfig", label: "~/.codex/config.toml" },
      ],
    },
    {
      id: "gemini",
      title: "Gemini CLI and Antigravity",
      steps: ["Run the command, or edit the file of the app you use. The two apps name the address differently."],
      snippets: [
        { name: "gemini", label: "Terminal (Gemini CLI)" },
        { name: "geminiConfig", label: "~/.gemini/settings.json" },
        { name: "antigravity", label: "Antigravity: ~/.gemini/config/mcp_config.json" },
      ],
    },
    {
      id: "editors",
      title: "Cursor, VS Code, Windsurf, Cline and Zed",
      steps: ["Add the entry to your editor's file. If the file already lists servers, add only the `usul16` part."],
      snippets: [
        { name: "cursor", label: "Cursor: ~/.cursor/mcp.json" },
        { name: "vscode", label: "VS Code Copilot: .mcp.json in the workspace" },
        { name: "windsurf", label: "Windsurf (Devin Desktop): ~/.config/devin/mcp_config.json" },
        { name: "cline", label: "Cline: cline_mcp_settings.json" },
        { name: "zed", label: "Zed: settings.json" },
      ],
      note: "For any other MCP app, choose Streamable HTTP and give it the same address.",
    },
    {
      id: "api",
      title: "Python, TypeScript and cURL",
      intro: "Call the tools directly over REST, or hand the server to a model through the Anthropic or OpenAI API.",
      snippets: [
        { name: "curl", label: "cURL" },
        { name: "anthropic", label: "Python: Anthropic API" },
        { name: "openai", label: "TypeScript: OpenAI API" },
      ],
    },
  ],
  corpusLead: "351,596 reports, split and searchable one by one, from 107 books.",
  shelf: [
    { count: 4, label: "The Four Books", detail: "al-Kāfī, al-Faqīh, Tahdhīb al-Aḥkām and al-Istibṣār" },
    { count: 45, label: "Early primary works", detail: "Books that carry their own chains, such as Baṣāʾir al-Darajāt, al-Maḥāsin and the works of al-Ṣadūq" },
    { count: 1, label: "Biḥār al-Anwār", detail: "Al-Majlisī's collection" },
    { count: 57, label: "Later compendia", detail: "Fiqh, creed and tafsīr: Wasāʾil al-Shīʿa, Mustadrak al-Wasāʾil, Jāmiʿ Aḥādīth al-Shīʿa, al-Wāfī, al-Burhān, Nūr al-Thaqalayn, Ithbāt al-Hudāt and others" },
  ],
  corpusFacts: [
    {
      title: "Repeats are not extra witnesses",
      body: "When a later compendium quotes an earlier book, the quotation is grouped under its earliest source. A report repeated in ten collections still counts once.",
    },
    {
      title: "36,565 names from the chains",
      body: "Each name as it is written in a chain, with the narrator it was matched to, or the candidates where the name is shared.",
    },
    {
      title: "The rijāl books, word for word",
      body: "Al-Najāshī, al-Kashshī, al-Ṭūsī's Rijāl and Fihrist, al-Ḥillī's Khulāṣa, al-Khūʾī's Muʿjam and al-Namāzī's Mustadrakāt, quoted in Arabic with volume and page.",
    },
  ],
  toolsLead: "Your assistant picks these itself. The list is here if you want to ask for one by name, or call it over REST.",
  columns: { tool: "Tool", use: "When to use it", parameters: "Parameters" },
  noParameters: "None",
  tools: {
    query_topic_hadiths: "Start here for any belief, ruling or event. Searches all 107 books with several Arabic phrases and groups repeats under the earliest source.",
    list_corpus_books: "To see which books are held, with their ids, counts and warnings.",
    get_report_detail: "To open any report by its id: Arabic text, citation, chains, narrators and the same report in other books.",
    get_hadith_dossier: "For everything held on one report from the Four Books or Biḥār: gradings, translation and commentary.",
    compute_witness_ledger: "Whenever an answer states a number. Counts the witnesses and separate transmitters of a list of reports.",
    run_forensic_sweep: "To test the chains of a topic: gaps, separate routes, and which chains survive narrator criticism.",
    audit_claim_cluster: "To find the narrator on whom several Four Books reports depend.",
    reconstruct_isnad_variants: "To align parallel chains of one report across books and test omitted or pronominal links.",
    test_rijal_principle: "To test a general rijāl rule (such as marāsīl Ibn Abī ʿUmayr) against weakened teachers and compiler usage.",
    lookup_chain_name: "To find out who a name in a chain is, and whom he narrates from and to.",
    get_narrator_dossier: "For what each rijāl book says of one narrator, side by side.",
    search_reference_texts: "To search the rijāl, tafsīr and theology books for what scholars wrote.",
    search_library: "For a quick phrase search in Arabic or English.",
    get_page: "To read a printed page and check a quotation in its context.",
    get_book_metadata: "For the author, volumes and editorial warnings of one book.",
    measure_topic_recall: "To test how complete the topic search is. Slow, and not needed to answer questions.",
  },
  promptsLead: "Paste one into a chat with Usul16 connected, then change the subject to your own.",
  prompts: [
    {
      title: "Survey a topic, both sides",
      text: "Using Usul16, find what the Shia hadith books report about badāʾ (البداء). Search with several Arabic phrases and by chapter title, then search separately for reports that limit or qualify it. Group the reports by what they actually say. For each one you rely on, give the Arabic, a translation, and the book, volume, page and link. Take every count from the witness ledger, and finish with what was searched and what remains open.",
    },
    {
      title: "Examine one report",
      text: "Using Usul16, open the report alkafi-858 (al-Kāfī, vol. 1, p. 328). Give its Arabic text and a translation, then take the chain name by name: who each narrator is, how sure the identification is, and what al-Najāshī, al-Ṭūsī and al-Khūʾī say of him, quoted. Which other early books carry the same report, and which later books only quote it?",
    },
    {
      title: "Weigh a disputed narrator",
      text: "Using Usul16, gather what the rijāl books say about Sahl b. Ziyād (سهل بن زياد). Quote each author in Arabic with the page, and keep early authorities apart from later ones. Set out the case for accepting him and the case against, say what the disagreement turns on, and show how often he appears in the chains of the Four Books.",
    },
    {
      title: "Trace a quotation to its source",
      text: "I came across this narration: [paste the Arabic or a translation]. Using Usul16, find the earliest book that carries it. Compare the wording in each book, tell me whether it has a chain, and say plainly if it appears only in a late compendium or cannot be found in the books searched.",
    },
  ],
  limits: [
    { title: "Open the printed page", body: "Every report comes with its volume, page and a link to the source. An assistant can still misread or mistranslate, so check the page before you quote." },
    { title: "“Not found” has limits", body: "It means not found in these books with the words that were tried. It does not mean the report does not exist." },
    { title: "Identifications are research data", body: "Narrators are matched to names largely by software, and some matches are uncertain or wrong. The status of each one is part of the answer." },
    { title: "Large searches take time", body: "A broad topic can take a minute or two. The tool then answers `running`, and the assistant asks again until the result is ready." },
  ],
};

const ar: Copy = {
  metaTitle: "اربط مساعدك الذكي (MCP)",
  eyebrow: "الوصول عبر MCP وواجهة API",
  title: "اربط مساعدك الذكي بمكتبة الحديث.",
  lead: "امنح Claude أو ChatGPT أو Gemini أو أي مساعد آخر أدوات البحث التي تقوم عليها هذه المكتبة، فيبحث في النص العربي، ويتتبَّع الأسانيد، ويحيل إلى الصفحة المطبوعة، بدلًا من أن يجيب من ذاكرته.",
  endpoints: {
    heading: "عناوين الخادم",
    remote: "خادم MCP البعيد",
    remoteHint: "يكفي هذا العنوان وحده في معظم التطبيقات.",
    facts: ["بلا مفتاح API", "بلا حساب", "للقراءة فقط"],
    openapi: "مخطط OpenAPI",
    openapiHint: "للمنصّات التي تستورد إجراءات REST.",
    sse: "SSE القديم",
    sseHint: "لتطبيقات MCP القديمة فقط.",
  },
  copy: { idle: "نسخ", copied: "نُسخ", blocked: "حدِّد النص لنسخه" },
  sections: {
    setup: "طريقة الإعداد",
    corpus: "ما الذي يبحث فيه المحرِّك",
    tools: "الأدوات الست عشرة",
    prompts: "أسئلة للبدء",
    limits: "قبل أن تعتمد على جواب",
  },
  onThisPage: "اختر تطبيقك",
  setupLead: "يستغرق الإعداد نحو دقيقة. وإن سألك التطبيق عن طريقة تسجيل الدخول فاختر «بلا مصادقة».",
  guides: [
    {
      id: "claude",
      title: "Claude على الويب والجوّال",
      steps: [
        "افتح Settings ثم Connectors (`claude.ai/customize/connectors`).",
        "اختر Add ثم Add custom connector.",
        "ألصق العنوان أدناه وتابع. سمِّه `Usul16` واختر No sign-in.",
        "تأكَّد في المحادثة من تفعيل Usul16 في قائمة الأدوات. وما تضيفه على الويب يظهر في تطبيق الجوّال أيضًا.",
      ],
      snippets: [{ name: "url", label: "عنوان الموصِل" }],
      note: "الموصِلات المخصَّصة متاحة في جميع الخطط، ويمكن للحساب المجّاني إضافة موصِل واحد.",
    },
    {
      id: "claude-code",
      title: "Claude Code",
      steps: ["نفِّذ هذا الأمر في الطرفية، ثم اكتب `/mcp` في Claude Code للتحقق من الاتصال."],
      snippets: [{ name: "claudeCode", label: "الطرفية" }],
      note: "أضف `--scope user` قبل `usul16` ليكون متاحًا في كل مشاريعك.",
    },
    {
      id: "claude-desktop",
      title: "Claude Desktop",
      steps: [
        "أضفه من Settings ثم Connectors، كما في الويب تمامًا.",
        "وإن كنت تفضِّل ملف الإعداد فافتح Settings ثم Developer ثم Edit Config، وأضف ما يلي وأعد تشغيل Claude. تتطلَّب هذه الطريقة Node.js.",
      ],
      snippets: [
        { name: "url", label: "عنوان الموصِل" },
        { name: "claudeDesktop", label: "claude_desktop_config.json" },
      ],
    },
    {
      id: "chatgpt",
      title: "ChatGPT",
      steps: [
        "افتح Plugins على الويب (`chatgpt.com/plugins`).",
        "اختر زر الإضافة ثم Add custom MCP server.",
        "سمِّه `Usul16`، وألصق العنوان في خانة Server URL، واختر No authentication.",
        "وافق على التنبيه، واختر Create as a plugin، ثم ثبِّته قبل استعماله في المحادثة.",
      ],
      snippets: [{ name: "url", label: "عنوان الخادم" }],
      note: "قد يلزم أن يسمح مدير مساحة العمل بخوادم MCP المخصَّصة. وإذا كنت قد ربطت Usul16 من قبل ثم أُضيفت أدوات جديدة، فحدِّث الإضافة أو أعد ربطها في صفحة Plugins ليحمِّل ChatGPT قائمة الأدوات الست عشرة كاملة.",
    },
    {
      id: "openapi",
      title: "نماذج GPT المخصَّصة وإجراءات OpenAPI",
      intro: "تستطيع أي منصّة تستورد مخطط OpenAPI أن تستعمل الأدوات نفسها بطلبات REST عادية.",
      steps: [
        "في إعداد GPT افتح Configure ثم Actions ثم Import from URL، وألصق العنوان أدناه.",
        "اترك Authentication على None.",
      ],
      snippets: [{ name: "openapi", label: "عنوان المخطط" }],
      note: "أوقفت OpenAI نماذج GPT المخصَّصة في ١١ ديسمبر ٢٠٢٦، ولا تبقى هذه الطريقة إلا لمساحات العمل التي مُنحت تمديدًا. وعلى غيرها استعمال الإضافة المبيَّنة أعلاه.",
    },
    {
      id: "codex",
      title: "Codex CLI",
      steps: ["نفِّذ الأمر، أو أضف الإعداد إلى الملف بنفسك."],
      snippets: [
        { name: "codex", label: "الطرفية" },
        { name: "codexConfig", label: "~/.codex/config.toml" },
      ],
    },
    {
      id: "gemini",
      title: "Gemini CLI وAntigravity",
      steps: ["نفِّذ الأمر، أو عدِّل ملف التطبيق الذي تستعمله. ويختلف اسم خانة العنوان بين التطبيقين."],
      snippets: [
        { name: "gemini", label: "الطرفية (Gemini CLI)" },
        { name: "geminiConfig", label: "~/.gemini/settings.json" },
        { name: "antigravity", label: "Antigravity: ~/.gemini/config/mcp_config.json" },
      ],
    },
    {
      id: "editors",
      title: "Cursor وVS Code وWindsurf وCline وZed",
      steps: ["أضف الإعداد إلى ملف محرِّرك. وإن كان الملف يحوي خوادم أخرى فأضف الجزء الخاص بـ `usul16` فقط."],
      snippets: [
        { name: "cursor", label: "Cursor: ~/.cursor/mcp.json" },
        { name: "vscode", label: "VS Code Copilot: .mcp.json" },
        { name: "windsurf", label: "Windsurf (Devin Desktop): ~/.config/devin/mcp_config.json" },
        { name: "cline", label: "Cline: cline_mcp_settings.json" },
        { name: "zed", label: "Zed: settings.json" },
      ],
      note: "في أي تطبيق MCP آخر اختر Streamable HTTP وأعطه العنوان نفسه.",
    },
    {
      id: "api",
      title: "Python وTypeScript وcURL",
      intro: "استدعِ الأدوات مباشرة عبر REST، أو صِل الخادم بنموذج لغوي عبر واجهة Anthropic أو OpenAI.",
      snippets: [
        { name: "curl", label: "cURL" },
        { name: "anthropic", label: "Python: Anthropic API" },
        { name: "openai", label: "TypeScript: OpenAI API" },
      ],
    },
  ],
  corpusLead: "٣٥١٬٥٩٦ رواية مفصولة، يمكن البحث في كل واحدة منها، من ١٠٧ كتب.",
  shelf: [
    { count: 4, label: "الكتب الأربعة", detail: "الكافي، ومن لا يحضره الفقيه، وتهذيب الأحكام، والاستبصار" },
    { count: 45, label: "المصادر الأولى", detail: "كتب تروي بأسانيدها، مثل بصائر الدرجات والمحاسن ومؤلَّفات الشيخ الصدوق" },
    { count: 1, label: "بحار الأنوار", detail: "موسوعة العلامة المجلسي" },
    { count: 57, label: "المجاميع المتأخرة", detail: "في الفقه والعقيدة والتفسير: وسائل الشيعة، ومستدرك الوسائل، وجامع أحاديث الشيعة، والوافي، والبرهان، ونور الثقلين، وإثبات الهداة، وغيرها" },
  ],
  corpusFacts: [
    {
      title: "التكرار ليس شاهدًا جديدًا",
      body: "إذا نقل كتاب متأخر عن كتاب متقدم أُدرج النقل تحت أقدم مصادره. فالرواية المكرَّرة في عشرة مجاميع تُعدُّ مرة واحدة.",
    },
    {
      title: "٣٦٬٥٦٥ اسمًا من الأسانيد",
      body: "كل اسم كما ورد في السند، مع الراوي الذي عُيِّن له، أو المحتملين إن كان الاسم مشتركًا.",
    },
    {
      title: "كتب الرجال بنصِّها",
      body: "النجاشي، والكشي، ورجال الطوسي وفهرسته، وخلاصة الحلي، ومعجم السيد الخوئي، ومستدركات النمازي، منقولة بالعربية مع الجزء والصفحة.",
    },
  ],
  toolsLead: "يختار مساعدك الأداة المناسبة بنفسه. وهذه القائمة لمن أراد أن يطلب أداة باسمها أو يستدعيها عبر REST.",
  columns: { tool: "الأداة", use: "متى تُستعمل", parameters: "المعاملات" },
  noParameters: "لا شيء",
  tools: {
    query_topic_hadiths: "ابدأ بها في كل عقيدة أو حكم أو حادثة. تبحث في الكتب المئة والسبعة بعبارات عربية متعددة، وتجمع المكرَّر تحت أقدم مصدر.",
    list_corpus_books: "لمعرفة الكتب المتاحة مع معرِّفاتها وأعدادها والتنبيهات عليها.",
    get_report_detail: "لفتح أي رواية بمعرِّفها: النص والإحالة والأسانيد والرواة، والرواية نفسها في الكتب الأخرى.",
    get_hadith_dossier: "لكل ما يتعلق برواية واحدة من الكتب الأربعة أو البحار: الأحكام والترجمة والشروح.",
    compute_witness_ledger: "كلما ورد في الجواب عدد. تعدُّ الشواهد والرواة المستقلين في قائمة من الروايات.",
    run_forensic_sweep: "لاختبار أسانيد موضوع ما: الانقطاع، والطرق المستقلة، وما يسلم منها من النقد الرجالي.",
    audit_claim_cluster: "لمعرفة الراوي الذي تدور عليه عدة روايات في الكتب الأربعة.",
    reconstruct_isnad_variants: "لمقابلة أسانيد الرواية الواحدة بين الكتب وكشف السقط أو الضمائر مع كلام الرجاليين.",
    test_rijal_principle: "لاختبار القواعد الرجالية الكلية (كمراسيل ابن أبي عمير) على شيوخه وتطبيقات المصنفين.",
    lookup_chain_name: "لمعرفة صاحب الاسم الوارد في السند، وعمَّن يروي ومن يروي عنه.",
    get_narrator_dossier: "لما قاله كل كتاب من كتب الرجال في راوٍ واحد، جنبًا إلى جنب.",
    search_reference_texts: "للبحث في كتب الرجال والتفسير والكلام عمَّا كتبه العلماء.",
    search_library: "للبحث السريع عن عبارة بالعربية أو الإنجليزية.",
    get_page: "لقراءة صفحة مطبوعة والتحقق من النقل في سياقه.",
    get_book_metadata: "لمعرفة مؤلف الكتاب وأجزائه والتنبيهات التحريرية عليه.",
    measure_topic_recall: "لقياس مدى استيعاب البحث الموضوعي. بطيئة، ولا يحتاج إليها الجواب عن الأسئلة.",
  },
  promptsLead: "ألصق أحدها في محادثة متصلة بـ Usul16، ثم غيِّر الموضوع إلى ما تريد.",
  prompts: [
    {
      title: "استقراء موضوع من جهتيه",
      text: "باستعمال Usul16 ابحث عمَّا ترويه كتب الحديث الشيعية في البداء. ابحث بعبارات عربية متعددة وبعناوين الأبواب، ثم ابحث على حدة عن الروايات التي تقيِّده أو تخالفه. صنِّف الروايات بحسب ما تقوله فعلًا. واذكر لكل رواية تعتمد عليها نصَّها والكتاب والجزء والصفحة والرابط. وخذ كل عدد من أداة عدِّ الشواهد، واختم ببيان ما جرى البحث فيه وما بقي غير محسوم.",
    },
    {
      title: "دراسة رواية واحدة",
      text: "باستعمال Usul16 افتح الرواية alkafi-858 (الكافي، ج ١، ص ٣٢٨). اذكر نصَّها، ثم ادرس سندها اسمًا اسمًا: من هو كل راوٍ، وما درجة الوثوق بتعيينه، وما قاله فيه النجاشي والطوسي والخوئي بنصِّه. وأي الكتب الأولى تروي الرواية نفسها، وأي الكتب المتأخرة تنقلها فحسب؟",
    },
    {
      title: "الموازنة في راوٍ مختلَف فيه",
      text: "باستعمال Usul16 اجمع ما قالته كتب الرجال في سهل بن زياد. انقل قول كل مؤلف بنصِّه مع الصفحة، وافصل المتقدمين عن المتأخرين. ثم اعرض حجة من يقبله وحجة من يردُّه، وبيِّن موضع الخلاف، واذكر كم مرة ورد في أسانيد الكتب الأربعة.",
    },
    {
      title: "ردُّ نقلٍ إلى مصدره",
      text: "وقفت على هذه الرواية: [ألصق النص هنا]. باستعمال Usul16 ابحث عن أقدم كتاب أوردها، وقارن ألفاظها بين الكتب، وبيِّن هل لها سند. وصرِّح إن كانت لا ترد إلا في مجموع متأخر، أو لم توجد في الكتب التي جرى البحث فيها.",
    },
  ],
  limits: [
    { title: "ارجع إلى الصفحة المطبوعة", body: "مع كل رواية جزؤها وصفحتها ورابط مصدرها. وقد يخطئ المساعد في الفهم أو الترجمة، فتحقَّق من الصفحة قبل النقل." },
    { title: "«لم يوجد» له حدود", body: "المعنى أنه لم يوجد في هذه الكتب بالألفاظ التي جُرِّبت، لا أن الرواية غير موجودة." },
    { title: "تعيين الرواة بيانات بحثية", body: "يجري تعيين الرواة آليًّا في معظمه، وبعض التعيينات غير مؤكد أو خاطئ. وتظهر حالة كل تعيين في الجواب." },
    { title: "البحث الواسع يحتاج إلى وقت", body: "قد يستغرق الموضوع الواسع دقيقة أو دقيقتين، فتجيب الأداة `running` ويعيد المساعد الطلب حتى تكتمل النتيجة." },
  ],
};

const COPY: Record<Locale, Copy> = { en, ar };

export const getMcpCopy = (locale: Locale): Copy => COPY[locale];
