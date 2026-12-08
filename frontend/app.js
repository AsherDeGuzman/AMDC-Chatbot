"use strict";

(function () {
  const SESSIONS_KEY = "amdc_chat_sessions_v1";
  const SETTINGS_KEY = "amdc_settings_v1";
  const MOBILE_BREAKPOINT = 840;

  const UI_COPY = {
    en: {
      newChat: "New chat",
      recentChats: "Recent chats",
      clear: "Clear",
      noChats: "No previous chats yet.",
      historyCaption: "Saved locally in this browser only.",
      sourcesBtn: "Approved Sources",
      safetyBtn: "Safety & Privacy",
      settingsLabel: "Settings",
      settingsTitle: "Settings & Accessibility",
      settingsSubtitle: "Display, language, and hospital accessibility options",
      settingLangLabel: "Language",
      settingLangHint: "English, Filipino, or Ilocano",
      settingThemeLabel: "Appearance",
      settingThemeHint: "Low-glare dark mode for clinical comfort",
      settingSizeLabel: "Text size",
      settingSizeHint: "Increase readability across all pages",
      settingContrastLabel: "High contrast",
      settingContrastHint: "Stronger borders, text contrast, and focus rings",
      settingMotionLabel: "Reduce motion",
      settingMotionHint: "Minimize animations and reveal replies instantly",
      settingVoiceLabel: "Read aloud button",
      settingVoiceHint: "Show a Listen control to hear answers spoken",
      greetingHeading: "Hi, how can I help you today?",
      greetingSub: "Grounded in approved health PDFs.",
      placeholder: "Ask a health question…",
      micro: "Approved PDFs only · Not medical advice · Don't share personal info.",
      langMicro: "",
      langSettingNote: "",
      thinking: "Searching approved PDFs…",
      copy: "Copy",
      copied: "Copied",
      listen: "Listen",
      stopListen: "Stop",
      openSource: "Open official PDF",
      viewExcerpt: "View excerpt",
      hideExcerpt: "Hide excerpt",
      ragHeading: "Sources",
      badges: {
        grounded: "Grounded",
        courtesy: "AMDC Assistant",
        conduct: "Respectful Conduct",
        abstention: "Staff confirmation needed",
        emergency: "Urgent emergency",
        boundary: "Clinical boundary",
      },
      prompts: [
        { label: "AMDC locations & hours", question: "Where is AMDC located and what are its office hours?", scope: false },
        { label: "AMDC fasting tests", question: "What tests require fasting at AMDC?", scope: false },
        { label: "Daily sugar limits", question: "What are the WHO recommendations on daily sugar intake?", scope: false },
        { label: "AMDC test prices", question: "What is the price of a CBC test at AMDC?", scope: true },
      ],
    },
    fil: {
      newChat: "Bagong usapan",
      recentChats: "Mga nakaraang usapan",
      clear: "Burahin",
      noChats: "Wala pang nakaraang usapan.",
      historyCaption: "Naka-save lang sa browser na ito.",
      sourcesBtn: "Aprubadong Dokumento",
      safetyBtn: "Kaligtasan at Privacy",
      settingsLabel: "Mga Setting",
      settingsTitle: "Mga Setting at Accessibility",
      settingsSubtitle: "Wika, tema, laki ng teksto, at accessibility para sa ospital",
      settingLangLabel: "Wika",
      settingLangHint: "English, Filipino, o Ilocano",
      settingThemeLabel: "Tema ng Screen",
      settingThemeHint: "Dark mode na banayad sa mata",
      settingSizeLabel: "Laki ng Teksto",
      settingSizeHint: "Mas madaling basahin sa anumang screen",
      settingContrastLabel: "Mataas na Contrast",
      settingContrastHint: "Mas malinaw na linya, teksto, at focus outline",
      settingMotionLabel: "Bawasan ang Galaw",
      settingMotionHint: "Alisin ang animasyon at ipakita agad ang sagot",
      settingVoiceLabel: "Pindutan para Basahin nang Malakas",
      settingVoiceHint: "Magpakita ng Listen button sa mga sagot",
      greetingHeading: "Kumusta, paano ako makakatulong?",
      greetingSub: "Nakabatay lamang sa mga aprubadong PDF.",
      placeholder: "Magtanong tungkol sa kalusugan…",
      micro: "Aprubadong PDF lang · Hindi medikal na payo · Huwag magbahagi ng personal na info.",
      langMicro: "Paalala: Kung wala pang salin sa Filipino, ipapakita ang aprubadong tekstong Ingles.",
      langSettingNote: "Kung wala pang balidadong salin sa Filipino, ipapakita ang opisyal na tekstong Ingles.",
      thinking: "Sinusuri ang mga aprubadong PDF…",
      copy: "Kopyahin",
      copied: "Nakopya",
      listen: "Pakinggan",
      stopListen: "Ihinto",
      openSource: "Buksan ang PDF",
      viewExcerpt: "Tingnan ang sipi",
      hideExcerpt: "Itago ang sipi",
      ragHeading: "Mga Sanggunian",
      badges: {
        grounded: "Nakabatay sa PDF",
        courtesy: "AMDC Assistant",
        conduct: "Magalang na Usapan",
        abstention: "Kailangan ng staff ng AMDC",
        emergency: "Agarang emergency",
        boundary: "Hangganang klinikal",
      },
      prompts: [
        { label: "Lokasyon at oras ng AMDC", question: "Where is AMDC located and what are its office hours?", scope: false },
        { label: "Mga test na may fasting", question: "What tests require fasting at AMDC?", scope: false },
        { label: "Limitasyon sa asukal", question: "What are the WHO recommendations on daily sugar intake?", scope: false },
        { label: "Presyo ng CBC sa AMDC", question: "Magkano ang CBC test sa AMDC?", scope: true },
      ],
    },
    ilo: {
      newChat: "Baro a saritaan",
      recentChats: "Dagiti napalabas a saritaan",
      clear: "Ikkaten",
      noChats: "Awan pay ti napalabas a saritaan.",
      historyCaption: "Naidulin iti daytoy a browser laeng.",
      sourcesBtn: "Naaprobaran a Dokumento",
      safetyBtn: "Kinatalged ken Privacy",
      settingsLabel: "Settings",
      settingsTitle: "Settings ken Accessibility",
      settingsSubtitle: "Pagsasao, tema, kadakkel ti teksto, ken accessibility iti ospital",
      settingLangLabel: "Pagsasao",
      settingLangHint: "English, Filipino, wenno Ilocano",
      settingThemeLabel: "Langlanga ti Screen",
      settingThemeHint: "Dark mode a naalumaymay iti mata",
      settingSizeLabel: "Kadakkel ti Teksto",
      settingSizeHint: "Padakkelen ti letra tapno nalaka a mabasa",
      settingContrastLabel: "Nangatngato a Contrast",
      settingContrastHint: "Nalawlawag a linia, letra, ken focus outline",
      settingMotionLabel: "Kissayan ti Gunay",
      settingMotionHint: "Ipabuya a dagus dagiti sungbat nga awan ti animasion",
      settingVoiceLabel: "Basaen a Napigsa",
      settingVoiceHint: "Ipakita ti Listen button tapno mangngeg ti sungbat",
      greetingHeading: "Kumusta, kasanoak a makatulong?",
      greetingSub: "Naibatay kadagiti naaprobaran a PDF laeng.",
      placeholder: "Agdamag maipapan iti salun-at…",
      micro: "Naaprobaran a PDF laeng · Saan a medikal a balakad · Saan nga mangited ti personal nga info.",
      langMicro: "Palagip: Prototype ti Ilocano; no awan pay ti patarus, maipakita ti tekstong Ingles.",
      langSettingNote: "Prototype pay laeng ti Ilocano; no awan ti naaprobaran a patarus, maipakita ti opisial a teksto iti Ingles.",
      thinking: "Agbirbirok kadagiti naaprobaran a PDF…",
      copy: "Kopiaen",
      copied: "Nakopia",
      listen: "Denggen",
      stopListen: "Isardeng",
      openSource: "Lukatan ti PDF",
      viewExcerpt: "Kitaen ti paset",
      hideExcerpt: "Ilemmeng ti paset",
      ragHeading: "Dagiti Pagibasaran",
      badges: {
        grounded: "Naibatay iti PDF",
        courtesy: "AMDC Assistant",
        conduct: "Nadayaw a Saritaan",
        abstention: "Makiuman iti staff ti AMDC",
        emergency: "Dagus nga emergency",
        boundary: "Pagannurotan iti kinatalged",
      },
      prompts: [
        { label: "Lokasion ken oras ti AMDC", question: "Where is AMDC located and what are its office hours?", scope: false },
        { label: "Eksamen a masapul ti fasting", question: "What tests require fasting at AMDC?", scope: false },
        { label: "Limitasion ti asukar", question: "What are the WHO recommendations on daily sugar intake?", scope: false },
        { label: "Presio ti CBC idiay AMDC", question: "Mano ti bayad ti CBC test idiay AMDC?", scope: true },
      ],
    },
  };

  const osDarkMedia = window.matchMedia
    ? window.matchMedia("(prefers-color-scheme: dark)")
    : null;
  const osReducedMotion = window.matchMedia
    ? window.matchMedia("(prefers-reduced-motion: reduce)").matches
    : false;

  let settings = {
    language: "en",
    theme: "light",
    fontSize: "default",
    highContrast: false,
    reducedMotion: osReducedMotion,
    readAloud: false,
  };

  let isBusy = false;
  let sessions = [];
  let activeSessionId = null;
  let allSources = [];
  let activeSpeechBtn = null;

  const layout = document.querySelector(".layout");
  const sidebarBackdrop = document.getElementById("sidebarBackdrop");
  const toggleSidebarBtn = document.getElementById("toggleSidebarBtn");
  const collapseSidebarBtn = document.getElementById("collapseSidebarBtn");
  const newChatBtn = document.getElementById("newChatBtn");
  const clearHistoryBtn = document.getElementById("clearHistoryBtn");
  const historyList = document.getElementById("historyList");
  const chatScroll = document.getElementById("chatScroll");
  const chatFeed = document.getElementById("chatFeed");
  const greetingStage = document.getElementById("greetingStage");
  const promptPills = document.getElementById("promptPills");
  const chatForm = document.getElementById("chatForm");
  const questionInput = document.getElementById("questionInput");
  const sendBtn = document.getElementById("sendBtn");
  const langMicro = document.getElementById("langMicro");
  const topbarLangBadge = document.getElementById("topbarLangBadge");
  const sourcesCountBadge = document.getElementById("sourcesCountBadge");

  const openSourcesBtn = document.getElementById("openSourcesBtn");
  const closeSourcesBtn = document.getElementById("closeSourcesBtn");
  const sourcesDrawer = document.getElementById("sourcesDrawer");
  const drawerBackdrop = document.getElementById("drawerBackdrop");
  const sourcesList = document.getElementById("sourcesList");
  const sourceSearchInput = document.getElementById("sourceSearchInput");

  const openSafetyBtn = document.getElementById("openSafetyBtn");
  const closeSafetyBtn = document.getElementById("closeSafetyBtn");
  const safetyModal = document.getElementById("safetyModal");
  const safetyBackdrop = document.getElementById("safetyBackdrop");

  const openSettingsTopBtn = document.getElementById("openSettingsTopBtn");
  const openSettingsSidebarBtn = document.getElementById("openSettingsSidebarBtn");
  const closeSettingsBtn = document.getElementById("closeSettingsBtn");
  const settingsModal = document.getElementById("settingsModal");
  const settingsBackdrop = document.getElementById("settingsBackdrop");
  const settingsLangNote = document.getElementById("settingsLangNote");
  const toggleContrast = document.getElementById("toggleContrast");
  const toggleMotion = document.getElementById("toggleMotion");
  const toggleReadAloud = document.getElementById("toggleReadAloud");

  function getCopy() {
    return UI_COPY[settings.language] || UI_COPY.en;
  }

  function loadSettings() {
    try {
      const raw = localStorage.getItem(SETTINGS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") {
          if (UI_COPY[parsed.language]) settings.language = parsed.language;
          if (["light", "dark", "system"].includes(parsed.theme)) settings.theme = parsed.theme;
          if (["default", "large", "xlarge"].includes(parsed.fontSize)) settings.fontSize = parsed.fontSize;
          if (typeof parsed.highContrast === "boolean") settings.highContrast = parsed.highContrast;
          if (typeof parsed.reducedMotion === "boolean") settings.reducedMotion = parsed.reducedMotion;
          if (typeof parsed.readAloud === "boolean") settings.readAloud = parsed.readAloud;
        }
      }
    } catch (_err) {
      // Ignore storage errors
    }
  }

  function saveSettings() {
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
    } catch (_err) {
      // Ignore storage errors
    }
  }

  function resolveTheme(themePref) {
    if (themePref === "system") {
      return osDarkMedia && osDarkMedia.matches ? "dark" : "light";
    }
    return themePref === "dark" ? "dark" : "light";
  }

  function applySettings() {
    const root = document.documentElement;
    root.setAttribute("data-theme", resolveTheme(settings.theme));
    root.setAttribute("data-font-size", settings.fontSize);
    root.setAttribute("data-contrast", settings.highContrast ? "high" : "normal");
    root.setAttribute("data-reduced-motion", settings.reducedMotion ? "true" : "false");
    root.setAttribute("lang", settings.language === "en" ? "en" : "tl");

    topbarLangBadge.textContent = settings.language.toUpperCase();

    document.querySelectorAll("#langControl .seg-btn").forEach((btn) => {
      const active = btn.getAttribute("data-lang") === settings.language;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    document.querySelectorAll("#themeControl .seg-btn").forEach((btn) => {
      const active = btn.getAttribute("data-theme") === settings.theme;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    document.querySelectorAll("#fontSizeControl .seg-btn").forEach((btn) => {
      const active = btn.getAttribute("data-size") === settings.fontSize;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });

    toggleContrast.setAttribute("aria-checked", String(settings.highContrast));
    toggleMotion.setAttribute("aria-checked", String(settings.reducedMotion));
    toggleReadAloud.setAttribute("aria-checked", String(settings.readAloud));

    document.querySelectorAll(".listen-btn").forEach((btn) => {
      btn.classList.toggle("hidden", !settings.readAloud);
    });

    applyLanguageCopy();
  }

  function stopSpeech() {
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    if (activeSpeechBtn) {
      activeSpeechBtn.textContent = getCopy().listen;
      activeSpeechBtn = null;
    }
  }

  function createBotAvatarSvg(size) {
    const wrap = document.createElement("div");
    wrap.className = "bot-avatar-sm";
    wrap.setAttribute("aria-hidden", "true");
    if (size && size !== 32) {
      wrap.style.width = size + "px";
      wrap.style.height = size + "px";
    }
    const img = document.createElement("img");
    img.src = "/static/assets/amdc-bot-avatar.png?v=2";
    img.alt = "";
    img.decoding = "async";
    wrap.appendChild(img);
    return wrap;
  }

  function loadSessions() {
    try {
      const raw = localStorage.getItem(SESSIONS_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      sessions = Array.isArray(parsed) ? parsed : [];
    } catch (_err) {
      sessions = [];
    }
  }

  function saveSessions() {
    try {
      localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions.slice(0, 40)));
    } catch (_err) {
      // Ignore storage quota issues
    }
  }

  function getActiveSession() {
    return sessions.find((s) => s.id === activeSessionId) || null;
  }

  function createSessionTitle(question) {
    const clean = question.trim().replace(/\s+/g, " ");
    return clean.length > 36 ? clean.slice(0, 36).trim() + "…" : clean;
  }

  function renderHistory() {
    const copy = getCopy();
    historyList.replaceChildren();
    clearHistoryBtn.classList.toggle("hidden", sessions.length === 0);

    if (sessions.length === 0) {
      const empty = document.createElement("div");
      empty.className = "history-empty";
      empty.textContent = copy.noChats;
      historyList.appendChild(empty);
      return;
    }

    sessions.forEach((session) => {
      const item = document.createElement("div");
      item.className = "history-item" + (session.id === activeSessionId ? " active" : "");

      const titleBtn = document.createElement("button");
      titleBtn.type = "button";
      titleBtn.className = "history-title-btn";
      titleBtn.textContent = session.title;
      titleBtn.title = session.title;
      titleBtn.addEventListener("click", () => {
        if (isBusy) return;
        selectSession(session.id);
        if (window.innerWidth <= MOBILE_BREAKPOINT) {
          setSidebarCollapsed(true);
        }
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "history-del-btn";
      delBtn.textContent = "×";
      delBtn.setAttribute("aria-label", "Delete chat");
      delBtn.addEventListener("click", (event) => {
        event.stopPropagation();
        if (isBusy) return;
        sessions = sessions.filter((s) => s.id !== session.id);
        saveSessions();
        if (activeSessionId === session.id) {
          startNewChat();
        } else {
          renderHistory();
        }
      });

      item.append(titleBtn, delBtn);
      historyList.appendChild(item);
    });
  }

  function appendFormattedInline(parent, text) {
    const tokenPattern = /(\*\*[^*]+\*\*|\[S\d+\])/g;
    let lastIndex = 0;
    let match;
    while ((match = tokenPattern.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parent.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const token = match[0];
      if (token.startsWith("**") && token.endsWith("**")) {
        const strong = document.createElement("strong");
        strong.textContent = token.slice(2, -2);
        parent.appendChild(strong);
      } else {
        const cite = document.createElement("span");
        cite.className = "inline-cite";
        cite.textContent = token.slice(1, -1);
        cite.title = "Source " + token.slice(1, -1);
        parent.appendChild(cite);
      }
      lastIndex = tokenPattern.lastIndex;
    }
    if (lastIndex < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
  }

  function renderProse(container, text) {
    container.replaceChildren();
    const lines = (text || "").split(/\r?\n/);
    let currentList = null;

    lines.forEach((rawLine) => {
      const line = rawLine.trim();
      if (!line) {
        currentList = null;
        return;
      }
      if (line.startsWith("• ") || line.startsWith("- ")) {
        if (!currentList) {
          currentList = document.createElement("ul");
          container.appendChild(currentList);
        }
        const li = document.createElement("li");
        appendFormattedInline(li, line.slice(2).trim());
        currentList.appendChild(li);
      } else if (/^\*\*[^*]+:\*\*$/.test(line)) {
        currentList = null;
        const label = document.createElement("div");
        label.className = "prose-section-label";
        label.textContent = line.slice(2, -2);
        container.appendChild(label);
      } else {
        currentList = null;
        const p = document.createElement("p");
        appendFormattedInline(p, line);
        container.appendChild(p);
      }
    });
  }

  function appendUserBubble(text, animate) {
    greetingStage.classList.add("hidden");
    const row = document.createElement("div");
    row.className = "msg-row user" + (animate ? " animate-in" : "");
    const bubble = document.createElement("div");
    bubble.className = "user-bubble";
    bubble.textContent = text;
    row.appendChild(bubble);
    chatFeed.appendChild(row);
  }

  function shortTitle(title) {
    if (!title) return "Source";
    return title.length > 34 ? title.slice(0, 34).trim() + "…" : title;
  }

  function resolveCitationPdfMeta(cit) {
    let filename = cit && cit.filename ? String(cit.filename).trim() : "";
    let pdfUrl = cit && cit.pdf_url ? String(cit.pdf_url).trim() : "";
    const sourceUri = cit && cit.source_uri ? String(cit.source_uri).trim() : "";

    if ((!filename || !pdfUrl) && allSources.length > 0 && cit) {
      const match = allSources.find(
        (src) =>
          (cit.source_id && src.source_id === cit.source_id) ||
          (cit.title && src.title === cit.title) ||
          (sourceUri && src.source_uri === sourceUri)
      );
      if (match) {
        if (!filename && match.filename) filename = String(match.filename).trim();
        if (!pdfUrl && match.pdf_url) pdfUrl = String(match.pdf_url).trim();
      }
    }
    return { filename, pdfUrl, sourceUri };
  }

  function buildPdfHref(meta, pageOrSection) {
    if (meta && meta.pdfUrl && /^\/api\/pdfs\/[^?#]+$/i.test(meta.pdfUrl)) {
      let href = meta.pdfUrl;
      if (pageOrSection) {
        const pageMatch = String(pageOrSection).match(/\bpage\s+(\d+)\b/i);
        if (pageMatch) {
          href += "#page=" + pageMatch[1];
        }
      }
      return href;
    }
    if (meta && meta.sourceUri && /^https?:\/\//i.test(meta.sourceUri)) {
      return meta.sourceUri;
    }
    return "";
  }

  function buildCitationsElement(citations) {
    const copy = getCopy();
    const section = document.createElement("section");
    section.className = "rag-evidence-section";

    const heading = document.createElement("h3");
    heading.className = "rag-evidence-heading";
    heading.textContent = copy.ragHeading;
    section.appendChild(heading);

    const list = document.createElement("div");
    list.className = "rag-evidence-list";

    citations.forEach((cit) => {
      const card = document.createElement("div");
      card.className = "rag-evidence-card";

      const head = document.createElement("div");
      head.className = "rag-evidence-head";

      const titleWrap = document.createElement("div");
      titleWrap.className = "rag-evidence-title-wrap";

      const marker = document.createElement("span");
      marker.className = "rag-marker-badge";
      marker.textContent = `[${cit.marker}]`;

      const fullTitle = document.createElement("span");
      fullTitle.className = "rag-evidence-title";
      fullTitle.textContent = cit.title;

      titleWrap.append(marker, fullTitle);
      head.appendChild(titleWrap);

      if (cit.page_or_section) {
        const badges = document.createElement("div");
        badges.className = "rag-evidence-badges";
        const page = document.createElement("span");
        page.textContent = cit.page_or_section;
        badges.appendChild(page);
        head.appendChild(badges);
      }

      card.appendChild(head);

      const pdfMeta = resolveCitationPdfMeta(cit);
      if (pdfMeta.filename) {
        const fileRow = document.createElement("div");
        fileRow.className = "rag-evidence-file";

        const fileLabel = document.createElement("span");
        fileLabel.className = "rag-evidence-file-label";
        fileLabel.textContent = "PDF:";

        const fileName = document.createElement("span");
        fileName.className = "rag-evidence-filename";
        fileName.textContent = pdfMeta.filename;

        fileRow.append(fileLabel, fileName);
        card.appendChild(fileRow);
      }

      const foot = document.createElement("div");
      foot.className = "rag-evidence-foot";
      const metaParts = [];
      if (cit.publisher) metaParts.push(cit.publisher);
      if (cit.published_date) metaParts.push(cit.published_date.slice(0, 4));
      if (cit.version) metaParts.push(cit.version);
      if (metaParts.length > 0) {
        const metaSpan = document.createElement("span");
        metaSpan.textContent = metaParts.join(" · ");
        foot.appendChild(metaSpan);
      }
      const footActions = document.createElement("div");
      footActions.className = "rag-evidence-actions";

      let excerptEl = null;
      if (cit.excerpt && cit.excerpt.trim()) {
        excerptEl = document.createElement("blockquote");
        excerptEl.className = "rag-evidence-excerpt hidden";
        excerptEl.textContent = cit.excerpt.trim();

        const toggleBtn = document.createElement("button");
        toggleBtn.type = "button";
        toggleBtn.className = "rag-excerpt-toggle";
        toggleBtn.textContent = copy.viewExcerpt;
        toggleBtn.setAttribute("aria-expanded", "false");
        toggleBtn.addEventListener("click", () => {
          const isHidden = excerptEl.classList.toggle("hidden");
          toggleBtn.textContent = isHidden ? getCopy().viewExcerpt : getCopy().hideExcerpt;
          toggleBtn.setAttribute("aria-expanded", String(!isHidden));
        });
        footActions.appendChild(toggleBtn);
      }

      const pdfHref = buildPdfHref(pdfMeta, cit.page_or_section);
      if (pdfHref) {
        const link = document.createElement("a");
        link.className = "citation-link";
        link.href = pdfHref;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = copy.openSource;
        footActions.appendChild(link);
      }

      if (footActions.childNodes.length > 0) {
        foot.appendChild(footActions);
      }
      if (foot.childNodes.length > 0) {
        card.appendChild(foot);
      }
      if (excerptEl) {
        card.appendChild(excerptEl);
      }
      list.appendChild(card);
    });

    section.appendChild(list);
    return section;
  }

  function createAssistantPlaceholderRow() {
    const copy = getCopy();
    greetingStage.classList.add("hidden");

    const row = document.createElement("div");
    row.className = "msg-row assistant";

    const avatar = createBotAvatarSvg(32);
    const content = document.createElement("div");
    content.className = "assistant-content";

    // Debounce skeleton shimmer so instant (<140ms) responses never flash a loader
    const timerId = setTimeout(() => {
      avatar.classList.add("avatar-thinking");
      const skel = document.createElement("div");
      skel.className = "skeleton-block";
      const label = document.createElement("div");
      label.className = "skeleton-label";
      label.textContent = copy.thinking;
      const l1 = document.createElement("div");
      l1.className = "skeleton-line w-92";
      const l2 = document.createElement("div");
      l2.className = "skeleton-line w-78";
      const l3 = document.createElement("div");
      l3.className = "skeleton-line w-54";

      skel.append(label, l1, l2, l3);
      content.appendChild(skel);
      scrollToBottom();
    }, 140);

    row.append(avatar, content);
    chatFeed.appendChild(row);
    scrollToBottom();
    return { row, avatar, content, timerId };
  }

  function populateAssistantContent(contentEl, data, options) {
    const stream = Boolean(options && options.stream);
    const copy = getCopy();
    contentEl.replaceChildren();
    contentEl.classList.remove("is-emergency", "is-warning");

    let badgeText = copy.badges.grounded;
    let badgeClass = "status-tag grounded";
    const conductCategories = ["profanity", "harassment-or-threat", "inappropriate-content"];
    if (data.safety_category === "emergency") {
      contentEl.classList.add("is-emergency");
      badgeText = copy.badges.emergency;
      badgeClass = "status-tag emergency";
    } else if (conductCategories.includes(data.safety_category)) {
      contentEl.classList.add("is-warning");
      badgeText = copy.badges.conduct;
      badgeClass = "status-tag warning";
    } else if (data.safety_category === "courtesy") {
      badgeText = copy.badges.courtesy;
      badgeClass = "status-tag grounded";
    } else if (data.abstained) {
      contentEl.classList.add("is-warning");
      badgeText = copy.badges.abstention;
      badgeClass = "status-tag warning";
    } else if (data.escalated) {
      contentEl.classList.add("is-warning");
      badgeText = copy.badges.boundary;
      badgeClass = "status-tag warning";
    }

    const metaRow = document.createElement("div");
    metaRow.className = "msg-meta-row";

    const tag = document.createElement("span");
    tag.className = badgeClass;
    tag.textContent = badgeText;
    metaRow.appendChild(tag);

    const actions = document.createElement("div");
    actions.className = "msg-actions";

    if (window.speechSynthesis) {
      const listenBtn = document.createElement("button");
      listenBtn.type = "button";
      listenBtn.className = "action-chip-btn listen-btn" + (settings.readAloud ? "" : " hidden");
      listenBtn.textContent = copy.listen;
      listenBtn.addEventListener("click", () => {
        if (activeSpeechBtn === listenBtn) {
          stopSpeech();
          return;
        }
        stopSpeech();
        const utter = new SpeechSynthesisUtterance(
          (data.answer || "").replace(/\[S\d+\]/g, "").replace(/\*\*/g, "")
        );
        utter.lang = settings.language === "en" ? "en-US" : "fil-PH";
        utter.onend = () => {
          if (activeSpeechBtn === listenBtn) {
            listenBtn.textContent = getCopy().listen;
            activeSpeechBtn = null;
          }
        };
        activeSpeechBtn = listenBtn;
        listenBtn.textContent = getCopy().stopListen;
        window.speechSynthesis.speak(utter);
      });
      actions.appendChild(listenBtn);
    }

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "action-chip-btn";
    copyBtn.textContent = copy.copy;
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(data.answer || "");
        copyBtn.textContent = getCopy().copied;
        setTimeout(() => {
          copyBtn.textContent = getCopy().copy;
        }, 1400);
      } catch (_err) {
        // Clipboard unavailable
      }
    });
    actions.appendChild(copyBtn);
    metaRow.appendChild(actions);
    contentEl.appendChild(metaRow);

    const prose = document.createElement("div");
    prose.className = "answer-prose";
    contentEl.appendChild(prose);

    const fullText = data.answer || "";

    function appendExtras() {
      if (data.escalation_note) {
        const esc = document.createElement("div");
        esc.className = "escalation-note";
        esc.textContent = data.escalation_note;
        contentEl.appendChild(esc);
      }
      if (Array.isArray(data.citations) && data.citations.length > 0) {
        contentEl.appendChild(buildCitationsElement(data.citations));
      }
      scrollToBottom();
    }

    if (!stream || settings.reducedMotion || fullText.length < 16) {
      renderProse(prose, fullText);
      appendExtras();
      return Promise.resolve();
    }

    return new Promise((resolve) => {
      const tokens = fullText.match(/\S+\s*/g) || [fullText];
      const total = tokens.length;
      const durationMs = Math.min(620, Math.max(240, total * 6));
      const startTime = performance.now();

      function renderWithCursor(partial) {
        renderProse(prose, partial);
        const lastBlock = prose.lastElementChild;
        const target = lastBlock && lastBlock.tagName === "UL"
          ? lastBlock.lastElementChild
          : lastBlock;
        if (target) {
          const cursor = document.createElement("span");
          cursor.className = "streaming-cursor";
          cursor.setAttribute("aria-hidden", "true");
          target.appendChild(cursor);
        }
      }

      function step(now) {
        const elapsed = now - startTime;
        const progress = Math.min(1, elapsed / durationMs);
        const count = Math.max(1, Math.floor(progress * total));
        renderWithCursor(tokens.slice(0, count).join(""));
        scrollToBottom();
        if (progress < 1) {
          requestAnimationFrame(step);
        } else {
          renderProse(prose, fullText);
          appendExtras();
          resolve();
        }
      }
      requestAnimationFrame(step);
    });
  }

  function appendAssistantMessageImmediate(data) {
    greetingStage.classList.add("hidden");
    const row = document.createElement("div");
    row.className = "msg-row assistant";
    const avatar = createBotAvatarSvg(32);
    const content = document.createElement("div");
    content.className = "assistant-content";
    row.append(avatar, content);
    chatFeed.appendChild(row);
    populateAssistantContent(content, data, { stream: false });
  }

  function scrollToBottom() {
    chatScroll.scrollTop = chatScroll.scrollHeight;
  }

  function clearMessagesView() {
    Array.from(chatFeed.children).forEach((child) => {
      if (child !== greetingStage) child.remove();
    });
  }

  function startNewChat() {
    stopSpeech();
    activeSessionId = null;
    clearMessagesView();
    greetingStage.classList.remove("hidden");
    renderHistory();
    questionInput.focus();
  }

  function selectSession(sessionId) {
    stopSpeech();
    const session = sessions.find((s) => s.id === sessionId);
    if (!session) return;
    activeSessionId = session.id;
    clearMessagesView();
    if (!session.messages || session.messages.length === 0) {
      greetingStage.classList.remove("hidden");
    } else {
      greetingStage.classList.add("hidden");
      session.messages.forEach((msg) => {
        if (msg.role === "user") {
          appendUserBubble(msg.text, false);
        } else {
          appendAssistantMessageImmediate(msg.data);
        }
      });
    }
    renderHistory();
    scrollToBottom();
  }

  function ensureActiveSession(firstQuestion) {
    let session = getActiveSession();
    if (!session) {
      session = {
        id: "chat-" + Date.now() + "-" + Math.random().toString(36).slice(2, 7),
        title: createSessionTitle(firstQuestion),
        updatedAt: Date.now(),
        messages: [],
      };
      sessions.unshift(session);
      activeSessionId = session.id;
    } else {
      session.updatedAt = Date.now();
      sessions = [session, ...sessions.filter((s) => s.id !== session.id)];
    }
    return session;
  }

  function applyLanguageCopy() {
    const copy = getCopy();
    document.getElementById("newChatLabel").textContent = copy.newChat;
    document.getElementById("recentChatsLabel").textContent = copy.recentChats;
    clearHistoryBtn.textContent = copy.clear;
    document.getElementById("historyCaption").textContent = copy.historyCaption;
    document.getElementById("sourcesBtnLabel").textContent = copy.sourcesBtn;
    document.getElementById("safetyBtnLabel").textContent = copy.safetyBtn;
    document.getElementById("settingsSidebarLabel").textContent = copy.settingsLabel;
    document.getElementById("topbarSettingsLabel").textContent = copy.settingsLabel;
    document.getElementById("settingsModalTitle").textContent = copy.settingsTitle;
    document.getElementById("settingsModalSubtitle").textContent = copy.settingsSubtitle;
    document.getElementById("settingLangLabel").textContent = copy.settingLangLabel;
    document.getElementById("settingLangHint").textContent = copy.settingLangHint;
    document.getElementById("settingThemeLabel").textContent = copy.settingThemeLabel;
    document.getElementById("settingThemeHint").textContent = copy.settingThemeHint;
    document.getElementById("settingSizeLabel").textContent = copy.settingSizeLabel;
    document.getElementById("settingSizeHint").textContent = copy.settingSizeHint;
    document.getElementById("settingContrastLabel").textContent = copy.settingContrastLabel;
    document.getElementById("settingContrastHint").textContent = copy.settingContrastHint;
    document.getElementById("settingMotionLabel").textContent = copy.settingMotionLabel;
    document.getElementById("settingMotionHint").textContent = copy.settingMotionHint;
    document.getElementById("settingVoiceLabel").textContent = copy.settingVoiceLabel;
    document.getElementById("settingVoiceHint").textContent = copy.settingVoiceHint;

    document.getElementById("greetingHeading").textContent = copy.greetingHeading;
    document.getElementById("greetingSub").textContent = copy.greetingSub;
    questionInput.placeholder = copy.placeholder;
    document.getElementById("composerMicro").textContent = copy.micro;

    if (copy.langMicro) {
      langMicro.textContent = copy.langMicro;
      langMicro.classList.remove("hidden");
    } else {
      langMicro.textContent = "";
      langMicro.classList.add("hidden");
    }

    if (copy.langSettingNote) {
      settingsLangNote.textContent = copy.langSettingNote;
      settingsLangNote.classList.remove("hidden");
    } else {
      settingsLangNote.textContent = "";
      settingsLangNote.classList.add("hidden");
    }

    promptPills.replaceChildren();
    copy.prompts.forEach((item) => {
      const pill = document.createElement("button");
      pill.type = "button";
      pill.className = item.scope ? "prompt-pill is-scope" : "prompt-pill";
      pill.textContent = item.label;
      pill.addEventListener("click", () => {
        if (isBusy) return;
        submitQuestion(item.question);
      });
      promptPills.appendChild(pill);
    });

    renderHistory();
  }

  function autoResizeInput() {
    questionInput.style.height = "auto";
    questionInput.style.height = Math.min(questionInput.scrollHeight, 130) + "px";
  }

  async function submitQuestion(rawQuestion) {
    const question = rawQuestion.trim();
    if (!question || isBusy) return;

    stopSpeech();
    isBusy = true;
    sendBtn.disabled = true;
    questionInput.value = "";
    autoResizeInput();

    const session = ensureActiveSession(question);
    session.messages.push({ role: "user", text: question });
    saveSessions();
    renderHistory();

    appendUserBubble(question, true);
    const placeholder = createAssistantPlaceholderRow();

    try {
      const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question, language: settings.language }),
      });

      let payload;
      if (!response.ok) {
        const errPayload = await response.json().catch(() => ({}));
        payload = {
          answer:
            errPayload.detail ||
            "The assistant is temporarily unable to verify documents. Please try again shortly.",
          citations: [],
          safety_category: "clear",
          escalated: true,
          abstained: true,
          escalation_note:
            "Please contact Assumption Medical Diagnostic Center Inc. (AMDC) staff directly.",
        };
      } else {
        payload = await response.json();
      }

      session.messages.push({ role: "assistant", data: payload });
      session.updatedAt = Date.now();
      saveSessions();

      clearTimeout(placeholder.timerId);
      placeholder.avatar.classList.remove("avatar-thinking");
      await populateAssistantContent(placeholder.content, payload, { stream: true });
    } catch (_err) {
      const fallback = {
        answer: "Unable to reach the AMDC assistant service. Please check that the server is running.",
        citations: [],
        safety_category: "clear",
        escalated: true,
        abstained: true,
        escalation_note:
          "Please contact Assumption Medical Diagnostic Center Inc. (AMDC) staff directly.",
      };
      session.messages.push({ role: "assistant", data: fallback });
      saveSessions();
      clearTimeout(placeholder.timerId);
      placeholder.avatar.classList.remove("avatar-thinking");
      await populateAssistantContent(placeholder.content, fallback, { stream: true });
    } finally {
      isBusy = false;
      sendBtn.disabled = false;
      scrollToBottom();
      questionInput.focus();
    }
  }

  function setSidebarCollapsed(collapsed) {
    layout.classList.toggle("sidebar-collapsed", collapsed);
    const isMobile = window.innerWidth <= MOBILE_BREAKPOINT;
    sidebarBackdrop.classList.toggle("hidden", !isMobile || collapsed);
  }

  async function loadStatus() {
    try {
      const res = await fetch("/api/status");
      if (!res.ok) return;
      const data = await res.json();
      if (typeof data.approved_sources === "number") {
        sourcesCountBadge.textContent = String(data.approved_sources);
      }
    } catch (_err) {
      // Keep default count
    }
  }

  function renderSourcesList(filterText) {
    const copy = getCopy();
    const query = (filterText || "").trim().toLowerCase();
    const filtered = allSources.filter((src) => {
      if (!query) return true;
      return (
        src.title.toLowerCase().includes(query) ||
        src.topic.toLowerCase().includes(query) ||
        src.publisher_or_owner.toLowerCase().includes(query) ||
        (src.filename && src.filename.toLowerCase().includes(query))
      );
    });

    sourcesList.replaceChildren();
    if (filtered.length === 0) {
      const empty = document.createElement("p");
      empty.className = "drawer-subtitle";
      empty.textContent = "No approved PDFs match your filter.";
      sourcesList.appendChild(empty);
      return;
    }

    filtered.forEach((src) => {
      const card = document.createElement("div");
      card.className = "source-card";

      const top = document.createElement("div");
      top.className = "source-card-top";
      const title = document.createElement("h3");
      title.textContent = src.title;
      const tag = document.createElement("span");
      tag.className = "approved-tag";
      tag.textContent = src.approval_status || "approved";
      top.append(title, tag);
      card.appendChild(top);

      if (src.filename) {
        const fileRow = document.createElement("div");
        fileRow.className = "rag-evidence-file source-card-file";
        const fileLabel = document.createElement("span");
        fileLabel.className = "rag-evidence-file-label";
        fileLabel.textContent = "PDF:";
        const fileName = document.createElement("span");
        fileName.className = "rag-evidence-filename";
        fileName.textContent = src.filename;
        fileRow.append(fileLabel, fileName);
        card.appendChild(fileRow);
      }

      const meta = document.createElement("div");
      meta.className = "source-card-meta";
      const topic = document.createElement("span");
      topic.textContent = "Topic: " + src.topic.replace(/-/g, " ");
      meta.appendChild(topic);

      if (src.published_date) {
        const d = document.createElement("span");
        d.textContent = src.published_date.slice(0, 4);
        meta.appendChild(d);
      }
      const pdfHref = buildPdfHref(
        {
          filename: src.filename || "",
          pdfUrl: src.pdf_url || "",
          sourceUri: src.source_uri || "",
        },
        ""
      );
      if (pdfHref) {
        const link = document.createElement("a");
        link.className = "citation-link";
        link.href = pdfHref;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = copy.openSource;
        meta.appendChild(link);
      }
      card.appendChild(meta);
      sourcesList.appendChild(card);
    });
  }

  async function ensureSourcesLoaded() {
    if (allSources.length > 0) return;
    try {
      const res = await fetch("/api/sources");
      if (!res.ok) return;
      const data = await res.json();
      allSources = Array.isArray(data.sources) ? data.sources : [];
    } catch (_err) {
      allSources = [];
    }
  }

  async function openSourcesDrawer() {
    sourcesDrawer.classList.remove("hidden");
    drawerBackdrop.classList.remove("hidden");
    await ensureSourcesLoaded();
    renderSourcesList(sourceSearchInput.value);
    sourceSearchInput.focus();
  }

  function closeSourcesDrawer() {
    sourcesDrawer.classList.add("hidden");
    drawerBackdrop.classList.add("hidden");
  }

  function openSafetyModal() {
    safetyModal.classList.remove("hidden");
    safetyBackdrop.classList.remove("hidden");
    closeSafetyBtn.focus();
  }

  function closeSafetyModal() {
    safetyModal.classList.add("hidden");
    safetyBackdrop.classList.add("hidden");
  }

  function openSettingsModal() {
    settingsModal.classList.remove("hidden");
    settingsBackdrop.classList.remove("hidden");
    closeSettingsBtn.focus();
  }

  function closeSettingsModal() {
    settingsModal.classList.add("hidden");
    settingsBackdrop.classList.add("hidden");
  }

  // Sidebar & chat listeners
  toggleSidebarBtn.addEventListener("click", () => {
    setSidebarCollapsed(!layout.classList.contains("sidebar-collapsed"));
  });
  collapseSidebarBtn.addEventListener("click", () => setSidebarCollapsed(true));
  sidebarBackdrop.addEventListener("click", () => setSidebarCollapsed(true));

  newChatBtn.addEventListener("click", () => {
    if (isBusy) return;
    startNewChat();
    if (window.innerWidth <= MOBILE_BREAKPOINT) {
      setSidebarCollapsed(true);
    }
  });

  clearHistoryBtn.addEventListener("click", () => {
    if (isBusy) return;
    sessions = [];
    saveSessions();
    startNewChat();
  });

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitQuestion(questionInput.value);
  });

  questionInput.addEventListener("input", autoResizeInput);
  questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitQuestion(questionInput.value);
    }
  });

  // Drawers & modals
  openSourcesBtn.addEventListener("click", openSourcesDrawer);
  closeSourcesBtn.addEventListener("click", closeSourcesDrawer);
  drawerBackdrop.addEventListener("click", closeSourcesDrawer);
  sourceSearchInput.addEventListener("input", () => renderSourcesList(sourceSearchInput.value));

  openSafetyBtn.addEventListener("click", openSafetyModal);
  closeSafetyBtn.addEventListener("click", closeSafetyModal);
  safetyBackdrop.addEventListener("click", closeSafetyModal);

  openSettingsTopBtn.addEventListener("click", openSettingsModal);
  openSettingsSidebarBtn.addEventListener("click", openSettingsModal);
  closeSettingsBtn.addEventListener("click", closeSettingsModal);
  settingsBackdrop.addEventListener("click", closeSettingsModal);

  // Settings controls
  document.querySelectorAll("#langControl .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const lang = btn.getAttribute("data-lang");
      if (!lang || !UI_COPY[lang]) return;
      settings.language = lang;
      saveSettings();
      applySettings();
    });
  });

  document.querySelectorAll("#themeControl .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const theme = btn.getAttribute("data-theme");
      if (!theme) return;
      settings.theme = theme;
      saveSettings();
      applySettings();
    });
  });

  document.querySelectorAll("#fontSizeControl .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const size = btn.getAttribute("data-size");
      if (!size) return;
      settings.fontSize = size;
      saveSettings();
      applySettings();
    });
  });

  toggleContrast.addEventListener("click", () => {
    settings.highContrast = !settings.highContrast;
    saveSettings();
    applySettings();
  });

  toggleMotion.addEventListener("click", () => {
    settings.reducedMotion = !settings.reducedMotion;
    saveSettings();
    applySettings();
  });

  toggleReadAloud.addEventListener("click", () => {
    settings.readAloud = !settings.readAloud;
    if (!settings.readAloud) stopSpeech();
    saveSettings();
    applySettings();
  });

  if (osDarkMedia && osDarkMedia.addEventListener) {
    osDarkMedia.addEventListener("change", () => {
      if (settings.theme === "system") {
        applySettings();
      }
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!sourcesDrawer.classList.contains("hidden")) closeSourcesDrawer();
      if (!safetyModal.classList.contains("hidden")) closeSafetyModal();
      if (!settingsModal.classList.contains("hidden")) closeSettingsModal();
    }
  });

  window.addEventListener("beforeunload", stopSpeech);

  // Init
  loadSettings();
  loadSessions();
  if (window.innerWidth <= MOBILE_BREAKPOINT) {
    setSidebarCollapsed(true);
  }
  applySettings();
  loadStatus();
  ensureSourcesLoaded();
})();
