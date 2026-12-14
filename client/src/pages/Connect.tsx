import { useEffect, useRef, useState } from "react";
import { Link } from "wouter";
import { Button } from "@/components/ui/button";
import {
  Mail,
  ExternalLink,
  Send,
  CheckCircle,
  AlertCircle,
  Loader,
  Gift,
  Check,
  Copy,
} from "lucide-react";
import { m } from "framer-motion";
import PageWrapper, { copyTextToClipboard, type MailtoDraft } from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import { brand, integrations, isConfigured, orderedSocialLinks, welcomeGift } from "@/config/site";
import { isSafeHref, isSafeHttpUrl, isValidFormspreeFormId } from "@/config/urlGuards";
import { emailError, requiredText } from "@/lib/validation";
import { notifyError, notifySuccess } from "@/lib/haptics";
import { usePageMeta } from "@/hooks/usePageMeta";

interface ContactFormErrors {
  name?: string;
  email?: string;
  subject?: string;
  message?: string;
}

interface NewsletterErrors {
  email?: string;
}

export function getSocialGridCols(count: number): string {
  return count <= 4
    ? "grid-cols-1 sm:grid-cols-2"
    : "grid-cols-1 sm:grid-cols-2 md:grid-cols-3";
}

export function buildContactMailtoDraft(input: {
  name: string;
  email: string;
  subject: string;
  message: string;
  recipientEmail: string;
  brandName: string;
}): MailtoDraft {
  const trimmedName = input.name.trim();
  const trimmedEmail = input.email.trim();
  const trimmedSubject = input.subject.trim();
  const trimmedMessage = input.message.trim();
  const resolvedSubject = trimmedSubject || `Inquiry from ${input.brandName} site`;
  const body = `Name: ${trimmedName}\nEmail: ${trimmedEmail}\n\n${trimmedMessage}`;
  const mailtoHref = `mailto:${input.recipientEmail}?subject=${encodeURIComponent(resolvedSubject)}&body=${encodeURIComponent(body)}`;
  const copyText = `To: ${input.recipientEmail}\nSubject: ${resolvedSubject}\n\n${body}`;

  return {
    to: input.recipientEmail,
    subject: resolvedSubject,
    body,
    mailtoHref,
    copyText,
  };
}

export function hasValidWelcomeGiftUrl(welcomeGiftUrl: string | undefined): boolean {
  const trimmed = welcomeGiftUrl?.trim();
  return Boolean(trimmed && isSafeHref(trimmed));
}

export function shouldAutoResetNewsletter(welcomeGiftUrl: string | undefined): boolean {
  return !hasValidWelcomeGiftUrl(welcomeGiftUrl);
}

export default function Connect() {
  usePageMeta({ title: "Connect", description: "Social profiles and booking inquiries." });

  const [contactForm, setContactForm] = useState({ name: "", email: "", subject: "", message: "" });
  const [contactStatus, setContactStatus] = useState<"idle" | "sending" | "success" | "error">("idle");
  const [contactErrors, setContactErrors] = useState<ContactFormErrors>({});
  const [mailtoDraft, setMailtoDraft] = useState<MailtoDraft | null>(null);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");

  const [newsletterEmail, setNewsletterEmail] = useState("");
  const [newsletterStatus, setNewsletterStatus] = useState<"idle" | "sending" | "success" | "error">("idle");
  const [newsletterErrors, setNewsletterErrors] = useState<NewsletterErrors>({});

  const mountedRef = useRef(true);
  const contactSubmittingRef = useRef(false);
  const newsletterSubmittingRef = useRef(false);
  const contactResetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const newsletterResetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const copyResetTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const copySeqRef = useRef(0);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (contactResetTimerRef.current) clearTimeout(contactResetTimerRef.current);
      if (newsletterResetTimerRef.current) clearTimeout(newsletterResetTimerRef.current);
      if (copyResetTimerRef.current) clearTimeout(copyResetTimerRef.current);
    };
  }, []);

  const hasFormspree = isValidFormspreeFormId(integrations.formspreeFormId);
  const mailchimpUrl = integrations.mailchimpActionUrl.trim();
  const hasMailchimp = isConfigured(mailchimpUrl) && isSafeHttpUrl(mailchimpUrl);
  const giftUrl = welcomeGift.url.trim();
  const hasWelcomeGift = hasValidWelcomeGiftUrl(giftUrl);
  const isExternalGift = hasWelcomeGift && isSafeHttpUrl(giftUrl);

  const clearMailtoDraft = () => {
    copySeqRef.current += 1;
    if (copyResetTimerRef.current) {
      clearTimeout(copyResetTimerRef.current);
      copyResetTimerRef.current = null;
    }
    setMailtoDraft(null);
    setCopyState("idle");
  };

  // Validate contact form
  const validateContactForm = (): boolean => {
    const newErrors: ContactFormErrors = {
      name: requiredText(contactForm.name, "Name", 2),
      email: emailError(contactForm.email),
      subject: requiredText(contactForm.subject, "Subject", 3),
      message: requiredText(contactForm.message, "Message", 10),
    };

    setContactErrors(newErrors);
    return Object.values(newErrors).every((error) => !error);
  };

  // Validate newsletter email
  const validateNewsletterEmail = (): boolean => {
    const newErrors: NewsletterErrors = { email: emailError(newsletterEmail) };

    setNewsletterErrors(newErrors);
    return !newErrors.email;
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

  const handleContactSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (contactSubmittingRef.current || contactStatus === "sending") return;

    if (!validateContactForm()) {
      clearMailtoDraft();
      notifyError();
      return;
    }

    const trimmed = {
      name: contactForm.name.trim(),
      email: contactForm.email.trim(),
      subject: contactForm.subject.trim(),
      message: contactForm.message.trim(),
    };

    if (!hasFormspree) {
      const draft = buildContactMailtoDraft({
        ...trimmed,
        recipientEmail: brand.email,
        brandName: brand.name,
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

    contactSubmittingRef.current = true;
    clearMailtoDraft();
    setContactStatus("sending");
    try {
      const res = await fetch(`https://formspree.io/f/${integrations.formspreeFormId.trim()}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(trimmed),
      });
      if (!mountedRef.current) return;
      if (res.ok) {
        notifySuccess();
        setContactStatus("success");
        setContactForm({ name: "", email: "", subject: "", message: "" });
        setContactErrors({});
        if (contactResetTimerRef.current) clearTimeout(contactResetTimerRef.current);
        contactResetTimerRef.current = setTimeout(() => {
          if (mountedRef.current) setContactStatus("idle");
        }, 5000);
      } else {
        notifyError();
        setContactStatus("error");
      }
    } catch {
      if (!mountedRef.current) return;
      notifyError();
      setContactStatus("error");
    } finally {
      contactSubmittingRef.current = false;
    }
  };

  const handleNewsletterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newsletterSubmittingRef.current || newsletterStatus === "sending") return;

    if (!validateNewsletterEmail()) {
      notifyError();
      return;
    }

    newsletterSubmittingRef.current = true;
    setNewsletterStatus("sending");
    try {
      const formData = new FormData();
      formData.append("EMAIL", newsletterEmail.trim());
      await fetch(mailchimpUrl, { method: "POST", body: formData, mode: "no-cors" });
      if (!mountedRef.current) return;
      notifySuccess();
      setNewsletterStatus("success");
      setNewsletterEmail("");
      setNewsletterErrors({});
      if (newsletterResetTimerRef.current) {
        clearTimeout(newsletterResetTimerRef.current);
        newsletterResetTimerRef.current = null;
      }
      if (shouldAutoResetNewsletter(welcomeGift.url)) {
        newsletterResetTimerRef.current = setTimeout(() => {
          if (mountedRef.current) setNewsletterStatus("idle");
        }, 5000);
      }
    } catch {
      if (!mountedRef.current) return;
      notifyError();
      setNewsletterStatus("error");
    } finally {
      newsletterSubmittingRef.current = false;
    }
  };

  return (
    <PageWrapper>
      <div className="flex-1 pb-20 px-6">
        <div className="max-w-4xl mx-auto">
          {/* Header */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="pt-12 mb-16"
          >
            <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">Find me</h1>
            <div aria-hidden="true" className="garnet-rule max-w-[50px] mb-6" />
            <p className="text-cream/60 max-w-2xl text-base md:text-lg font-light leading-relaxed">
              My profiles are below. For a custom shoot or a collab, send me a note.
            </p>
          </m.div>

          {/* Social Links Grid */}
          <m.section
            aria-labelledby="connect-socials-heading"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1, duration: 0.5 }}
            className="mb-16"
          >
            <h2 id="connect-socials-heading" className="sr-only">
              Social profiles
            </h2>
            <div className={`grid ${getSocialGridCols(orderedSocialLinks.length)} gap-3 md:gap-4`}>
              {orderedSocialLinks.map((social, i) => (
                <m.a
                  key={social.name}
                  href={social.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.15 + i * 0.04, duration: 0.3 }}
                  className="p-5 border border-red-900/30 bg-black/30 hover:bg-red-950/15 hover:border-red-700/50 motion-safe:hover:-translate-y-[3px] transition-[transform,translate,border-color,background-color] duration-200 block rounded-sm"
                >
                  <div aria-hidden="true" className="text-3xl mb-2">
                    {social.emoji}
                  </div>
                  <h3 className="font-serif italic text-sm md:text-base mb-0.5">{social.name}</h3>
                  <p className="text-xs text-cream/65">{social.handle}</p>
                  <div className="flex items-center gap-1 text-[10px] text-red-400 mt-2 uppercase tracking-wider">
                    Visit <ExternalLink aria-hidden="true" className="w-2.5 h-2.5" />
                  </div>
                </m.a>
              ))}
            </div>
          </m.section>

          {/* Email Contact */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2, duration: 0.5 }}
            className="p-6 md:p-8 border border-red-900/30 bg-red-950/8 rounded-sm mb-8"
          >
            <div className="flex items-start gap-4">
              <div className="w-10 h-10 bg-red-950/40 border border-red-900/40 rounded-sm flex items-center justify-center flex-shrink-0">
                <Mail aria-hidden="true" className="w-5 h-5 text-red-400" />
              </div>
              <div className="min-w-0">
                <h2 className="font-serif italic text-lg mb-1">Email</h2>
                <p className="text-cream/65 text-sm mb-3 font-light">For custom work and collabs.</p>
                <a
                  href={`mailto:${brand.email}`}
                  className="inline-flex min-h-11 items-center -my-2 text-red-400 hover:text-red-300 transition-colors text-sm underline underline-offset-2 [overflow-wrap:anywhere]"
                >
                  {brand.email}
                </a>
                <p className="text-[11px] uppercase tracking-widest text-cream/60 mt-3">
                  {brand.responseTime}
                </p>
              </div>
            </div>
          </m.div>

          {/* Contact Form */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3, duration: 0.5 }}
            className="p-6 md:p-8 border border-red-900/25 bg-black/30 rounded-sm mb-8"
          >
            <h2 className="font-serif italic text-2xl mb-2">Write to me</h2>
            <p className="text-cream/65 text-sm mb-6 font-light">
              {hasFormspree
                ? "Send your message here."
                : "This opens a draft in your email app. You can edit it before sending."}
            </p>

            {contactStatus === "success" ? (
              <m.div
                role="status"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                className="flex items-center gap-3 text-green-400 p-5 border border-green-900/40 bg-green-950/15 rounded-sm"
              >
                <CheckCircle aria-hidden="true" className="w-5 h-5 flex-shrink-0" />
                <span className="text-sm">Message sent! I'll get back to you soon.</span>
              </m.div>
            ) : (
              <>
                <form onSubmit={handleContactSubmit} noValidate className="space-y-4">
                  <div className="grid md:grid-cols-2 gap-4">
                    <div>
                      <label
                        htmlFor="contact-name"
                        className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                      >
                        Name <span className="text-red-400">*</span>
                      </label>
                      <div className="relative">
                        <input
                          id="contact-name"
                          type="text"
                          autoComplete="name"
                          aria-invalid={Boolean(contactErrors.name)}
                          aria-describedby={contactErrors.name ? "contact-name-error" : undefined}
                          value={contactForm.name}
                          onChange={(e) => {
                            setContactForm({ ...contactForm, name: e.target.value });
                            if (contactErrors.name) setContactErrors({ ...contactErrors, name: undefined });
                            if (contactStatus === "error") setContactStatus("idle");
                            if (mailtoDraft) clearMailtoDraft();
                          }}
                          placeholder="Your name"
                          className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                            contactErrors.name
                              ? "border-red-500 focus:border-red-500 pr-10"
                              : "border-red-900/30 focus:border-red-600"
                          }`}
                        />
                        {contactErrors.name && (
                          <AlertCircle
                            aria-hidden="true"
                            className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-red-400"
                          />
                        )}
                      </div>
                      {contactErrors.name && (
                        <p
                          id="contact-name-error"
                          role="alert"
                          className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                        >
                          <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                          {contactErrors.name}
                        </p>
                      )}
                    </div>
                    <div>
                      <label
                        htmlFor="contact-email"
                        className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                      >
                        Email <span className="text-red-400">*</span>
                      </label>
                      <div className="relative">
                        <input
                          id="contact-email"
                          type="email"
                          autoComplete="email"
                          aria-invalid={Boolean(contactErrors.email)}
                          aria-describedby={contactErrors.email ? "contact-email-error" : undefined}
                          value={contactForm.email}
                          onChange={(e) => {
                            setContactForm({ ...contactForm, email: e.target.value });
                            if (contactErrors.email) setContactErrors({ ...contactErrors, email: undefined });
                            if (contactStatus === "error") setContactStatus("idle");
                            if (mailtoDraft) clearMailtoDraft();
                          }}
                          placeholder="your@email.com"
                          className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                            contactErrors.email
                              ? "border-red-500 focus:border-red-500 pr-10"
                              : "border-red-900/30 focus:border-red-600"
                          }`}
                        />
                        {contactErrors.email && (
                          <AlertCircle
                            aria-hidden="true"
                            className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-red-400"
                          />
                        )}
                      </div>
                      {contactErrors.email && (
                        <p
                          id="contact-email-error"
                          role="alert"
                          className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                        >
                          <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                          {contactErrors.email}
                        </p>
                      )}
                    </div>
                  </div>
                  <div>
                    <label
                      htmlFor="contact-subject"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Subject <span className="text-red-400">*</span>
                    </label>
                    <div className="relative">
                      <input
                        id="contact-subject"
                        type="text"
                        aria-invalid={Boolean(contactErrors.subject)}
                        aria-describedby={contactErrors.subject ? "contact-subject-error" : undefined}
                        value={contactForm.subject}
                        onChange={(e) => {
                          setContactForm({ ...contactForm, subject: e.target.value });
                          if (contactErrors.subject) setContactErrors({ ...contactErrors, subject: undefined });
                          if (contactStatus === "error") setContactStatus("idle");
                          if (mailtoDraft) clearMailtoDraft();
                        }}
                        placeholder="Custom order, collab, or question"
                        className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                          contactErrors.subject
                            ? "border-red-500 focus:border-red-500 pr-10"
                            : "border-red-900/30 focus:border-red-600"
                        }`}
                      />
                      {contactErrors.subject && (
                        <AlertCircle
                          aria-hidden="true"
                          className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-red-400"
                        />
                      )}
                    </div>
                    {contactErrors.subject && (
                      <p
                        id="contact-subject-error"
                        role="alert"
                        className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                      >
                        <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                        {contactErrors.subject}
                      </p>
                    )}
                  </div>
                  <div>
                    <label
                      htmlFor="contact-message"
                      className="block text-[10px] uppercase tracking-widest text-cream/65 mb-2"
                    >
                      Message <span className="text-red-400">*</span>
                    </label>
                    <div className="relative">
                      <textarea
                        id="contact-message"
                        rows={5}
                        aria-invalid={Boolean(contactErrors.message)}
                        aria-describedby={contactErrors.message ? "contact-message-error" : undefined}
                        value={contactForm.message}
                        onChange={(e) => {
                          setContactForm({ ...contactForm, message: e.target.value });
                          if (contactErrors.message) setContactErrors({ ...contactErrors, message: undefined });
                          if (contactStatus === "error") setContactStatus("idle");
                          if (mailtoDraft) clearMailtoDraft();
                        }}
                        placeholder="What do you have in mind?"
                        className={`w-full bg-black/50 border px-4 py-3 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm resize-none ${
                          contactErrors.message
                            ? "border-red-500 focus:border-red-500 pr-10"
                            : "border-red-900/30 focus:border-red-600"
                        }`}
                      />
                      {contactErrors.message && (
                        <AlertCircle
                          aria-hidden="true"
                          className="pointer-events-none absolute right-3 top-4 w-4 h-4 text-red-400"
                        />
                      )}
                    </div>
                    {contactErrors.message && (
                      <p
                        id="contact-message-error"
                        role="alert"
                        className="text-xs text-red-400 mt-1.5 flex items-center gap-1"
                      >
                        <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                        {contactErrors.message}
                      </p>
                    )}
                  </div>
                  {contactStatus === "error" && (
                    <div
                      role="alert"
                      className="flex items-center gap-3 text-red-400 text-sm p-3 border border-red-900/30 bg-red-950/10 rounded-sm"
                    >
                      <AlertCircle aria-hidden="true" className="w-4 h-4 flex-shrink-0" />
                      <span>Something went wrong. Please email me directly.</span>
                    </div>
                  )}
                  <div>
                    <Button
                      type="submit"
                      disabled={contactStatus === "sending"}
                      data-haptic="none"
                      className="btn-sheen bg-red-700 hover:bg-red-600 disabled:bg-red-900 disabled:cursor-not-allowed text-white h-auto min-h-11 px-8 py-3 uppercase tracking-wider font-semibold flex items-center gap-2 text-sm transition-all motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                    >
                      {contactStatus === "sending" ? (
                        <>
                          <Loader aria-hidden="true" className="w-4 h-4 animate-spin" />
                          Sending...
                        </>
                      ) : (
                        <>
                          <Send aria-hidden="true" className="w-4 h-4" />
                          {hasFormspree
                            ? "Send message"
                            : "Open email draft"}
                        </>
                      )}
                    </Button>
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

          {hasMailchimp && (
            <m.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.4, duration: 0.5 }}
              className="p-6 md:p-8 border border-red-900/25 bg-black/30 rounded-sm"
            >
              <h2 className="font-serif italic text-2xl mb-2">Email updates</h2>
              <p className="text-cream/65 text-sm mb-6 font-light">
                Get an email when I have something new to share.
              </p>
              {newsletterStatus === "success" ? (
                <m.div
                  role="status"
                  initial={{ opacity: 0, scale: 0.95 }}
                  animate={{ opacity: 1, scale: 1 }}
                  className="p-5 border border-green-900/40 bg-green-950/15 rounded-sm"
                >
                  <div className="flex items-center gap-3 text-green-400">
                    <CheckCircle aria-hidden="true" className="w-5 h-5 flex-shrink-0" />
                    <span className="text-sm">Check your inbox for subscription details.</span>
                  </div>
                  {/* Welcome gift unlock — shown once welcomeGift.url is set in site-content.json */}
                  {hasWelcomeGift && (
                    <div className="mt-3">
                      {isExternalGift ? (
                        <a
                          href={giftUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex min-h-11 items-center gap-2 text-sm text-red-300 hover:text-red-200 underline underline-offset-2 transition-colors"
                        >
                          <Gift aria-hidden="true" className="w-4 h-4" />
                          Your welcome gift: {welcomeGift.label}
                        </a>
                      ) : (
                        <Link
                          href={giftUrl}
                          className="inline-flex min-h-11 items-center gap-2 text-sm text-red-300 hover:text-red-200 underline underline-offset-2 transition-colors"
                        >
                          <Gift aria-hidden="true" className="w-4 h-4" />
                          Your welcome gift: {welcomeGift.label}
                        </Link>
                      )}
                      <div className="mt-2">
                        <button
                          type="button"
                          onClick={() => setNewsletterStatus("idle")}
                          className="inline-flex min-h-11 items-center text-xs text-cream/65 hover:text-cream underline underline-offset-2 transition-colors"
                        >
                          Subscribe another email
                        </button>
                      </div>
                    </div>
                  )}
                </m.div>
              ) : (
                <form onSubmit={handleNewsletterSubmit} noValidate className="flex flex-col gap-2">
                  <div className="relative">
                    <input
                      id="newsletter-email"
                      type="email"
                      autoComplete="email"
                      aria-label="Email address for newsletter"
                      aria-invalid={Boolean(newsletterErrors.email)}
                      aria-describedby={newsletterErrors.email ? "newsletter-email-error" : undefined}
                      value={newsletterEmail}
                      onChange={(e) => {
                        setNewsletterEmail(e.target.value);
                        if (newsletterErrors.email) setNewsletterErrors({ email: undefined });
                        if (newsletterStatus === "error") setNewsletterStatus("idle");
                      }}
                      placeholder="your@email.com"
                      className={`w-full bg-black/50 border px-4 py-3 text-base sm:text-sm text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                        newsletterErrors.email
                          ? "border-red-500 focus:border-red-500 pr-10"
                          : "border-red-900/30 focus:border-red-600"
                      }`}
                    />
                    {newsletterErrors.email && (
                      <AlertCircle
                        aria-hidden="true"
                        className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-red-400"
                      />
                    )}
                  </div>
                  {newsletterErrors.email && (
                    <p
                      id="newsletter-email-error"
                      role="alert"
                      className="text-xs text-red-400 flex items-center gap-1"
                    >
                      <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                      {newsletterErrors.email}
                    </p>
                  )}
                  {newsletterStatus === "error" && (
                    <div
                      role="alert"
                      className="flex items-center gap-3 text-red-400 text-sm p-3 border border-red-900/30 bg-red-950/10 rounded-sm"
                    >
                      <AlertCircle aria-hidden="true" className="w-4 h-4 flex-shrink-0" />
                      <span>Something went wrong. Please try again or email me directly.</span>
                    </div>
                  )}
                  <div>
                    <Button
                      type="submit"
                      disabled={newsletterStatus === "sending"}
                      data-haptic="none"
                      className="btn-sheen bg-red-700 hover:bg-red-600 disabled:bg-red-900 disabled:cursor-not-allowed text-white h-auto min-h-11 px-6 py-3 uppercase tracking-wider font-semibold text-sm transition-all flex items-center justify-center gap-2 motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                    >
                      {newsletterStatus === "sending" ? (
                        <>
                          <Loader aria-hidden="true" className="w-4 h-4 animate-spin" />
                          Subscribing...
                        </>
                      ) : (
                        "Subscribe"
                      )}
                    </Button>
                  </div>
                </form>
              )}
            </m.div>
          )}
        </div>
      </div>

      <Footer />
    </PageWrapper>
  );
}
