import { useEffect, useRef, useState } from "react";
import { Link } from "wouter";
import { m } from "framer-motion";
import { Gift, ExternalLink, AlertCircle, Loader } from "lucide-react";
import { Button } from "@/components/ui/button";
import Magnetic from "@/components/Magnetic";
import { brand, integrations, isConfigured, welcomeGift } from "@/config/site";
import { isSafeHref, isSafeHttpUrl } from "@/config/urlGuards";
import { notifyError, notifySuccess } from "@/lib/haptics";
import { emailError } from "@/lib/validation";

/**
 * Welcome-gift funnel: a free teaser unlocked by joining the mailing list —
 * captures visitors who aren't ready to subscribe to a paid platform yet.
 * Hidden until `welcomeGift.url` is set in site-content.json. Signup goes through the
 * same Mailchimp integration as the newsletter (mailto fallback while
 * unconfigured), then the gift link is revealed.
 */
export default function WelcomeGift() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | undefined>();
  const [status, setStatus] = useState<"idle" | "sending" | "unlocked">("idle");
  const [usedMailtoFallback, setUsedMailtoFallback] = useState(false);

  const mountedRef = useRef(true);
  const submittingRef = useRef(false);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const giftUrl = welcomeGift.url.trim();
  const isExternalGift = isSafeHttpUrl(giftUrl);
  const isInternalGift = !isExternalGift && isSafeHref(giftUrl);
  if (!isExternalGift && !isInternalGift) return null;

  const mailchimpUrl = integrations.mailchimpActionUrl.trim();
  const hasMailchimp = isConfigured(mailchimpUrl) && isSafeHttpUrl(mailchimpUrl);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submittingRef.current || status === "sending") return;

    const trimmedEmail = email.trim();
    const err = emailError(trimmedEmail);
    setError(err);
    if (err) {
      notifyError();
      return;
    }

    if (!hasMailchimp) {
      // No list configured yet: open mailto draft with trimmed email, then unlock anyway.
      setUsedMailtoFallback(true);
      notifySuccess();
      window.location.href = `mailto:${brand.email}?subject=Newsletter%20Signup%20(Welcome%20Gift)&body=Please%20add%20me%20to%20your%20newsletter%3A%20${encodeURIComponent(trimmedEmail)}`;
      setStatus("unlocked");
      return;
    }

    submittingRef.current = true;
    setStatus("sending");
    try {
      const formData = new FormData();
      formData.append("EMAIL", trimmedEmail);
      await fetch(mailchimpUrl, { method: "POST", body: formData, mode: "no-cors" });
    } catch {
      // no-cors submissions can't be inspected anyway — still unlock.
    } finally {
      submittingRef.current = false;
    }
    if (!mountedRef.current) return;
    notifySuccess();
    setStatus("unlocked");
  };

  return (
    <section className="py-20 px-6 border-t border-red-900/15 bg-gradient-to-b from-black to-red-950/5">
      <div className="max-w-xl mx-auto">
        <m.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="text-center p-8 md:p-10 border border-red-900/30 bg-black/40 rounded-sm relative overflow-hidden"
        >
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-gradient-to-br from-white/[0.02] to-transparent pointer-events-none"
          />

          <Gift aria-hidden="true" className="w-8 h-8 text-red-400/70 mx-auto mb-4" />
          <h2 className="text-3xl md:text-4xl font-serif italic mb-3">{welcomeGift.label}</h2>
          <div aria-hidden="true" className="garnet-rule max-w-[60px] mx-auto mb-6" />
          <p className="text-cream/60 mb-8 font-light">{welcomeGift.blurb}</p>

          {status === "unlocked" ? (
            <m.div
              role="status"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
            >
              <p className="text-sm text-green-400 mb-6">You're in. Enjoy the gift.</p>
              <Magnetic className="inline-block">
                {isExternalGift ? (
                  <a
                    href={giftUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-sheen inline-flex min-h-11 items-center justify-center gap-2 bg-red-700 hover:bg-red-600 text-white px-8 py-3 rounded-sm uppercase tracking-wider font-semibold text-sm transition-colors"
                  >
                    <Gift aria-hidden="true" className="w-4 h-4" />
                    Unlock {welcomeGift.label}
                    <ExternalLink aria-hidden="true" className="w-3.5 h-3.5" />
                  </a>
                ) : (
                  <Link
                    href={giftUrl}
                    className="btn-sheen inline-flex min-h-11 items-center justify-center gap-2 bg-red-700 hover:bg-red-600 text-white px-8 py-3 rounded-sm uppercase tracking-wider font-semibold text-sm transition-colors"
                  >
                    <Gift aria-hidden="true" className="w-4 h-4" />
                    Unlock {welcomeGift.label}
                  </Link>
                )}
              </Magnetic>
              {usedMailtoFallback && (
                <p className="text-xs text-cream/60 mt-4">
                  If your email app didn't open, email{" "}
                  <a
                    href={`mailto:${brand.email}`}
                    className="text-red-300 underline underline-offset-2 hover:text-red-200 [overflow-wrap:anywhere]"
                  >
                    {brand.email}
                  </a>{" "}
                  to join the list.
                </p>
              )}
            </m.div>
          ) : (
            <form
              onSubmit={handleSubmit}
              noValidate
              className="flex flex-col sm:flex-row sm:items-start gap-3 justify-center"
            >
              <div className="flex-1 max-w-xs mx-auto sm:mx-0 w-full">
                <div className="relative">
                  <input
                    id="welcome-gift-email"
                    type="email"
                    autoComplete="email"
                    inputMode="email"
                    aria-label="Email address for the welcome gift"
                    aria-invalid={Boolean(error)}
                    aria-describedby={error ? "welcome-gift-email-error" : undefined}
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                      if (error) setError(undefined);
                    }}
                    placeholder="your@email.com"
                    className={`w-full bg-black/50 border px-4 py-3 text-cream placeholder:text-cream/55 focus:outline-none focus:bg-black/70 transition-all rounded-sm text-base sm:text-sm ${
                      error
                        ? "border-red-500 focus:border-red-500 pr-10"
                        : "border-red-900/30 focus:border-red-600"
                    }`}
                  />
                  {error && (
                    <AlertCircle
                      aria-hidden="true"
                      className="w-4 h-4 text-red-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none"
                    />
                  )}
                </div>
                {error && (
                  <p
                    id="welcome-gift-email-error"
                    role="alert"
                    className="text-xs text-red-400 mt-1.5 flex items-center gap-1 text-left"
                  >
                    <AlertCircle aria-hidden="true" className="w-3 h-3 shrink-0" />
                    {error}
                  </p>
                )}
              </div>
              <div className="w-full max-w-xs mx-auto sm:mx-0 sm:w-auto">
                <Button
                  type="submit"
                  disabled={status === "sending"}
                  data-haptic="none"
                  className="btn-sheen bg-red-700 hover:bg-red-600 disabled:bg-red-900 disabled:cursor-not-allowed text-white h-auto min-h-11 border border-transparent px-6 py-3 uppercase tracking-wider font-semibold text-sm flex items-center justify-center gap-2 w-full sm:w-auto motion-safe:hover:scale-[1.02] motion-safe:active:scale-[0.98] disabled:hover:scale-100 disabled:active:scale-100"
                >
                  {status === "sending" ? (
                    <>
                      <Loader aria-hidden="true" className="w-4 h-4 animate-spin" />
                      Unlocking...
                    </>
                  ) : (
                    "Unlock It"
                  )}
                </Button>
              </div>
            </form>
          )}

          <p className="text-[11px] text-cream/60 mt-6">
            No spam — just drops, offers, and the occasional secret. Unsubscribe anytime.
          </p>
        </m.div>
      </div>
    </section>
  );
}
