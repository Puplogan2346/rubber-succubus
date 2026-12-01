import { Button } from "@/components/ui/button";
import { Link, useParams, useRoute } from "wouter";
import {
  ShieldCheck,
  CreditCard,
  ExternalLink,
  ArrowLeft,
  Check,
  AlertCircle,
  Loader,
  Copy,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { m, AnimatePresence } from "framer-motion";
import PageWrapper, {
  copyTextToClipboard,
  scrollStepToTop,
  type MailtoDraft,
} from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import { brand, getService, integrations, isConfigured } from "@/config/site";
import { isSafeHttpUrl } from "@/config/contentSchema";
import { prefetchRoute } from "@/lib/routes";
import { emailError, requiredText } from "@/lib/validation";
import { notifyError, notifySuccess, tapMedium } from "@/lib/haptics";
import { usePageMeta } from "@/hooks/usePageMeta";

interface FormErrors {
  name?: string;
  email?: string;
  details?: string;
}

export function getServicePaymentLink(
  links: Record<string, string> | undefined,
  serviceId: string
): string | undefined {
  if (!links || !Object.prototype.hasOwnProperty.call(links, serviceId)) {
    return undefined;
  }
  const value = links[serviceId];
  return typeof value === "string" ? value : undefined;
}

export function buildPaymentRedirectUrl(
  rawLink: string | undefined,
  email?: string
): string | null {
  if (!isConfigured(rawLink) || !rawLink || !isSafeHttpUrl(rawLink)) {
    return null;
  }
  try {
    const parsed = new URL(rawLink.trim());
    const trimmedEmail = email?.trim();
    if (trimmedEmail && parsed.hostname.toLowerCase() === "buy.stripe.com") {
      parsed.searchParams.set("prefilled_email", trimmedEmail);
    }
    return parsed.toString();
  } catch {
    return null;
  }
}

export function buildCheckoutMailtoDraft(input: {
  name: string;
  email: string;
  serviceTitle: string;
  details: string;
  recipientEmail: string;
}): MailtoDraft {
  const trimmedName = input.name.trim();
  const trimmedEmail = input.email.trim();
  const trimmedDetails = input.details.trim();
  const subject = `Booking Inquiry: ${input.serviceTitle}`;
  const bodyLines = [
    `Name: ${trimmedName}`,
    `Email: ${trimmedEmail}`,
    `Service: ${input.serviceTitle}`,
  ];
  if (trimmedDetails) {
    bodyLines.push("", "Project Details:", trimmedDetails);
  }
  const body = bodyLines.join("\n");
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

export default function Checkout() {
  const routeParams = useParams<{ serviceId?: string }>();
  const [, fallbackParams] = useRoute("/checkout/:serviceId");

  const serviceId = routeParams.serviceId || fallbackParams?.serviceId || "custom-order";
  const service = getService(serviceId);
  usePageMeta({ title: service.checkoutTitle, noindex: true });

  const [form, setForm] = useState({ name: "", email: "", details: "" });
  const [step, setStep] = useState<1 | 2>(1);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [mailtoDraft, setMailtoDraft] = useState<MailtoDraft | null>(null);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");

  const mountedRef = useRef(true);
  const prevStepRef = useRef<1 | 2>(1);
  const prevServiceIdRef = useRef(service.id);
  const copyResetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const copySeqRef = useRef(0);

  useEffect(() => {
    if (prevStepRef.current !== step) {
      prevStepRef.current = step;
      scrollStepToTop();
    }
  }, [step]);

  const clearMailtoDraft = () => {
    copySeqRef.current += 1;
    if (copyResetTimerRef.current) {
      clearTimeout(copyResetTimerRef.current);
      copyResetTimerRef.current = null;
    }
    setMailtoDraft(null);
    setCopyState("idle");
  };

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      copySeqRef.current += 1;
      if (copyResetTimerRef.current) {
        clearTimeout(copyResetTimerRef.current);
        copyResetTimerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (prevServiceIdRef.current !== service.id) {
      prevServiceIdRef.current = service.id;
      clearMailtoDraft();
      setStep(1);
      setSubmitError("");
      setErrors({});
    }
  }, [service.id]);

  const rawPaymentLink = getServicePaymentLink(integrations.stripePaymentLinks, service.id);
  const isPaymentConfigured = buildPaymentRedirectUrl(rawPaymentLink) !== null;

  // Validation function
  const validateForm = (): boolean => {
    const newErrors: FormErrors = {
      name: requiredText(form.name, "Name", 2),
      email: emailError(form.email),
    };

    setErrors(newErrors);
    return Object.values(newErrors).every((error) => !error);
  };

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!validateForm()) {
      notifyError();
      return;
    }
    setForm((prev) => ({
      name: prev.name.trim(),
      email: prev.email.trim(),
      details: prev.details.trim(),
    }));
    setErrors({});
    setSubmitError("");
    clearMailtoDraft();
    setStep(2);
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

  const handleCheckoutAction = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    setSubmitError("");

    const trimmed = {
      name: form.name.trim(),
      email: form.email.trim(),
      details: form.details.trim(),
    };

    try {
      const redirectUrl = buildPaymentRedirectUrl(rawPaymentLink, trimmed.email);
      if (redirectUrl) {
        tapMedium();
        window.location.assign(redirectUrl);
      } else {
        const draft = buildCheckoutMailtoDraft({
          ...trimmed,
          serviceTitle: service.checkoutTitle,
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
      }
    } catch (error) {
      notifyError();
      setSubmitError("Couldn’t open the next step. Please try again or contact me by email.");
      console.error("Payment error:", error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <PageWrapper>
      <div className="flex-1 pb-20 px-4 sm:px-6 flex items-start justify-center overflow-x-clip">
        <div className="max-w-lg w-full mt-8 md:mt-12">
          {/* Back button */}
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

          {/* Progress Indicator */}
          <m.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex items-center gap-3 mb-8"
          >
            <div
              className={`flex items-center gap-2 text-xs uppercase tracking-wider ${
                step >= 1 ? "text-red-400" : "text-cream/60"
              }`}
            >
              <div
                className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-semibold border ${
                  step > 1
                    ? "bg-red-700 border-red-700 text-white"
                    : step === 1
                      ? "border-red-700 text-red-400"
                      : "border-cream/35 text-cream/60"
                }`}
              >
                {step > 1 ? <Check aria-hidden="true" className="w-3 h-3" /> : "1"}
              </div>
              Details
            </div>
            <div className={`flex-1 h-px ${step > 1 ? "bg-red-700" : "bg-red-900/30"}`} />
            <div
              className={`flex items-center gap-2 text-xs uppercase tracking-wider ${
                step >= 2 ? "text-red-400" : "text-cream/60"
              }`}
            >
              <div
                className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-semibold border ${
                  step === 2 ? "border-red-700 text-red-400" : "border-cream/35 text-cream/60"
                }`}
              >
                2
              </div>
              {isPaymentConfigured ? "Payment" : "Review"}
            </div>
          </m.div>

          {/* Service Summary Card */}
          <m.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="border border-red-900/25 bg-black/30 p-6 mb-6 rounded-sm"
          >
            <div className="flex flex-wrap items-center gap-3 sm:flex-nowrap">
              <div className="w-12 h-12 shrink-0 bg-red-950/40 border border-red-900/50 rounded-sm flex items-center justify-center">
                <service.icon aria-hidden="true" className="w-5 h-5 text-red-400" />
              </div>
              <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
                <h1 className="text-lg font-serif italic">{service.checkoutTitle}</h1>
                <p className="text-cream/65 text-xs mt-0.5">{service.checkoutDescription}</p>
              </div>
              <div className="basis-full sm:basis-auto sm:max-w-36 sm:text-right">
                <p className="text-sm text-red-300 [overflow-wrap:anywhere]">{service.checkoutPrice}</p>
              </div>
            </div>
          </m.div>

          {/* Step Content */}
          <AnimatePresence mode="wait">
            {step === 1 ? (
              <m.div
                key="step1"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.3 }}
                className="border border-red-900/25 bg-black/30 p-6 md:p-8 rounded-sm mb-6"
              >
                <h2 className="font-serif italic text-xl mb-1">Your Details</h2>
                <p className="text-cream/65 text-xs mb-6">
                  Add your name, email, and what you'd like to make.
                </p>

                <form onSubmit={handleFormSubmit} noValidate className="space-y-4">
                  {/* Name Field */}
                  <div>
                    <label
                      htmlFor="checkout-name"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Your Name <span className="text-red-400">*</span>
                    </label>
                    <div className="relative">
                      <input
                        id="checkout-name"
                        type="text"
                        autoComplete="name"
                        aria-invalid={Boolean(errors.name)}
                        aria-describedby={errors.name ? "checkout-name-error" : undefined}
                        value={form.name}
                        onChange={(e) => {
                          setForm({ ...form, name: e.target.value });
                          if (errors.name) setErrors({ ...errors, name: undefined });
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
                        id="checkout-name-error"
                        role="alert"
                        className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                      >
                        <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                        {errors.name}
                      </p>
                    )}
                  </div>

                  {/* Email Field */}
                  <div>
                    <label
                      htmlFor="checkout-email"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Email <span className="text-red-400">*</span>
                    </label>
                    <div className="relative">
                      <input
                        id="checkout-email"
                        type="email"
                        autoComplete="email"
                        aria-invalid={Boolean(errors.email)}
                        aria-describedby={errors.email ? "checkout-email-error" : undefined}
                        value={form.email}
                        onChange={(e) => {
                          setForm({ ...form, email: e.target.value });
                          if (errors.email) setErrors({ ...errors, email: undefined });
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
                        id="checkout-email-error"
                        role="alert"
                        className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                      >
                        <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                        {errors.email}
                      </p>
                    )}
                  </div>

                  {/* Project Details */}
                  <div>
                    <label
                      htmlFor="checkout-details"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Project details
                    </label>
                    <textarea
                      id="checkout-details"
                      rows={4}
                      value={form.details}
                      onChange={(e) => setForm({ ...form, details: e.target.value })}
                      placeholder="What do you want to shoot? Any date or location in mind?"
                      className="w-full bg-black/50 border border-red-900/30 px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:border-red-600 focus:bg-black/70 transition-all rounded-sm resize-none"
                    />
                    <p className="text-xs text-cream/60 mt-1">Optional</p>
                  </div>

                  <div>
                    <Button
                      type="submit"
                      data-haptic="none"
                      className="w-full btn-sheen bg-red-700 hover:bg-red-600 text-white h-auto min-h-11 py-4 sm:py-3 px-6 uppercase tracking-wider font-semibold text-sm sm:text-xs whitespace-normal text-center motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                    >
                      {isPaymentConfigured ? "Continue to payment" : "Review inquiry"}
                    </Button>
                  </div>
                </form>
              </m.div>
            ) : (
              <m.div
                key="step2"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                transition={{ duration: 0.3 }}
                className="border border-red-900/25 bg-black/30 p-6 md:p-8 rounded-sm mb-6"
              >
                <h2 className="font-serif italic text-xl mb-1">
                  {isPaymentConfigured ? "Confirm & pay" : "Review your inquiry"}
                </h2>
                <p className="text-cream/65 text-xs mb-6">
                  {isPaymentConfigured
                    ? "Check your details, then continue to the external payment page."
                    : "Open your email draft and send it to ask for a quote."}
                </p>

                {/* Error Message */}
                {submitError && (
                  <m.div
                    role="alert"
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    className="mb-4 p-3 bg-red-950/30 border border-red-900/40 rounded-sm flex items-center gap-2 text-xs text-red-300"
                  >
                    <AlertCircle aria-hidden="true" className="w-4 h-4 shrink-0" />
                    {submitError}
                  </m.div>
                )}

                {/* Summary */}
                <div className="space-y-3 mb-6 p-4 bg-black/40 border border-red-900/15 rounded-sm">
                  <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                    <span className="text-cream/65">Name</span>
                    <span className="text-right text-cream/90 font-medium [overflow-wrap:anywhere]">
                      {form.name}
                    </span>
                  </div>
                  <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                    <span className="text-cream/65">Email</span>
                    <span className="text-right text-cream/90 font-medium [overflow-wrap:anywhere]">
                      {form.email}
                    </span>
                  </div>
                  <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                    <span className="text-cream/65">Service</span>
                    <span className="text-right text-cream/90 font-medium [overflow-wrap:anywhere]">
                      {service.checkoutTitle}
                    </span>
                  </div>
                  {form.details && (
                    <div className="border-t border-red-900/15 pt-3">
                      <p className="text-cream/65 text-xs mb-1">Project details</p>
                      <p className="text-cream/70 text-sm whitespace-pre-wrap [overflow-wrap:anywhere]">
                        {form.details}
                      </p>
                    </div>
                  )}
                </div>

                <div>
                  <Button
                    type="button"
                    data-haptic="none"
                    onClick={handleCheckoutAction}
                    disabled={isSubmitting}
                    className="w-full btn-sheen bg-red-700 hover:bg-red-600 disabled:bg-red-900 disabled:cursor-not-allowed text-white h-auto min-h-11 py-3 uppercase tracking-wider font-semibold whitespace-normal text-center flex items-center justify-center gap-2 text-sm transition-all motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                  >
                    {isSubmitting ? (
                      <>
                        <Loader aria-hidden="true" className="w-4 h-4 animate-spin" />
                        Processing...
                      </>
                    ) : isPaymentConfigured ? (
                      <>
                        <CreditCard aria-hidden="true" className="w-4 h-4" />
                        Continue to payment
                        <ExternalLink aria-hidden="true" className="w-3 h-3" />
                      </>
                    ) : (
                      <>
                        <ExternalLink aria-hidden="true" className="w-4 h-4" />
                        Open email draft
                      </>
                    )}
                  </Button>
                </div>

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

                <button
                  type="button"
                  onClick={() => {
                    clearMailtoDraft();
                    setSubmitError("");
                    setStep(1);
                  }}
                  disabled={isSubmitting}
                  className="w-full min-h-11 inline-flex items-center justify-center text-xs text-cream/65 hover:text-cream mt-3 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  ← Edit details
                </button>
              </m.div>
            )}
          </AnimatePresence>

          {/* Trust Signals */}
          <m.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.4 }}
            className="flex items-center justify-center gap-2 text-[11px] text-cream/60"
          >
            <ShieldCheck aria-hidden="true" className="w-3.5 h-3.5 text-red-400/80 shrink-0" />
            <span>
              {isPaymentConfigured
                ? "Payment is processed securely on the external checkout page."
                : "Sending an inquiry does not reserve a session."}
            </span>
          </m.div>
        </div>
      </div>

      <Footer />
    </PageWrapper>
  );
}
