import type {
  AgentAvailability,
  Bootstrap,
  ComfyStatus,
  Conversation,
  EventPayload,
  Message,
  Settings,
  StatusPayload,
} from "./types";

export const isTauri = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

type Unlisten = () => void;

export interface Api {
  bootstrap(): Promise<Bootstrap>;
  checkAgents(): Promise<AgentAvailability[]>;
  saveSettings(settings: Settings): Promise<void>;
  listConversations(characterId: string): Promise<Conversation[]>;
  getMessages(conversationId: string): Promise<Message[]>;
  deleteConversation(conversationId: string): Promise<void>;
  renameConversation(conversationId: string, title: string): Promise<void>;
  openWorkspace(characterId: string): Promise<void>;
  openFile(characterId: string, path: string): Promise<void>;
  existingFiles(characterId: string, paths: string[]): Promise<boolean[]>;
  cancelRun(characterId: string): Promise<void>;
  /** Image in her workspace as a data: URL (for previews). */
  readImage(characterId: string, path: string): Promise<string>;
  /** Audio in her workspace as a data: URL (in-chat player). */
  readAudio(characterId: string, path: string): Promise<string>;
  /** Markdown / text file in her workspace (in-app reader). */
  readText(characterId: string, path: string): Promise<string>;
  /** Copy a dropped file into her workspace; returns e.g. `inputs/foo.png`. */
  importFile(characterId: string, path: string): Promise<string>;
  /** Save pasted bytes into her workspace; returns e.g. `inputs/paste.png`. */
  saveUpload(characterId: string, name: string, data: Uint8Array): Promise<string>;
  checkComfyui(url?: string | null): Promise<ComfyStatus>;
  sendMessage(args: {
    characterId: string;
    conversationId: string | null;
    text: string;
  }): Promise<{ conversation: Conversation; userMessage: Message; runId: string }>;
  onAgentEvent(cb: (p: EventPayload) => void): Promise<Unlisten>;
  onAgentStatus(cb: (p: StatusPayload) => void): Promise<Unlisten>;
}

async function tauriApi(): Promise<Api> {
  const { invoke } = await import("@tauri-apps/api/core");
  const { listen } = await import("@tauri-apps/api/event");
  return {
    bootstrap: () => invoke("bootstrap"),
    checkAgents: () => invoke("check_agents"),
    saveSettings: (settings) => invoke("save_settings", { settings }),
    listConversations: (characterId) => invoke("list_conversations", { characterId }),
    getMessages: (conversationId) => invoke("get_messages", { conversationId }),
    deleteConversation: (conversationId) => invoke("delete_conversation", { conversationId }),
    renameConversation: (conversationId, title) =>
      invoke("rename_conversation", { conversationId, title }),
    openWorkspace: (characterId) => invoke("open_workspace", { characterId }),
    openFile: (characterId, path) => invoke("open_file", { characterId, path }),
    existingFiles: (characterId, paths) => invoke("existing_files", { characterId, paths }),
    cancelRun: (characterId) => invoke("cancel_run", { characterId }),
    readImage: (characterId, path) => invoke("read_image", { characterId, path }),
    readAudio: (characterId, path) => invoke("read_audio", { characterId, path }),
    readText: (characterId, path) => invoke("read_text", { characterId, path }),
    importFile: (characterId, path) => invoke("import_file", { characterId, path }),
    saveUpload: (characterId, name, data) => invoke("save_upload", { characterId, name, data: Array.from(data) }),
    checkComfyui: (url) => invoke("check_comfyui", { url: url ?? null }),
    sendMessage: (args) => invoke("send_message", args),
    onAgentEvent: (cb) => listen<EventPayload>("agent-event", (e) => cb(e.payload)),
    onAgentStatus: (cb) => listen<StatusPayload>("agent-status", (e) => cb(e.payload)),
  };
}

/** In-browser mock so the UI can be previewed with plain `npm run dev`. */
async function mockApi(): Promise<Api> {
  const iris = (await import("../characters/iris/character.json")).default as any;
  const poppy = (await import("../characters/poppy/character.json")).default as any;
  const claire = (await import("../characters/claire/character.json")).default as any;
  const melody = (await import("../characters/melody/character.json")).default as any;
  const ruby = (await import("../characters/ruby/character.json")).default as any;
  const nova = (await import("../characters/nova/character.json")).default as any;
  const characters = [
    { ...iris, skills: [{ name: "reading-notes", description: "读书笔记" }, { name: "writing-polish", description: "润色" }] },
    { ...poppy, skills: [{ name: "painting", description: "画图、改图、拆图层" }, { name: "image-prompt-reverse", description: "反推提示词" }] },
    { ...claire, skills: [{ name: "financial-analysis", description: "财务分析与经济学" }, { name: "stock-analysis", description: "个股技术分析" }] },
    { ...melody, skills: [{ name: "music-composing", description: "作曲、谱曲、纯音乐" }] },
    { ...ruby, skills: [{ name: "healthy-cooking", description: "吃什么、健康菜谱" }, { name: "nutrition-analysis", description: "食物照片营养分析" }, { name: "sports-coach", description: "运动与训练计划" }] },
    { ...nova, skills: [{ name: "game-advisor", description: "游戏推荐、攻略、价格" }, { name: "travel-planner", description: "旅游行程、天气、预算" }] },
  ];
  const convs: Conversation[] = [];
  const msgs: Record<string, Message[]> = {};
  let nextId = 1;
  const eventCbs: ((p: EventPayload) => void)[] = [];
  const statusCbs: ((p: StatusPayload) => void)[] = [];
  const now = () => new Date().toISOString();
  const add = (cid: string, role: Message["role"], content: string, meta: any = {}) => {
    const m: Message = { id: nextId++, conversationId: cid, role, content, meta, createdAt: now() };
    (msgs[cid] ||= []).push(m);
    return m;
  };
  return {
    bootstrap: async () => ({ characters, settings: { characters: {} }, dataDir: "(browser mock)", activeRuns: [] }),
    // `?missing=claude,dsh` previews the "agent not installed" warning.
    checkAgents: async () => {
      const missing = new URLSearchParams(location.search).get("missing")?.split(",") ?? ["codex"];
      return ([
        { provider: "claude", bin: "claude", version: "mock" },
        { provider: "codex", bin: "codex", version: "mock" },
        { provider: "deepseek", bin: "dsh", version: "0.2.2-rc.1" },
      ] as const).map(({ provider, bin, version }): AgentAvailability =>
        missing.includes(bin) || missing.includes(provider)
          ? { provider, path: null, version: null }
          : { provider, path: `/mock/${bin}`, version },
      );
    },
    saveSettings: async () => {},
    listConversations: async (cid) => convs.filter((c) => c.characterId === cid),
    getMessages: async (id) => msgs[id] || [],
    deleteConversation: async (id) => {
      const i = convs.findIndex((c) => c.id === id);
      if (i >= 0) convs.splice(i, 1);
    },
    renameConversation: async (id, title) => {
      const c = convs.find((c) => c.id === id);
      if (c) c.title = title;
    },
    openWorkspace: async () => {},
    openFile: async (_c, path) => alert(`(浏览器预览) 打开 ${path}`),
    existingFiles: async (_c, paths) => paths.map(() => true),
    cancelRun: async () => {},
    readImage: async () => "/characters/poppy/poses/reading.png",
    // a short generated tone so the in-chat player can be previewed in the browser
    readAudio: async () => {
      const rate = 8000, n = rate * 2, buf = new DataView(new ArrayBuffer(44 + n * 2));
      const str = (o: number, t: string) => [...t].forEach((ch, i) => buf.setUint8(o + i, ch.charCodeAt(0)));
      str(0, "RIFF"); buf.setUint32(4, 36 + n * 2, true); str(8, "WAVEfmt "); buf.setUint32(16, 16, true);
      buf.setUint16(20, 1, true); buf.setUint16(22, 1, true); buf.setUint32(24, rate, true); buf.setUint32(28, rate * 2, true);
      buf.setUint16(32, 2, true); buf.setUint16(34, 16, true); str(36, "data"); buf.setUint32(40, n * 2, true);
      for (let i = 0; i < n; i++) buf.setInt16(44 + i * 2, Math.sin((i / rate) * 2 * Math.PI * [523, 659, 784][Math.floor((i / n) * 3)]) * 6000 * (1 - (i % (n / 3)) / (n / 3)), true);
      return URL.createObjectURL(new Blob([buf], { type: "audio/wav" }));
    },
    readText: async (_c, path) =>
      path.endsWith(".txt")
        ? "纯文本预览\n第二行"
        : `# ${path.split(/[\\/]/).pop()}\n\n浏览器预览模式下的示例文档。\n\n## 一、结论\n\n**可以考虑买入**，但别追高。\n\n| 指标 | 数值 |\n|---|---|\n| 收盘 | 182.3 |\n| MA20 | 176.8 |\n\n## 二、依据\n\n- 均线多头排列\n- 量能温和放大\n\n> 以上为基于历史数据的分析，不构成投资建议。\n\n## 三、关键价位\n\n1. 支撑 175\n2. 压力 190\n\n![走势图](chart.png)\n\n[另一份笔记](笔记.md)\n`,
    importFile: async (_c, path) => `inputs/${path.split(/[\\/]/).pop()}`,
    saveUpload: async (_c, name) => `inputs/${name}`,
    checkComfyui: async (url) => ({ url: url || "http://127.0.0.1:8188", ok: false, detail: "浏览器预览模式无法检测" }),
    sendMessage: async ({ characterId, conversationId, text }) => {
      let conv = convs.find((c) => c.id === conversationId);
      if (!conv) {
        conv = { id: crypto.randomUUID(), characterId, title: text.slice(0, 24), provider: "claude", createdAt: now(), updatedAt: now(), messageCount: 0 };
        convs.unshift(conv);
      }
      const userMessage = add(conv.id, "user", text);
      const runId = crypto.randomUUID();
      const c = conv;
      const base = { runId, characterId, conversationId: c.id };
      // mock: messages that sound like work use a tool, which flips her into the working pose
      const work = /整理|笔记|写|保存|文件|歌|曲|save|write/i.test(text);
      setTimeout(() => statusCbs.forEach((f) => f({ ...base, status: "running", worked: false, ok: true })), 10);
      if (work) setTimeout(() => statusCbs.forEach((f) => f({ ...base, status: "working", worked: true, ok: true })), 400);
      const song = characterId === "melody";
      const report = /报告|md/i.test(text);
      const reply = report ? "写好了，结论是可以等回调再买，细节都在这里 `outputs/AAPL-分析报告.md`" : work && song ? "写好啦！戴上耳机听听～ `outputs/雨天的猫.mp3`" : work ? "好的，这个任务交给我吧！我已经整理好了笔记，保存在 `outputs/读书笔记.md`。" : "嗯嗯，我在听哦～这是浏览器预览模式，真正的回复需要在桌面程序里运行。";
      let i = 0;
      const tick = setInterval(() => {
        if (i < reply.length) {
          eventCbs.forEach((f) => f({ ...base, event: { kind: "delta", text: reply.slice(i, i + 3) } }));
          i += 3;
          return;
        }
        clearInterval(tick);
        if (work) {
          const t = add(c.id, "tool", "outputs/读书笔记.md", { name: "Write", ok: true });
          eventCbs.forEach((f) => f({ ...base, event: { kind: "tool", name: "Write", summary: t.content }, message: t }));
        }
        const m = add(c.id, "assistant", reply);
        eventCbs.forEach((f) => f({ ...base, event: { kind: "message", text: reply }, message: m }));
        const d = add(c.id, "system", "done", { durationMs: 2400, costUsd: 0.01 });
        eventCbs.forEach((f) => f({ ...base, event: { kind: "done", ok: true, durationMs: 2400, costUsd: 0.01 }, message: d }));
        statusCbs.forEach((f) => f({ ...base, status: "finished", worked: work, ok: true }));
      }, work ? 120 : 40);
      return { conversation: c, userMessage, runId };
    },
    onAgentEvent: async (cb) => {
      eventCbs.push(cb);
      return () => eventCbs.splice(eventCbs.indexOf(cb), 1);
    },
    onAgentStatus: async (cb) => {
      statusCbs.push(cb);
      return () => statusCbs.splice(statusCbs.indexOf(cb), 1);
    },
  };
}

let apiPromise: Promise<Api> | null = null;
export function getApi(): Promise<Api> {
  return (apiPromise ||= isTauri ? tauriApi() : mockApi());
}
