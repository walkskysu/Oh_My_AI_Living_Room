import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useStore } from "../store";
import { renderMarkdown } from "./Markdown";
import type { FileRef } from "./FileCards";

export const READABLE = /\.(md|markdown|txt)$/i;

interface Heading {
  id: string;
  text: string;
  level: number;
}

function baseName(p: string) {
  return p.split(/[\\/]/).filter(Boolean).pop() ?? p;
}

/** Resolve a link/image in a document relative to the document's own folder. */
function resolveRelative(docPath: string, href: string): string {
  let rel = href.split("#")[0].split("?")[0];
  try {
    rel = decodeURI(rel);
  } catch {
    /* keep as is */
  }
  const sep = docPath.includes("\\") && !docPath.includes("/") ? "\\" : "/";
  const parts = docPath.split(/[\\/]/);
  parts.pop();
  for (const seg of rel.split(/[\\/]/)) {
    if (seg === "" || seg === ".") continue;
    if (seg === "..") parts.pop();
    else parts.push(seg);
  }
  return parts.join(sep);
}

const EXTERNAL = /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i;
const IMAGE = /\.(png|jpe?g|webp|gif|bmp)$/i;

/** Strip a leading YAML front-matter block so it doesn't render as a stray table/rule. */
function stripFrontMatter(text: string) {
  return text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, "");
}

/**
 * Full-window reader for a Markdown / text file she produced: rendered document,
 * table of contents for longer files, inline workspace images, and links to
 * other documents opening in the same reader.
 */
export function DocViewer({
  file,
  characterId,
  theme,
  onClose,
}: {
  file: FileRef;
  characterId: string;
  theme: { color?: string; soft?: string };
  onClose: () => void;
}) {
  const { api } = useStore();
  const [history, setHistory] = useState<FileRef[]>([file]);
  const current = history[history.length - 1];
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toc, setToc] = useState<Heading[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const article = useRef<HTMLElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const isMd = !/\.txt$/i.test(current.name);

  useEffect(() => {
    if (!api) return;
    let alive = true;
    setText(null);
    setError(null);
    api
      .readText(characterId, current.path)
      .then((t) => alive && setText(t))
      .catch((e) => alive && setError(String(e)));
    return () => {
      alive = false;
    };
  }, [api, characterId, current.path]);

  const html = useMemo(() => (text != null && isMd ? renderMarkdown(stripFrontMatter(text)) : ""), [text, isMd]);

  // After rendering: number the headings for the outline, load workspace images.
  useLayoutEffect(() => {
    const root = article.current;
    scroller.current?.scrollTo({ top: 0 });
    if (!root || !isMd) {
      setToc([]);
      return;
    }
    const heads = [...root.querySelectorAll<HTMLElement>("h1, h2, h3")].map((h, i) => {
      h.id = `doc-h-${i}`;
      return { id: h.id, text: h.textContent?.trim() ?? "", level: Number(h.tagName[1]) };
    });
    setToc(heads.length >= 3 ? heads : []);
    setActiveId(heads[0]?.id ?? null);
    let alive = true;
    for (const img of root.querySelectorAll("img")) {
      // keep the original in data-src: effects can run twice (StrictMode) on the same DOM
      const src = img.dataset.src ?? img.getAttribute("src") ?? "";
      if (!src || EXTERNAL.test(src) || !IMAGE.test(src.split(/[?#]/)[0])) continue;
      img.dataset.src = src;
      img.removeAttribute("src");
      img.classList.add("loading");
      api
        ?.readImage(characterId, resolveRelative(current.path, src))
        .then((u) => {
          if (!alive) return;
          img.src = u;
          img.classList.remove("loading");
        })
        .catch(() => alive && img.classList.replace("loading", "missing"));
    }
    return () => {
      alive = false;
    };
  }, [html, isMd, api, characterId, current.path]);

  // Highlight the section being read.
  useEffect(() => {
    const box = scroller.current;
    if (!box || toc.length === 0) return;
    const onScroll = () => {
      const r = box.getBoundingClientRect();
      // at the very bottom the last headings can't reach the top: count every one on screen
      const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 2;
      const line = atEnd ? r.bottom - 40 : r.top + 24;
      let id = toc[0].id;
      for (const h of toc) {
        const el = document.getElementById(h.id);
        if (el && el.getBoundingClientRect().top <= line) id = h.id;
      }
      setActiveId(id);
    };
    box.addEventListener("scroll", onScroll, { passive: true });
    return () => box.removeEventListener("scroll", onScroll);
  }, [toc]);

  // Escape closes the reader (and only the reader, not the chat panel behind it).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      onClose();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [onClose]);

  const openExternally = async (path = current.path) => {
    try {
      await api?.openFile(characterId, path);
    } catch (e) {
      setError(String(e));
    }
  };

  const onArticleClick = (e: React.MouseEvent) => {
    const a = (e.target as HTMLElement).closest("a");
    if (!a) return;
    const href = a.getAttribute("href") ?? "";
    if (EXTERNAL.test(href)) return; // web links: the app-wide handler opens the browser
    e.preventDefault();
    e.stopPropagation();
    if (href.startsWith("#")) {
      let id = href.slice(1);
      try {
        id = decodeURIComponent(id);
      } catch {
        /* keep */
      }
      const target =
        article.current?.querySelector(`[id="${CSS.escape(id)}"]`) ??
        [...(article.current?.querySelectorAll("h1, h2, h3, h4") ?? [])].find((h) => h.textContent?.trim() === id);
      target?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    const path = resolveRelative(current.path, href);
    if (READABLE.test(path)) setHistory((h) => [...h, { path, name: baseName(path) }]);
    else openExternally(path);
  };

  const copy = async () => {
    if (text == null) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch (e) {
      setError(`复制失败：${e}`);
    }
  };

  const dot = current.name.lastIndexOf(".");
  return createPortal(
    <div
      className="doc-backdrop"
      style={{ ["--theme" as any]: theme.color, ["--soft" as any]: theme.soft }}
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="doc-window" role="dialog" aria-modal="true" aria-label={current.name}>
        <header className="doc-head">
          {history.length > 1 && (
            <button className="icon-btn" title="返回上一篇" onClick={() => setHistory((h) => h.slice(0, -1))}>
              ←
            </button>
          )}
          <span className="doc-icon">{isMd ? "📝" : "📄"}</span>
          <span className="doc-title" title={current.path}>
            {dot > 0 ? current.name.slice(0, dot) : current.name}
            <small>{current.name.slice(dot + 1).toUpperCase()}</small>
          </span>
          <div className="doc-actions">
            <button className="doc-btn" onClick={copy} disabled={text == null}>
              {copied ? "已复制 ✓" : "复制全文"}
            </button>
            <button className="doc-btn" onClick={() => openExternally()}>
              用系统软件打开
            </button>
            <button className="icon-btn" title="关闭 (Esc)" onClick={onClose}>
              ✕
            </button>
          </div>
        </header>
        <div className="doc-body">
          {toc.length > 0 && (
            <nav className="doc-toc" aria-label="目录">
              <div className="doc-toc-title">目录</div>
              {toc.map((h) => (
                <button
                  key={h.id}
                  className={`lv${h.level} ${activeId === h.id ? "on" : ""}`}
                  onClick={() => document.getElementById(h.id)?.scrollIntoView({ behavior: "smooth", block: "start" })}
                >
                  {h.text}
                </button>
              ))}
            </nav>
          )}
          <div className="doc-scroll" ref={scroller}>
            {error ? (
              <div className="doc-status error">{error}</div>
            ) : text == null ? (
              <div className="doc-status">正在打开…</div>
            ) : isMd ? (
              <article className="md doc-md" ref={article} onClick={onArticleClick} dangerouslySetInnerHTML={{ __html: html }} />
            ) : (
              <pre className="doc-plain">{text}</pre>
            )}
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
