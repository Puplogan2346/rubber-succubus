import { m } from "framer-motion";
import Navigation from "./Navigation";

export interface MailtoDraft {
  to: string;
  subject: string;
  body: string;
  mailtoHref: string;
  copyText: string;
}

export interface ClipboardEnv {
  clipboard?: { writeText?: (text: string) => Promise<void> };
  doc?: {
    body?: { appendChild: (node: unknown) => unknown } | null;
    createElement?: (tag: string) => {
      value: string;
      style: Record<string, string>;
      setAttribute: (name: string, value: string) => void;
      focus: () => void;
      select: () => void;
      setSelectionRange?: (start: number, end: number) => void;
      remove?: () => void;
      parentNode?: { removeChild: (node: unknown) => unknown } | null;
    };
    execCommand?: (command: string) => boolean;
  };
}

/**
 * Safari 14-safe instant scroll-to-top for wizard step transitions.
 * Matches ScrollToTop's fallback when ScrollBehavior "instant" throws.
 */
export function scrollStepToTop(
  win: Pick<Window, "scrollTo"> | undefined = typeof window !== "undefined" ? window : undefined
): void {
  if (!win) return;
  try {
    win.scrollTo({ top: 0, left: 0, behavior: "instant" });
  } catch {
    win.scrollTo(0, 0);
  }
}

/**
 * Copies text using navigator.clipboard.writeText, falling back to an offscreen
 * read-only textarea + document.execCommand("copy") with iOS Safari
 * setSelectionRange and 16px font-size to prevent viewport zoom/jump.
 * Returns false if both fail so callers can reveal a selectable manual fallback.
 */
export async function copyTextToClipboard(
  text: string,
  env: ClipboardEnv = {}
): Promise<boolean> {
  const clipboard =
    "clipboard" in env
      ? env.clipboard
      : typeof navigator !== "undefined"
        ? navigator.clipboard
        : undefined;

  if (clipboard && typeof clipboard.writeText === "function") {
    try {
      await clipboard.writeText(text);
      return true;
    } catch {
      // Permission denied, non-HTTPS, or Safari gesture timeout — try legacy fallback.
    }
  }

  const doc =
    "doc" in env
      ? env.doc
      : typeof document !== "undefined"
        ? (document as unknown as ClipboardEnv["doc"])
        : undefined;

  if (!doc?.body || typeof doc.createElement !== "function" || typeof doc.execCommand !== "function") {
    return false;
  }

  const textarea = doc.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.top = "0";
  textarea.style.left = "0";
  textarea.style.width = "1px";
  textarea.style.height = "1px";
  textarea.style.padding = "0";
  textarea.style.border = "0";
  textarea.style.opacity = "0";
  textarea.style.fontSize = "16px";
  textarea.style.pointerEvents = "none";
  doc.body.appendChild(textarea);

  try {
    textarea.focus();
    textarea.select();
    if (typeof textarea.setSelectionRange === "function") {
      textarea.setSelectionRange(0, text.length);
    }
    return Boolean(doc.execCommand("copy"));
  } catch {
    return false;
  } finally {
    if (typeof textarea.remove === "function") {
      textarea.remove();
    } else if (textarea.parentNode) {
      textarea.parentNode.removeChild(textarea);
    }
  }
}

interface PageWrapperProps {
  children: React.ReactNode;
  showNav?: boolean;
}

export default function PageWrapper({ children, showNav = true }: PageWrapperProps) {
  return (
    <div className="min-h-screen flex flex-col bg-black text-cream">
      {showNav && <Navigation />}
      <m.main
        id="main-content"
        tabIndex={-1}
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: "easeOut" }}
        className="flex-1 flex flex-col focus:outline-none"
      >
        {children}
      </m.main>
    </div>
  );
}
