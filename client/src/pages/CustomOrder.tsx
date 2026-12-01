import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Link } from "wouter";
import {
  Camera,
  Film,
  Smartphone,
  Sparkles,
  ArrowLeft,
  ArrowRight,
  Check,
  AlertCircle,
  Send,
  Copy,
  Loader,
} from "lucide-react";
import { m, AnimatePresence } from "framer-motion";
import PageWrapper, {
  copyTextToClipboard,
  scrollStepToTop,
  type MailtoDraft,
} from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import { brand, integrations } from "@/config/site";
import { isValidFormspreeFormId } from "@/config/contentSchema";
import { prefetchRoute } from "@/lib/routes";
import { emailError, requiredText } from "@/lib/validation";
import { notifyError, notifySuccess } from "@/lib/haptics";
import { usePageMeta } from "@/hooks/usePageMeta";

const FORMATS = [
  { id: "photo", label: "Photo Set", icon: Camera, blurb: "Stills, edited and delivered" },
  { id: "video", label: "Video", icon: Film, blurb: "A clip made to your brief" },
  { id: "social", label: "Social Content", icon: Smartphone, blurb: "Made for your feed" },
  { id: "other", label: "Something Else", icon: Sparkles, blurb: "Surprise me" },
] as const;

const VIBES = ["Shiny", "Dark", "Playful", "Sensual", "Dominant", "Soft", "Chaotic", "Elegant"];

export const GEAR_STYLES = [
  "Catsuit",
  "Hood / Mask",
  "Heavy Rubber",
  "Shine / Oil",
  "Harness / Gear",
  "Encasement",
  "Solo",
  "Collab",
] as const;

const BUDGETS = ["Under $100", "$100–$250", "$250–$500", "$500+", "Let's talk"];

const TIMELINES = ["No rush", "Within a month", "Within 2 weeks", "ASAP (rush fee ok)"];

interface Errors {
  format?: string;
  brief?: string;
  name?: string;
  email?: string;
}

export interface CustomOrderBriefInput {
  formatLabel: string;
  vibes: readonly string[];
  gearStyles: readonly string[];
  boundaries: string;
  budget: string;
  timeline: string;
  brief: string;
  name: string;
  email: string;
}

export function composeCustomOrderBrief(input: CustomOrderBriefInput): string {
  const trimmedBoundaries = input.boundaries.trim();
  const lines = [
    `Format: ${input.formatLabel}`,
    `Vibe: ${input.vibes.length ? input.vibes.join(", ") : "(open to your take)"}`,
    `Gear & Style: ${input.gearStyles.length ? input.gearStyles.join(", ") : "(none specified)"}`,
    `Budget: ${input.budget}`,
    `Timeline: ${input.timeline}`,
  ];
  if (trimmedBoundaries) {
    lines.push(`Boundaries / Hard Limits: ${trimmedBoundaries}`);
  }
  lines.push(
    "",
    "The brief:",
    input.brief.trim(),
    "",
    `Name: ${input.name.trim()}`,
    `Email: ${input.email.trim()}`
  );
  return lines.join("\n");
}

export function buildCustomOrderFormspreePayload(input: CustomOrderBriefInput) {
  return {
    name: input.name.trim(),
    email: input.email.trim(),
    subject: `Custom Order Brief: ${input.formatLabel}`,
    format: input.formatLabel,
    vibes: input.vibes.join(", "),
    gearStyles: input.gearStyles.join(", "),
    boundaries: input.boundaries.trim(),
    budget: input.budget,
    timeline: input.timeline,
    message: composeCustomOrderBrief(input),
  };
}

export function buildCustomOrderMailtoDraft(
  input: CustomOrderBriefInput & { recipientEmail: string }
): MailtoDraft {
  const subject = `Custom Order Brief: ${input.formatLabel}`;
  const body = composeCustomOrderBrief(input);
  const mailtoHref = `mailto:${input.recipientEmail}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  const copyText = `To: ${input.recipientEmail}\nSubject: ${subject}\n\n${body}`;

  return {
    to: input.recipientEmail,
    subject,
    body,
    mailtoHref,
    copyText,
  };
}

export default function CustomOrder() {
  usePageMeta({
    title: "Custom Order",
    description: "Tell me what you want to make and request a quote.",
  });

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [format, setFormat] = useState<string | null>(null);
  const [vibes, setVibes] = useState<string[]>([]);
  const [gearStyles, setGearStyles] = useState<string[]>([]);
  const [brief, setBrief] = useState("");
  const [boundaries, setBoundaries] = useState("");
  const [budget, setBudget] = useState(BUDGETS[BUDGETS.length - 1]);
  const [timeline, setTimeline] = useState(TIMELINES[0]);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [status, setStatus] = useState<"idle" | "sending" | "success" | "error">("idle");
  const [mailtoDraft, setMailtoDraft] = useState<MailtoDraft | null>(null);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");

  const mountedRef = useRef(true);
  const submittingRef = useRef(false);
  const prevStepRef = useRef<1 | 2 | 3>(1);
  const copyResetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const copySeqRef = useRef(0);

  const hasFormspree = isValidFormspreeFormId(integrations.formspreeFormId);

  useEffect(() => {
    if (prevStepRef.current !== step) {
      prevStepRef.current = step;
      scrollStepToTop();
    }
  }, [step]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (copyResetTimerRef.current) {
        clearTimeout(copyResetTimerRef.current);
        copyResetTimerRef.current = null;
      }
    };
  }, []);

  const clearMailtoDraft = () => {
    copySeqRef.current += 1;
    if (copyResetTimerRef.current) {
      clearTimeout(copyResetTimerRef.current);
      copyResetTimerRef.current = null;
    }
    setMailtoDraft(null);
    setCopyState("idle");
  };

  const formatLabel = FORMATS.find((f) => f.id === format)?.label ?? "";

  const toggleVibe = (vibe: string) =>
    setVibes((v) => (v.includes(vibe) ? v.filter((x) => x !== vibe) : [...v, vibe]));

  const toggleGearStyle = (style: string) =>
    setGearStyles((prev) =>
      prev.includes(style) ? prev.filter((item) => item !== style) : [...prev, style]
    );

  const nextFromStep1 = () => {
    if (!format) {
      setErrors({ format: "Pick a format to continue" });
      notifyError();
      return;
    }
    setErrors({});
    setStep(2);
  };

  const nextFromStep2 = () => {
    const briefErr = requiredText(brief, "Your brief", 10);
    if (briefErr) {
      setErrors({ brief: briefErr });
      notifyError();
      return;
    }
    setErrors({});
    setStep(3);
  };

  const handleCopyDraft = async () => {
    if (!mailtoDraft) return;
    const seq = ++copySeqRef.current;
    if (copyResetTimerRef.current) {
      clearTimeout(copyResetTimerRef.current);
      copyResetTimerRef.current = null;
    }
    const ok = await copyTextToClipboard(mailtoDraft.copyText);
    if (!mountedRef.current || copySeqRef.current !== seq) return;
    if (ok) {
      notifySuccess();
      setCopyState("copied");
      copyResetTimerRef.current = setTimeout(() => {
        if (mountedRef.current && copySeqRef.current === seq) {
          setCopyState("idle");
        }
      }, 2500);
    } else {
      notifyError();
      setCopyState("failed");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submittingRef.current || status === "sending") return;

    const newErrors: Errors = {
      name: requiredText(name, "Name", 2),
      email: emailError(email),
    };
    setErrors(newErrors);
    if (newErrors.name || newErrors.email) {
      clearMailtoDraft();
      notifyError();
      return;
    }

    const briefInput: CustomOrderBriefInput = {
      formatLabel,
      vibes,
      gearStyles,
      boundaries,
      budget,
      timeline,
      brief,
      name,
      email,
    };

    if (!hasFormspree) {
      const draft = buildCustomOrderMailtoDraft({
        ...briefInput,
        recipientEmail: brand.email,
      });
      copySeqRef.current += 1;
      if (copyResetTimerRef.current) {
        clearTimeout(copyResetTimerRef.current);
        copyResetTimerRef.current = null;
      }
      notifySuccess();
      setMailtoDraft(draft);
      setCopyState("idle");
      window.location.href = draft.mailtoHref;
      return;
    }

    submittingRef.current = true;
    clearMailtoDraft();
    setStatus("sending");
    try {
      const res = await fetch(`https://formspree.io/f/${integrations.formspreeFormId.trim()}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(buildCustomOrderFormspreePayload(briefInput)),
      });
      if (!mountedRef.current) return;
      if (res.ok) {
        notifySuccess();
        setStatus("success");
      } else {
        notifyError();
        setStatus("error");
      }
    } catch {
      if (!mountedRef.current) return;
      notifyError();
      setStatus("error");
    } finally {
      submittingRef.current = false;
    }
  };

  const stepDot = (n: 1 | 2 | 3, label: string) => (
    <div
      className={`flex items-center gap-2 text-xs uppercase tracking-wider ${
        step >= n ? "text-red-400" : "text-cream/60"
      }`}
    >
      <div
        className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-semibold border ${
          step > n
            ? "bg-red-700 border-red-700 text-white"
            : step === n
              ? "border-red-700 text-red-400"
              : "border-cream/35 text-cream/60"
        }`}
      >
        {step > n ? <Check aria-hidden="true" className="w-3 h-3" /> : n}
      </div>
      <span className="hidden sm:inline">{label}</span>
    </div>
  );

  return (
    <PageWrapper>
      <div className="flex-1 pb-20 px-6 overflow-x-clip">
        <div className="max-w-2xl mx-auto mt-8 md:mt-12">
          <m.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} className="mb-6">
            <Link
              href="/services"
              onMouseEnter={() => prefetchRoute("/services")}
              onFocus={() => prefetchRoute("/services")}
              className="inline-flex min-h-11 items-center gap-2 text-sm text-cream/65 hover:text-cream transition-colors group"
            >
              <ArrowLeft
                aria-hidden="true"
                className="w-4 h-4 motion-safe:group-hover:-translate-x-1 motion-safe:transition-transform"
              />
              Back to Services
            </Link>
          </m.div>

          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="mb-10"
          >
            <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">
              Request a custom shoot
            </h1>
            <div aria-hidden="true" className="garnet-rule max-w-[50px] mb-6" />
            <p className="text-cream/60 font-light">
              Tell me what you're after, and I'll get back to you with a quote.
            </p>
          </m.div>

          {/* Progress */}
          <div className="flex items-center gap-3 mb-8">
            {stepDot(1, "Format")}
            <div className={`flex-1 h-px ${step > 1 ? "bg-red-700" : "bg-red-900/30"}`} />
            {stepDot(2, "The Brief")}
            <div className={`flex-1 h-px ${step > 2 ? "bg-red-700" : "bg-red-900/30"}`} />
            {stepDot(3, "Contact")}
          </div>

          <AnimatePresence mode="wait">
            {step === 1 && (
              <m.div
                key="step1"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.3 }}
                className="border border-red-900/25 bg-black/30 p-6 md:p-8 rounded-sm"
              >
                <h2 className="font-serif italic text-xl mb-1">What are we making?</h2>
                <p className="text-cream/65 text-xs mb-6">Pick a format and tell me the vibe.</p>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-8">
                  {FORMATS.map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => {
                        setFormat(f.id);
                        setErrors({});
                      }}
                      aria-pressed={format === f.id}
                      className={`p-4 border rounded-sm text-left transition-all group ${
                        format === f.id
                          ? "border-red-600 bg-red-950/25"
                          : "border-red-900/30 bg-black/40 hover:border-red-700/60"
                      }`}
                    >
                      <f.icon
                        aria-hidden="true"
                        className={`w-5 h-5 mb-2 transition-colors ${
                          format === f.id ? "text-red-400" : "text-red-400/60"
                        }`}
                      />
                      <p className="font-serif italic">{f.label}</p>
                      <p className="text-xs text-cream/65 mt-0.5">{f.blurb}</p>
                    </button>
                  ))}
                </div>

                <p className="label-text mb-3">The vibe (pick any)</p>
                <div
                  className="flex flex-wrap gap-2 mb-6"
                  role="group"
                  aria-label="Vibe options"
                >
                  {VIBES.map((vibe) => (
                    <button
                      key={vibe}
                      type="button"
                      onClick={() => toggleVibe(vibe)}
                      aria-pressed={vibes.includes(vibe)}
                      className={`min-h-11 px-4 py-2.5 text-xs uppercase tracking-wider border rounded-full transition-all ${
                        vibes.includes(vibe)
                          ? "border-red-600 bg-red-950/40 text-red-300"
                          : "border-red-900/35 text-cream/65 hover:border-red-700/60 hover:text-cream"
                      }`}
                    >
                      {vibe}
                    </button>
                  ))}
                </div>

                <p className="label-text mb-3">Gear &amp; style (optional)</p>
                <div
                  className="flex flex-wrap gap-2 mb-8"
                  role="group"
                  aria-label="Gear and style options"
                >
                  {GEAR_STYLES.map((style) => (
                    <button
                      key={style}
                      type="button"
                      onClick={() => toggleGearStyle(style)}
                      aria-pressed={gearStyles.includes(style)}
                      className={`min-h-11 px-4 py-2.5 text-xs uppercase tracking-wider border rounded-full transition-all ${
                        gearStyles.includes(style)
                          ? "border-red-600 bg-red-950/40 text-red-300"
                          : "border-red-900/35 text-cream/65 hover:border-red-700/60 hover:text-cream"
                      }`}
                    >
                      {style}
                    </button>
                  ))}
                </div>

                {errors.format && (
                  <p role="alert" className="text-xs text-red-400 mb-4 flex items-center gap-1">
                    <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                    {errors.format}
                  </p>
                )}

                <div>
                  <Button
                    type="button"
                    data-haptic="none"
                    onClick={nextFromStep1}
                    className="w-full btn-sheen bg-red-700 hover:bg-red-600 text-white h-auto min-h-11 py-3 uppercase tracking-wider font-semibold flex items-center justify-center gap-2 motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                  >
                    Next: The Brief
                    <ArrowRight aria-hidden="true" className="w-4 h-4" />
                  </Button>
                </div>
              </m.div>
            )}

            {step === 2 && (
              <m.div
                key="step2"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.3 }}
                className="border border-red-900/25 bg-black/30 p-6 md:p-8 rounded-sm"
              >
                <h2 className="font-serif italic text-xl mb-1">What's the idea?</h2>
                <p className="text-cream/65 text-xs mb-6">
                  Tell me the look, any references, and what to keep off-limits.
                </p>

                <label
                  htmlFor="order-brief"
                  className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                >
                  The brief <span className="text-red-400">*</span>
                </label>
                <div className="relative">
                  <textarea
                    id="order-brief"
                    rows={6}
                    aria-invalid={Boolean(errors.brief)}
                    aria-describedby={errors.brief ? "order-brief-error" : undefined}
                    value={brief}
                    onChange={(e) => {
                      setBrief(e.target.value);
                      if (errors.brief) setErrors({});
                    }}
                    placeholder="Black latex catsuit, moody studio lighting, slow reveal..."
                    className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm resize-none mb-1 ${
                      errors.brief
                        ? "border-red-500 focus:border-red-500 pr-10"
                        : "border-red-900/30 focus:border-red-600"
                    }`}
                  />
                  {errors.brief && (
                    <AlertCircle
                      aria-hidden="true"
                      className="pointer-events-none absolute right-3 top-4 w-4 h-4 text-red-400"
                    />
                  )}
                </div>
                {errors.brief && (
                  <p
                    id="order-brief-error"
                    role="alert"
                    className="text-xs text-red-400 mb-4 flex items-center gap-1"
                  >
                    <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                    {errors.brief}
                  </p>
                )}

                <div className="mt-5">
                  <label
                    htmlFor="order-boundaries"
                    className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                  >
                    Boundaries / hard limits{" "}
                    <span className="normal-case tracking-normal text-cream/60">(optional)</span>
                  </label>
                  <textarea
                    id="order-boundaries"
                    rows={2}
                    value={boundaries}
                    onChange={(e) => setBoundaries(e.target.value)}
                    placeholder="Anything off-limits, face/identity rules, or privacy preferences"
                    className="w-full bg-black/50 border border-red-900/30 px-4 py-3.5 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:border-red-600 focus:bg-black/70 transition-all rounded-sm resize-none"
                  />
                </div>

                <div className="grid sm:grid-cols-2 gap-4 mt-5 mb-8">
                  <div>
                    <label
                      htmlFor="order-budget"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Budget
                    </label>
                    <select
                      id="order-budget"
                      value={budget}
                      onChange={(e) => setBudget(e.target.value)}
                      className="w-full min-h-11 bg-black/50 border border-red-900/30 px-4 py-3 text-base sm:text-sm text-cream focus:outline-none focus:border-red-600 rounded-sm"
                    >
                      {BUDGETS.map((b) => (
                        <option key={b} value={b} className="bg-black">
                          {b}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label
                      htmlFor="order-timeline"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Timeline
                    </label>
                    <select
                      id="order-timeline"
                      value={timeline}
                      onChange={(e) => setTimeline(e.target.value)}
                      className="w-full min-h-11 bg-black/50 border border-red-900/30 px-4 py-3 text-base sm:text-sm text-cream focus:outline-none focus:border-red-600 rounded-sm"
                    >
                      {TIMELINES.map((t) => (
                        <option key={t} value={t} className="bg-black">
                          {t}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="flex gap-3">
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setStep(1)}
                    className="border-cream/30 text-cream/70 hover:border-cream/60 hover:text-cream h-auto min-h-11 py-3 px-6 uppercase tracking-wider text-xs"
                  >
                    Back
                  </Button>
                  <div className="flex-1 min-w-0">
                    <Button
                      type="button"
                      data-haptic="none"
                      onClick={nextFromStep2}
                      className="w-full btn-sheen bg-red-700 hover:bg-red-600 text-white h-auto min-h-11 py-3 uppercase tracking-wider font-semibold whitespace-normal text-center flex items-center justify-center gap-2 motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                    >
                      Next: Contact
                      <ArrowRight aria-hidden="true" className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              </m.div>
            )}

            {step === 3 && (
              <m.div
                key="step3"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                transition={{ duration: 0.3 }}
                className="border border-red-900/25 bg-black/30 p-6 md:p-8 rounded-sm"
              >
                {status === "success" ? (
                  <m.div
                    role="status"
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    className="flex items-center gap-3 text-green-400 p-5 border border-green-900/40 bg-green-950/15 rounded-sm"
                  >
                    <Check aria-hidden="true" className="w-5 h-5 flex-shrink-0" />
                    <span className="text-sm">Brief received. I’ll follow up by email.</span>
                  </m.div>
                ) : (
                  <>
                    <h2 className="font-serif italic text-xl mb-1">Your contact details</h2>
                    <p className="text-cream/65 text-xs mb-6">
                      {hasFormspree
                        ? "Where do I send your quote?"
                        : "Add your contact details, then review and send the brief in your email app."}
                    </p>

                    {/* Summary */}
                    <div className="space-y-2 mb-6 p-4 bg-black/40 border border-red-900/15 rounded-sm text-sm">
                      <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3">
                        <span className="text-cream/65">Format</span>
                        <span className="text-right text-cream/90 [overflow-wrap:anywhere]">
                          {formatLabel}
                        </span>
                      </div>
                      <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3">
                        <span className="text-cream/65">Vibe</span>
                        <span className="text-right text-cream/90 [overflow-wrap:anywhere]">
                          {vibes.length ? vibes.join(", ") : "Your call"}
                        </span>
                      </div>
                      {gearStyles.length > 0 && (
                        <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3">
                          <span className="text-cream/65">Gear &amp; style</span>
                          <span className="text-right text-cream/90 [overflow-wrap:anywhere]">
                            {gearStyles.join(", ")}
                          </span>
                        </div>
                      )}
                      <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3">
                        <span className="text-cream/65">Budget</span>
                        <span className="text-right text-cream/90 [overflow-wrap:anywhere]">
                          {budget}
                        </span>
                      </div>
                      <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3">
                        <span className="text-cream/65">Timeline</span>
                        <span className="text-right text-cream/90 [overflow-wrap:anywhere]">
                          {timeline}
                        </span>
                      </div>
                      {boundaries.trim() && (
                        <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 border-t border-red-900/15 pt-2">
                          <span className="text-cream/65">Boundaries</span>
                          <span className="text-right text-cream/90 whitespace-pre-wrap [overflow-wrap:anywhere]">
                            {boundaries.trim()}
                          </span>
                        </div>
                      )}
                    </div>

                    <form onSubmit={handleSubmit} noValidate className="space-y-4">
                      <div>
                        <label
                          htmlFor="order-name"
                          className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                        >
                          Name <span className="text-red-400">*</span>
                        </label>
                        <div className="relative">
                          <input
                            id="order-name"
                            type="text"
                            autoComplete="name"
                            aria-invalid={Boolean(errors.name)}
                            aria-describedby={errors.name ? "order-name-error" : undefined}
                            value={name}
                            onChange={(e) => {
                              setName(e.target.value);
                              if (errors.name) setErrors({ ...errors, name: undefined });
                              if (status === "error") setStatus("idle");
                              if (mailtoDraft) clearMailtoDraft();
                            }}
                            placeholder="How should I address you?"
                            className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                              errors.name
                                ? "border-red-500 focus:border-red-500 pr-10"
                                : "border-red-900/30 focus:border-red-600"
                            }`}
                          />
                          {errors.name && (
                            <AlertCircle
                              aria-hidden="true"
                              className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-red-400"
                            />
                          )}
                        </div>
                        {errors.name && (
                          <p
                            id="order-name-error"
                            role="alert"
                            className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                          >
                            <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                            {errors.name}
                          </p>
                        )}
                      </div>
                      <div>
                        <label
                          htmlFor="order-email"
                          className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                        >
                          Email <span className="text-red-400">*</span>
                        </label>
                        <div className="relative">
                          <input
                            id="order-email"
                            type="email"
                            autoComplete="email"
                            aria-invalid={Boolean(errors.email)}
                            aria-describedby={errors.email ? "order-email-error" : undefined}
                            value={email}
                            onChange={(e) => {
                              setEmail(e.target.value);
                              if (errors.email) setErrors({ ...errors, email: undefined });
                              if (status === "error") setStatus("idle");
                              if (mailtoDraft) clearMailtoDraft();
                            }}
                            placeholder="your@email.com"
                            className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                              errors.email
                                ? "border-red-500 focus:border-red-500 pr-10"
                                : "border-red-900/30 focus:border-red-600"
                            }`}
                          />
                          {errors.email && (
                            <AlertCircle
                              aria-hidden="true"
                              className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-red-400"
                            />
                          )}
                        </div>
                        {errors.email && (
                          <p
                            id="order-email-error"
                            role="alert"
                            className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                          >
                            <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                            {errors.email}
                          </p>
                        )}
                      </div>

                      {status === "error" && (
                        <div
                          role="alert"
                          className="flex items-center gap-3 text-red-400 text-sm p-3 border border-red-900/30 bg-red-950/10 rounded-sm"
                        >
                          <AlertCircle aria-hidden="true" className="w-4 h-4 flex-shrink-0" />
                          <span>Something went wrong. Please email me directly.</span>
                        </div>
                      )}

                      <div className="flex gap-3">
                        <Button
                          type="button"
                          variant="outline"
                          disabled={status === "sending"}
                          onClick={() => {
                            if (submittingRef.current || status === "sending") return;
                            clearMailtoDraft();
                            if (status === "error") setStatus("idle");
                            setStep(2);
                          }}
                          className="border-cream/30 text-cream/70 hover:border-cream/60 hover:text-cream h-auto min-h-11 py-3 px-6 uppercase tracking-wider text-xs"
                        >
                          Back
                        </Button>
                        <div className="flex-1 min-w-0">
                          <Button
                            type="submit"
                            disabled={status === "sending"}
                            data-haptic="none"
                            className="w-full btn-sheen bg-red-700 hover:bg-red-600 disabled:bg-red-900 text-white h-auto min-h-11 py-3 uppercase tracking-wider font-semibold whitespace-normal text-center flex items-center justify-center gap-2 motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                          >
                            {status === "sending" ? (
                              <Loader aria-hidden="true" className="w-4 h-4 animate-spin" />
                            ) : (
                              <Send aria-hidden="true" className="w-4 h-4" />
                            )}
                            {status === "sending"
                              ? "Sending..."
                              : hasFormspree
                                ? "Send my brief"
                                : "Open email draft"}
                          </Button>
                        </div>
                      </div>
                    </form>

                    {mailtoDraft && (
                      <div
                        role="status"
                        className="mt-4 p-4 sm:p-5 border border-red-900/35 bg-red-950/15 rounded-sm space-y-3"
                      >
                        <p className="text-sm text-cream/85">
                          Your email draft should open in your mail app.
                        </p>
                        <p className="text-xs text-cream/65 leading-relaxed">
                          Nothing opened? Copy your email &amp; message below, or write directly to{" "}
                          <a
                            href={`mailto:${mailtoDraft.to}`}
                            className="inline-flex min-h-11 items-center text-red-300 hover:text-red-200 underline underline-offset-2 [overflow-wrap:anywhere]"
                          >
                            {mailtoDraft.to}
                          </a>
                          .
                        </p>
                        <div>
                          <button
                            type="button"
                            data-haptic="none"
                            onClick={handleCopyDraft}
                            className="inline-flex min-h-11 items-center justify-center gap-2 px-4 py-2.5 border border-red-800/50 bg-black/50 hover:bg-red-950/40 text-cream text-xs uppercase tracking-wider font-medium rounded-sm transition-colors"
                          >
                            {copyState === "copied" ? (
                              <>
                                <Check aria-hidden="true" className="w-4 h-4 text-green-400" />
                                Copied!
                              </>
                            ) : (
                              <>
                                <Copy aria-hidden="true" className="w-4 h-4 text-red-300" />
                                Copy email &amp; message
                              </>
                            )}
                          </button>
                        </div>
                        {copyState === "failed" && (
                          <div className="space-y-2">
                            <p role="alert" className="text-xs text-red-300">
                              Clipboard access is unavailable in this browser. Select and copy your message below:
                            </p>
                            <textarea
                              readOnly
                              rows={5}
                              value={mailtoDraft.copyText}
                              aria-label="Email and message text to copy manually"
                              onFocus={(e) => e.currentTarget.select()}
                              className="w-full bg-black/70 border border-red-900/40 px-3 py-2.5 text-base sm:text-sm text-cream/90 rounded-sm resize-y select-all focus:outline-none focus:border-red-600"
                            />
                          </div>
                        )}
                      </div>
                    )}
                  </>
                )}
              </m.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      <Footer />
    </PageWrapper>
  );
}
