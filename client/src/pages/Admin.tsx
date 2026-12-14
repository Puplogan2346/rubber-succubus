import { useEffect, useRef, useState } from "react";
import { Capacitor } from "@capacitor/core";
import { Check, ChevronDown, LogOut, Plus, RefreshCw, Trash2 } from "lucide-react";
import PageWrapper from "@/components/PageWrapper";
import { Button } from "@/components/ui/button";
import {
  GitHubError,
  REPO,
  clearToken,
  fetchContent,
  getToken,
  isValidGitHubToken,
  saveContent,
  setToken,
} from "@/lib/githubContent";
import {
  generateUniqueFaqId,
  validateSiteContent,
  type SiteContent,
} from "@/config/contentSchema";
import { notifyError, notifySuccess } from "@/lib/haptics";
import { usePageMeta } from "@/hooks/usePageMeta";
import NotFound from "./NotFound";

/** Seconds we tell the owner a deploy roughly takes (Netlify/Pages build). */
const DEPLOY_SECONDS = 90;

const NETWORK_TYPE_ERROR_RE =
  /failed to fetch|load failed|networkerror|fetch failed|internet connection|network request failed/i;

function errMessage(e: unknown): string {
  if (e instanceof GitHubError) {
    return e.message || `GitHub API request failed (HTTP ${e.status}).`;
  }
  if (e instanceof TypeError) {
    if (!e.message || NETWORK_TYPE_ERROR_RE.test(e.message)) {
      return "Couldn't reach GitHub — check your internet connection.";
    }
    return e.message;
  }
  if (e instanceof Error) {
    return e.message || "An unexpected error occurred.";
  }
  return String(e) || "An unexpected error occurred.";
}

/** iOS 14-compatible deep clone (avoids structuredClone, added in Safari 15.4). */
function cloneContent(c: SiteContent): SiteContent {
  return JSON.parse(JSON.stringify(c)) as SiteContent;
}

function parseTickerWords(raw: string): string[] {
  return raw
    .split(",")
    .map((w) => w.trim())
    .filter(Boolean);
}

function formatTickerWords(words: unknown): string {
  return Array.isArray(words)
    ? words.filter((w): w is string => typeof w === "string").join(", ")
    : "";
}

const inputBaseCls =
  "w-full bg-black/40 border border-red-900/30 rounded-sm px-3 py-2.5 text-cream placeholder:text-cream/40 focus:outline-none focus:border-red-700/60";
const inputCls = `${inputBaseCls} text-base sm:text-sm`;
const jsonInputCls = `${inputBaseCls} font-mono text-base sm:text-xs leading-relaxed`;
const labelCls = "block text-[11px] uppercase tracking-wider text-cream/60 mb-1";

function Field({
  label,
  value,
  onChange,
  onBlur,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  onBlur?: () => void;
  placeholder?: string;
}) {
  return (
    <label className="block">
      <span className={labelCls}>{label}</span>
      <input
        type="text"
        className={inputCls}
        value={value}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        onBlur={onBlur}
      />
    </label>
  );
}

function Area({
  label,
  value,
  onChange,
  rows = 3,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  rows?: number;
}) {
  return (
    <label className="block">
      <span className={labelCls}>{label}</span>
      <textarea
        className={inputCls}
        rows={rows}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </label>
  );
}

function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={checked}
      data-haptic="selection"
      onClick={() => onChange(!checked)}
      className={`inline-flex min-h-11 items-center gap-2 text-xs uppercase tracking-wider px-4 py-2 rounded-full border transition-colors ${
        checked
          ? "border-red-700 bg-red-900/30 text-red-300"
          : "border-cream/20 text-cream/60"
      }`}
    >
      <span
        aria-hidden="true"
        className={`w-2 h-2 rounded-full ${checked ? "bg-red-400" : "bg-cream/30"}`}
      />
      {label}
    </button>
  );
}

/** Collapsible editor section, collapsed by default to keep the page scannable. */
function Section({ title, children }: { title: string; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border border-red-900/25 rounded-sm bg-black/30">
      <button
        type="button"
        aria-expanded={open}
        data-haptic="selection"
        onClick={() => setOpen((o) => !o)}
        className="w-full min-h-11 flex items-center justify-between px-4 py-3 text-left"
      >
        <span className="text-sm uppercase tracking-widest text-red-400">{title}</span>
        <ChevronDown
          aria-hidden="true"
          className={`w-4 h-4 text-cream/55 transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>
      {open && <div className="px-4 pb-4 space-y-4">{children}</div>}
    </div>
  );
}

/**
 * Thin gate wrapper: public web visitors to /admin immediately render NotFound
 * without mounting AdminEditor, running token effects, or leaking "Admin" in
 * document.title.
 */
export default function Admin() {
  const allowed = Capacitor.isNativePlatform() || import.meta.env.DEV;
  if (!allowed) return <NotFound />;
  return <AdminEditor />;
}

function AdminEditor() {
  usePageMeta({ title: "Admin", noindex: true });

  const [token, setTokenState] = useState<string | null>(null);
  const [tokenLoaded, setTokenLoaded] = useState(false);
  const [tokenInput, setTokenInput] = useState("");

  const [content, setContent] = useState<SiteContent | null>(null);
  const [sha, setSha] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [deployCountdown, setDeployCountdown] = useState<number | null>(null);

  const [tab, setTab] = useState<"content" | "json">("content");
  const [tickerDraft, setTickerDraft] = useState("");
  const [jsonDraft, setJsonDraft] = useState("");

  const mountedRef = useRef(true);
  const loadSeqRef = useRef(0);
  const savingRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      loadSeqRef.current += 1;
    };
  }, []);

  const loadContent = (activeToken: string) => {
    const seq = ++loadSeqRef.current;
    setLoading(true);
    setError("");
    setDeployCountdown(null);
    fetchContent(activeToken)
      .then(({ content: loaded, sha: loadedSha }) => {
        if (!mountedRef.current || loadSeqRef.current !== seq) return;
        const check = validateSiteContent(loaded);
        setSha(loadedSha);
        if (check.ok) {
          setContent(check.data);
          setTickerDraft(formatTickerWords(check.data.tickerWords));
          setJsonDraft(JSON.stringify(check.data, null, 2));
        } else {
          setContent(null);
          setTickerDraft("");
          setJsonDraft(JSON.stringify(loaded, null, 2));
          setTab("json");
          notifyError();
          setError(
            `Remote site-content.json failed schema validation — repair it in Raw JSON and save: ${check.errors.join(" • ")}`
          );
        }
      })
      .catch((e) => {
        if (!mountedRef.current || loadSeqRef.current !== seq) return;
        setError(errMessage(e));
      })
      .finally(() => {
        if (!mountedRef.current || loadSeqRef.current !== seq) return;
        setLoading(false);
      });
  };

  useEffect(() => {
    let cancelled = false;
    getToken()
      .then((t) => {
        if (!cancelled) setTokenState(t);
      })
      .catch((e) => {
        if (!cancelled) setError(`Couldn't read saved token: ${errMessage(e)}`);
      })
      .finally(() => {
        if (!cancelled) setTokenLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!token) return;
    loadContent(token);
    return () => {
      loadSeqRef.current += 1;
    };
  }, [token]);

  useEffect(() => {
    if (deployCountdown === null || deployCountdown <= 0) return;
    const id = setTimeout(() => setDeployCountdown(deployCountdown - 1), 1000);
    return () => clearTimeout(id);
  }, [deployCountdown]);

  const patch = (fn: (c: SiteContent) => SiteContent) => {
    setDeployCountdown(null);
    setContent((c) => (c ? fn(cloneContent(c)) : c));
  };

  const handleSaveToken = async () => {
    const t = tokenInput.trim();
    if (!t) return;
    if (!isValidGitHubToken(t)) {
      notifyError();
      setError(
        "Invalid GitHub token format — paste a plain ASCII personal access token without spaces, line breaks, or special characters."
      );
      return;
    }
    try {
      await setToken(t);
      if (!mountedRef.current) return;
      setError("");
      setTokenState(t);
      setTokenInput("");
    } catch (e) {
      if (!mountedRef.current) return;
      notifyError();
      setError(errMessage(e));
    }
  };

  const handleSignOut = async () => {
    if (savingRef.current) return;
    try {
      await clearToken();
      if (!mountedRef.current) return;
      loadSeqRef.current += 1;
      setLoading(false);
      setTokenState(null);
      setContent(null);
      setSha("");
      setDeployCountdown(null);
      setError("");
      setTickerDraft("");
      setJsonDraft("");
      setTab("content");
    } catch (e) {
      if (!mountedRef.current) return;
      notifyError();
      setError(errMessage(e));
    }
  };

  const handleReloadContent = () => {
    if (!token || savingRef.current) return;
    loadContent(token);
  };

  const handleTabSwitch = (next: "content" | "json") => {
    if (savingRef.current || next === tab) return;

    if (next === "json") {
      if (!content) return;
      const synced = cloneContent(content);
      synced.tickerWords = parseTickerWords(tickerDraft);
      setContent(synced);
      setTickerDraft(synced.tickerWords.join(", "));
      setJsonDraft(JSON.stringify(synced, null, 2));
      setError("");
      setTab("json");
      return;
    }

    let parsed: unknown;
    try {
      parsed = JSON.parse(jsonDraft);
    } catch (e) {
      notifyError();
      setError(`Invalid JSON: ${e instanceof Error ? e.message : String(e)}`);
      return;
    }
    const check = validateSiteContent(parsed);
    if (!check.ok) {
      notifyError();
      setError(`Fix content issues before switching tabs: ${check.errors.join(" • ")}`);
      return;
    }
    setError("");
    setContent(check.data);
    setTickerDraft(formatTickerWords(check.data.tickerWords));
    setTab("content");
  };

  const handleSave = async () => {
    if (!token || savingRef.current) return;
    if (tab === "content" && !content) return;
    if (tab === "json" && !sha) return;
    savingRef.current = true;

    const saveSeq = loadSeqRef.current;
    let startedNetworkSave = false;
    try {
      let candidate: unknown;
      if (tab === "json") {
        try {
          candidate = JSON.parse(jsonDraft);
        } catch (e) {
          notifyError();
          setError(`Invalid JSON: ${e instanceof Error ? e.message : String(e)}`);
          return;
        }
      } else {
        if (!content) return;
        const copy = cloneContent(content);
        copy.tickerWords = parseTickerWords(tickerDraft);
        candidate = copy;
      }

      const validation = validateSiteContent(candidate);
      if (!validation.ok) {
        notifyError();
        setError(`Cannot save — ${validation.errors.join(" • ")}`);
        return;
      }

      const toSave = cloneContent(validation.data);
      toSave.services = toSave.services.map((svc) => {
        const next = {
          ...svc,
          includes: svc.includes.map((line) => line.trim()).filter(Boolean),
        };
        if (next.audience !== undefined) {
          const trimmedAudience = next.audience.trim();
          if (trimmedAudience) next.audience = trimmedAudience;
          else delete next.audience;
        }
        return next;
      });
      if (toSave.commissions.note !== undefined) {
        const trimmedNote = toSave.commissions.note.trim();
        if (trimmedNote) toSave.commissions.note = trimmedNote;
        else delete toSave.commissions.note;
      }

      startedNetworkSave = true;
      setSaving(true);
      setError("");
      const { sha: newSha } = await saveContent(token, toSave, sha);
      if (!mountedRef.current || loadSeqRef.current !== saveSeq) return;
      setSha(newSha);
      setContent(toSave);
      setTickerDraft(formatTickerWords(toSave.tickerWords));
      setJsonDraft(JSON.stringify(toSave, null, 2));
      notifySuccess();
      setDeployCountdown(DEPLOY_SECONDS);
    } catch (e) {
      if (!mountedRef.current || loadSeqRef.current !== saveSeq) return;
      notifyError();
      if (e instanceof GitHubError && e.status === 409) {
        setError("Content changed elsewhere since you loaded it. Tap Reload, then redo your edit.");
      } else {
        setError(errMessage(e));
      }
    } finally {
      savingRef.current = false;
      if (startedNetworkSave && mountedRef.current) {
        setSaving(false);
      }
    }
  };

  return (
    <>
      <PageWrapper>
        <div className="pb-28 px-6">
          <div className="max-w-2xl mx-auto">
          <div className="flex items-center justify-between mt-6 mb-2">
            <h1 className="text-3xl font-serif italic text-cream">Site Admin</h1>
            {token && (
              <button
                type="button"
                onClick={handleSignOut}
                disabled={saving}
                className="inline-flex min-h-11 items-center gap-1.5 px-2 text-xs uppercase tracking-wider text-cream/60 hover:text-cream transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <LogOut aria-hidden="true" className="w-3.5 h-3.5" /> Sign out
              </button>
            )}
          </div>
          <p className="text-sm text-cream/60 mb-8">
            Edits commit to{" "}
            <span className="text-cream/80">
              {REPO.owner}/{REPO.name}
            </span>{" "}
            and go live on the website automatically (~1–2 min).
          </p>

          {error && (
            <div
              role="alert"
              className="mb-6 border border-red-700/50 bg-red-950/40 rounded-sm px-4 py-3 text-sm text-red-300"
            >
              {error}
            </div>
          )}

          {/* ── Token setup ── */}
          {tokenLoaded && !token && (
            <div className="border border-red-900/25 rounded-sm bg-black/30 p-5 space-y-4">
              <h2 className="text-sm uppercase tracking-widest text-red-400">
                Connect GitHub
              </h2>
              <p className="text-sm text-cream/65 leading-relaxed">
                Paste a fine-grained personal access token with{" "}
                <span className="text-cream/85">Contents: Read &amp; Write</span> access to
                only this repository. It's stored on this device and never leaves it except
                to talk to GitHub. Setup steps are in IPHONE_APP.md.
              </p>
              <input
                type="password"
                aria-label="GitHub personal access token"
                className={inputCls}
                placeholder="github_pat_…"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                autoCapitalize="none"
                autoCorrect="off"
              />
              <Button
                type="button"
                onClick={handleSaveToken}
                disabled={!tokenInput.trim()}
                className="h-auto min-h-11 py-2.5 bg-red-700 hover:bg-red-600 text-white uppercase tracking-wider"
              >
                Save token
              </Button>
            </div>
          )}

          {loading && <p className="text-sm text-cream/60">Loading content…</p>}

          {token && !content && !sha && !loading && error && (
            <div className="mb-6">
              <Button
                type="button"
                onClick={handleReloadContent}
                className="h-auto min-h-11 py-2.5 bg-red-700 hover:bg-red-600 text-white uppercase tracking-wider inline-flex items-center gap-2"
              >
                <RefreshCw aria-hidden="true" className="w-3.5 h-3.5" />
                Retry
              </Button>
            </div>
          )}

          {/* ── Editor ── */}
          {token && (content || sha) && !loading && (
            <>
              {/* Tabs */}
              <div role="tablist" aria-label="Editor mode" className="flex gap-2 mb-4">
                {(["content", "json"] as const).map((t) => (
                  <button
                    key={t}
                    type="button"
                    role="tab"
                    aria-selected={tab === t}
                    disabled={saving}
                    data-haptic="selection"
                    onClick={() => handleTabSwitch(t)}
                    className={`min-h-11 px-4 py-2 text-xs uppercase tracking-wider rounded-full border transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${
                      tab === t
                        ? "border-red-700 bg-red-900/30 text-red-300"
                        : "border-cream/20 text-cream/60 hover:text-cream"
                    }`}
                  >
                    {t === "content" ? "Content" : "Raw JSON"}
                  </button>
                ))}
              </div>

              <fieldset disabled={saving} className="min-w-0 border-0 p-0 m-0">
              {tab === "json" || !content ? (
                <div className="space-y-2">
                  <p className="text-xs text-cream/60">
                    Everything, including integrations (Formspree, newsletter, payment links,
                    calendar, GA4, and optional Plausible Analytics via plausibleDomain). Must stay
                    valid JSON.
                  </p>
                  <textarea
                    aria-label="Raw site content JSON"
                    className={jsonInputCls}
                    rows={24}
                    value={jsonDraft}
                    onChange={(e) => {
                      setDeployCountdown(null);
                      setJsonDraft(e.target.value);
                    }}
                    spellCheck={false}
                    autoCapitalize="none"
                    autoCorrect="off"
                  />
                </div>
              ) : (
                <div className="space-y-3">
                  {/* Commissions */}
                  <Section title="Commissions status">
                    <div className="flex flex-wrap gap-2 pt-2">
                      {(["open", "waitlist", "closed"] as const).map((s) => (
                        <button
                          key={s}
                          type="button"
                          aria-pressed={content.commissions.status === s}
                          data-haptic="selection"
                          onClick={() =>
                            patch((c) => {
                              c.commissions.status = s;
                              return c;
                            })
                          }
                          className={`min-h-11 px-4 py-2 text-xs uppercase tracking-wider rounded-full border transition-colors ${
                            content.commissions.status === s
                              ? "border-red-700 bg-red-900/30 text-red-300"
                              : "border-cream/20 text-cream/60 hover:text-cream"
                          }`}
                        >
                          {content.commissions.status === s && (
                            <Check aria-hidden="true" className="w-3 h-3 inline mr-1 -mt-0.5" />
                          )}
                          {s}
                        </button>
                      ))}
                    </div>
                    <Field
                      label="Status note (optional — shown on Services when waitlist/closed)"
                      placeholder="e.g. Booking again in June"
                      value={content.commissions.note ?? ""}
                      onChange={(v) =>
                        patch((c) => {
                          if (v) c.commissions.note = v;
                          else delete c.commissions.note;
                          return c;
                        })
                      }
                    />
                  </Section>

                  {/* Announcement */}
                  <Section title="Announcement banner">
                    <Area
                      label="Message (empty hides the banner)"
                      rows={2}
                      value={content.announcement.message}
                      onChange={(v) =>
                        patch((c) => {
                          c.announcement.message = v;
                          return c;
                        })
                      }
                    />
                    <Field
                      label="Countdown date (ISO, optional)"
                      placeholder="2026-08-01T20:00:00Z"
                      value={content.announcement.targetDate ?? ""}
                      onChange={(v) =>
                        patch((c) => {
                          if (v) c.announcement.targetDate = v;
                          else delete c.announcement.targetDate;
                          return c;
                        })
                      }
                    />
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <Field
                        label="Link text (optional)"
                        value={content.announcement.linkText ?? ""}
                        onChange={(v) =>
                          patch((c) => {
                            if (v) c.announcement.linkText = v;
                            else delete c.announcement.linkText;
                            return c;
                          })
                        }
                      />
                      <Field
                        label="Link URL or route"
                        value={content.announcement.linkHref ?? ""}
                        onChange={(v) =>
                          patch((c) => {
                            if (v) c.announcement.linkHref = v;
                            else delete c.announcement.linkHref;
                            return c;
                          })
                        }
                      />
                    </div>
                  </Section>

                  {/* Brand */}
                  <Section title="Brand">
                    <Area
                      label="Tagline"
                      rows={2}
                      value={content.brand.tagline}
                      onChange={(v) =>
                        patch((c) => {
                          c.brand.tagline = v;
                          return c;
                        })
                      }
                    />
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <Field
                        label="Location"
                        value={content.brand.location}
                        onChange={(v) =>
                          patch((c) => {
                            c.brand.location = v;
                            return c;
                          })
                        }
                      />
                      <Field
                        label="Response time note"
                        value={content.brand.responseTime}
                        onChange={(v) =>
                          patch((c) => {
                            c.brand.responseTime = v;
                            return c;
                          })
                        }
                      />
                    </div>
                    <Field
                      label="Ticker words (comma-separated)"
                      value={tickerDraft}
                      onChange={(v) => {
                        setTickerDraft(v);
                        setDeployCountdown(null);
                      }}
                      onBlur={() => {
                        const words = parseTickerWords(tickerDraft);
                        setTickerDraft(words.join(", "));
                        patch((c) => {
                          c.tickerWords = words;
                          return c;
                        });
                      }}
                    />
                  </Section>

                  {/* Services */}
                  <Section title="Services & pricing">
                    {content.services.map((svc, i) => (
                      <div
                        key={svc.id}
                        className="border border-red-900/20 rounded-sm p-3 space-y-3"
                      >
                        <p className="text-xs text-cream/60 uppercase tracking-wider">
                          {svc.emoji} {svc.id}
                        </p>
                        <Field
                          label="Title"
                          value={svc.title}
                          onChange={(v) =>
                            patch((c) => {
                              c.services[i].title = v;
                              return c;
                            })
                          }
                        />
                        <Field
                          label="Audience label (optional — e.g. For Fans & Collectors)"
                          placeholder="For Fans & Creators"
                          value={svc.audience ?? ""}
                          onChange={(v) =>
                            patch((c) => {
                              if (v) c.services[i].audience = v;
                              else delete c.services[i].audience;
                              return c;
                            })
                          }
                        />
                        <Area
                          label="Description"
                          value={svc.description}
                          onChange={(v) =>
                            patch((c) => {
                              c.services[i].description = v;
                              return c;
                            })
                          }
                        />
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <Field
                            label="Price (services page)"
                            value={svc.price}
                            onChange={(v) =>
                              patch((c) => {
                                c.services[i].price = v;
                                return c;
                              })
                            }
                          />
                          <Field
                            label="Price (checkout)"
                            value={svc.checkoutPrice}
                            onChange={(v) =>
                              patch((c) => {
                                c.services[i].checkoutPrice = v;
                                return c;
                              })
                            }
                          />
                        </div>
                        <Area
                          label="Includes (one per line)"
                          rows={4}
                          value={svc.includes.join("\n")}
                          onChange={(v) =>
                            patch((c) => {
                              c.services[i].includes = v.split("\n");
                              return c;
                            })
                          }
                        />
                      </div>
                    ))}
                  </Section>

                  {/* FAQ */}
                  <Section title="FAQ">
                    {content.faqItems.map((item, i) => (
                      <div
                        key={item.id || i}
                        className="border border-red-900/20 rounded-sm p-3 space-y-3"
                      >
                        <Field
                          label={`Question ${i + 1}`}
                          value={item.question}
                          onChange={(v) =>
                            patch((c) => {
                              c.faqItems[i].question = v;
                              return c;
                            })
                          }
                        />
                        <Area
                          label="Answer"
                          value={item.answer}
                          onChange={(v) =>
                            patch((c) => {
                              c.faqItems[i].answer = v;
                              return c;
                            })
                          }
                        />
                        <button
                          type="button"
                          data-haptic="medium"
                          onClick={() =>
                            patch((c) => {
                              c.faqItems.splice(i, 1);
                              return c;
                            })
                          }
                          className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs text-cream/60 hover:text-red-400 transition-colors"
                        >
                          <Trash2 aria-hidden="true" className="w-3.5 h-3.5" /> Remove
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        patch((c) => {
                          c.faqItems.push({
                            id: generateUniqueFaqId(c.faqItems.map((item) => item.id)),
                            question: "",
                            answer: "",
                          });
                          return c;
                        })
                      }
                      className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs uppercase tracking-wider text-red-400 hover:text-red-300 transition-colors"
                    >
                      <Plus aria-hidden="true" className="w-3.5 h-3.5" /> Add question
                    </button>
                  </Section>

                  {/* Events */}
                  <Section title="Events">
                    {content.upcomingEvents.map((ev, i) => (
                      <div
                        key={i}
                        className="border border-red-900/20 rounded-sm p-3 space-y-3"
                      >
                        <Field
                          label="Title"
                          value={ev.title}
                          onChange={(v) =>
                            patch((c) => {
                              c.upcomingEvents[i].title = v;
                              return c;
                            })
                          }
                        />
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <Field
                            label="Date"
                            value={ev.date}
                            onChange={(v) =>
                              patch((c) => {
                                c.upcomingEvents[i].date = v;
                                return c;
                              })
                            }
                          />
                          <Field
                            label="Time"
                            value={ev.time}
                            onChange={(v) =>
                              patch((c) => {
                                c.upcomingEvents[i].time = v;
                                return c;
                              })
                            }
                          />
                        </div>
                        <Field
                          label="Location"
                          value={ev.location}
                          onChange={(v) =>
                            patch((c) => {
                              c.upcomingEvents[i].location = v;
                              return c;
                            })
                          }
                        />
                        <Area
                          label="Description"
                          rows={2}
                          value={ev.description}
                          onChange={(v) =>
                            patch((c) => {
                              c.upcomingEvents[i].description = v;
                              return c;
                            })
                          }
                        />
                        <Field
                          label="Link"
                          value={ev.link}
                          onChange={(v) =>
                            patch((c) => {
                              c.upcomingEvents[i].link = v;
                              return c;
                            })
                          }
                        />
                        <div className="flex items-center justify-between gap-2">
                          <Toggle
                            label={ev.live ? "Live" : "Hidden / TBD"}
                            checked={ev.live}
                            onChange={(v) =>
                              patch((c) => {
                                c.upcomingEvents[i].live = v;
                                return c;
                              })
                            }
                          />
                          <button
                            type="button"
                            data-haptic="medium"
                            onClick={() =>
                              patch((c) => {
                                c.upcomingEvents.splice(i, 1);
                                return c;
                              })
                            }
                            className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs text-cream/60 hover:text-red-400 transition-colors"
                          >
                            <Trash2 aria-hidden="true" className="w-3.5 h-3.5" /> Remove
                          </button>
                        </div>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        patch((c) => {
                          c.upcomingEvents.push({
                            title: "",
                            date: "",
                            time: "",
                            location: "",
                            description: "",
                            link: "#",
                            live: false,
                          });
                          return c;
                        })
                      }
                      className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs uppercase tracking-wider text-red-400 hover:text-red-300 transition-colors"
                    >
                      <Plus aria-hidden="true" className="w-3.5 h-3.5" /> Add event
                    </button>
                  </Section>

                  {/* Testimonials */}
                  <Section title="Testimonials">
                    {content.testimonials.map((t, i) => (
                      <div
                        key={i}
                        className="border border-red-900/20 rounded-sm p-3 space-y-3"
                      >
                        <Area
                          label="Quote"
                          rows={2}
                          value={t.quote}
                          onChange={(v) =>
                            patch((c) => {
                              c.testimonials[i].quote = v;
                              return c;
                            })
                          }
                        />
                        <Field
                          label="Attribution"
                          value={t.attribution}
                          onChange={(v) =>
                            patch((c) => {
                              c.testimonials[i].attribution = v;
                              return c;
                            })
                          }
                        />
                        <button
                          type="button"
                          data-haptic="medium"
                          onClick={() =>
                            patch((c) => {
                              c.testimonials.splice(i, 1);
                              return c;
                            })
                          }
                          className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs text-cream/60 hover:text-red-400 transition-colors"
                        >
                          <Trash2 aria-hidden="true" className="w-3.5 h-3.5" /> Remove
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        patch((c) => {
                          c.testimonials.push({ quote: "", attribution: "" });
                          return c;
                        })
                      }
                      className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs uppercase tracking-wider text-red-400 hover:text-red-300 transition-colors"
                    >
                      <Plus aria-hidden="true" className="w-3.5 h-3.5" /> Add testimonial
                    </button>
                  </Section>

                  {/* Vault */}
                  <Section title="Vault (paid content teaser)">
                    <Field
                      label="URL (empty hides the section)"
                      placeholder="https://onlyfans.com/…"
                      value={content.vault.url}
                      onChange={(v) =>
                        patch((c) => {
                          c.vault.url = v;
                          return c;
                        })
                      }
                    />
                    <Field
                      label="Button label"
                      value={content.vault.label}
                      onChange={(v) =>
                        patch((c) => {
                          c.vault.label = v;
                          return c;
                        })
                      }
                    />
                  </Section>

                  {/* Welcome gift */}
                  <Section title="Welcome gift">
                    <Field
                      label="Gift URL (empty hides the section)"
                      placeholder="https://… or /gallery"
                      value={content.welcomeGift.url}
                      onChange={(v) =>
                        patch((c) => {
                          c.welcomeGift.url = v;
                          return c;
                        })
                      }
                    />
                    <Field
                      label="Heading / label"
                      value={content.welcomeGift.label}
                      onChange={(v) =>
                        patch((c) => {
                          c.welcomeGift.label = v;
                          return c;
                        })
                      }
                    />
                    <Area
                      label="Blurb"
                      rows={2}
                      value={content.welcomeGift.blurb}
                      onChange={(v) =>
                        patch((c) => {
                          c.welcomeGift.blurb = v;
                          return c;
                        })
                      }
                    />
                  </Section>

                  {/* Themed days */}
                  <Section title="Themed days">
                    {content.themedDays.map((d, i) => (
                      <div key={i} className="flex gap-3 items-end">
                        <div className="flex-1">
                          <Field
                            label="Day"
                            value={d.day}
                            onChange={(v) =>
                              patch((c) => {
                                c.themedDays[i].day = v;
                                return c;
                              })
                            }
                          />
                        </div>
                        <div className="flex-1">
                          <Field
                            label="Theme"
                            value={d.theme}
                            onChange={(v) =>
                              patch((c) => {
                                c.themedDays[i].theme = v;
                                return c;
                              })
                            }
                          />
                        </div>
                        <button
                          type="button"
                          data-haptic="medium"
                          onClick={() =>
                            patch((c) => {
                              c.themedDays.splice(i, 1);
                              return c;
                            })
                          }
                          className="inline-flex min-h-11 min-w-11 items-center justify-center p-2.5 text-cream/60 hover:text-red-400 transition-colors"
                          aria-label="Remove themed day"
                        >
                          <Trash2 aria-hidden="true" className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() =>
                        patch((c) => {
                          c.themedDays.push({ day: "", theme: "" });
                          return c;
                        })
                      }
                      className="inline-flex min-h-11 items-center gap-1.5 py-2 text-xs uppercase tracking-wider text-red-400 hover:text-red-300 transition-colors"
                    >
                      <Plus aria-hidden="true" className="w-3.5 h-3.5" /> Add themed day
                    </button>
                  </Section>

                  {/* Socials */}
                  <Section title="Social links">
                    {content.socialLinks.map((s, i) => (
                      <div
                        key={s.name}
                        className="border border-red-900/20 rounded-sm p-3 space-y-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs text-cream/60 uppercase tracking-wider">
                            {s.emoji} {s.name}
                          </p>
                          <Toggle
                            label={s.live ? "Live" : "Coming soon"}
                            checked={s.live}
                            onChange={(v) =>
                              patch((c) => {
                                c.socialLinks[i].live = v;
                                return c;
                              })
                            }
                          />
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <Field
                            label="Handle"
                            value={s.handle}
                            onChange={(v) =>
                              patch((c) => {
                                c.socialLinks[i].handle = v;
                                return c;
                              })
                            }
                          />
                          <Field
                            label="URL"
                            value={s.url}
                            onChange={(v) =>
                              patch((c) => {
                                c.socialLinks[i].url = v;
                                return c;
                              })
                            }
                          />
                        </div>
                      </div>
                    ))}
                  </Section>
                </div>
              )}
              </fieldset>
            </>
          )}
          </div>
        </div>
      </PageWrapper>

      {/* Save bar — rendered outside PageWrapper so entrance transform never traps fixed positioning */}
      {token && (content || sha) && !loading && (
        <div className="fixed bottom-0 left-0 right-0 z-30 text-cream bg-black/95 backdrop-blur-md border-t border-red-900/30 p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))]">
          <div className="max-w-2xl mx-auto flex flex-wrap items-center gap-3">
            {deployCountdown !== null ? (
              deployCountdown > 0 ? (
                <>
                  <p className="flex-1 text-sm text-cream/70">
                    Saved ✓ — deploying to the website (~{deployCountdown}s)…
                  </p>
                  <button
                    type="button"
                    onClick={() => setDeployCountdown(null)}
                    className="min-h-11 px-3 py-2 text-xs uppercase tracking-wider text-cream/75 hover:text-cream border border-cream/25 rounded-sm transition-colors"
                  >
                    Continue editing
                  </button>
                </>
              ) : (
                <>
                  <p className="flex-1 text-sm text-green-400/90">
                    Deploy should be live.
                  </p>
                  <button
                    type="button"
                    onClick={() => setDeployCountdown(null)}
                    className="min-h-11 px-3 py-2 text-xs uppercase tracking-wider text-cream/75 hover:text-cream border border-cream/25 rounded-sm transition-colors"
                  >
                    Dismiss
                  </button>
                  <Button
                    type="button"
                    onClick={() => window.location.reload()}
                    data-haptic="medium"
                    className="h-auto min-h-11 py-2.5 bg-red-700 hover:bg-red-600 text-white uppercase tracking-wider"
                  >
                    Reload app
                  </Button>
                </>
              )
            ) : (
              <>
                <button
                  type="button"
                  onClick={handleReloadContent}
                  className="inline-flex min-h-11 items-center gap-1.5 px-2 text-xs uppercase tracking-wider text-cream/60 hover:text-cream transition-colors"
                  disabled={saving}
                >
                  <RefreshCw aria-hidden="true" className="w-3.5 h-3.5" /> Reload
                </button>
                <div className="flex-1" />
                <Button
                  type="button"
                  onClick={handleSave}
                  disabled={saving}
                  data-haptic="none"
                  className="h-auto min-h-11 py-2.5 px-8 bg-red-700 hover:bg-red-600 text-white uppercase tracking-wider"
                >
                  {saving ? "Saving…" : "Save & publish"}
                </Button>
              </>
            )}
          </div>
        </div>
      )}
    </>
  );
}
