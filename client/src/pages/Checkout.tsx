import { Button } from "@/components/ui/button";
import { useLocation, useRoute } from "wouter";
import { ShieldCheck, CreditCard, ExternalLink, ArrowLeft, Check, AlertCircle, Loader } from "lucide-react";
import { useState } from "react";
import { m, AnimatePresence } from "framer-motion";
import PageWrapper from "@/components/PageWrapper";
import { brand, getService, integrations, isConfigured } from "@/config/site";
import { emailError, requiredText } from "@/lib/validation";
import { tapMedium } from "@/lib/haptics";
import { usePageMeta } from "@/hooks/usePageMeta";

interface FormErrors {
  name?: string;
  email?: string;
  details?: string;
}

export default function Checkout() {
  const [, navigate] = useLocation();
  const [, params] = useRoute("/checkout/:serviceId");

  const [form, setForm] = useState({ name: "", email: "", details: "" });
  const [step, setStep] = useState<1 | 2>(1);
  const [errors, setErrors] = useState<FormErrors>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

  const serviceId = params?.serviceId || "custom-order";

  const service = getService(serviceId);
  usePageMeta({ title: service.checkoutTitle });
  const stripeLink = integrations.stripePaymentLinks[service.id];
  const isStripeConfigured = isConfigured(stripeLink);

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
    if (validateForm()) {
      setErrors({});
      setStep(2);
    }
  };

  const handleStripePayment = async () => {
    tapMedium();
    setIsSubmitting(true);
    setSubmitError("");

    try {
      if (isStripeConfigured) {
        const url = new URL(stripeLink);
        if (form.email) url.searchParams.set("prefilled_email", form.email);
        window.location.assign(url.toString());
      } else {
        // Fallback to email
        const subject = encodeURIComponent(`Booking Inquiry: ${service.checkoutTitle}`);
        const body = encodeURIComponent(
          `Name: ${form.name}\nEmail: ${form.email}\nService: ${service.checkoutTitle}\n\nProject Details:\n${form.details}`
        );
        window.location.href = `mailto:${brand.email}?subject=${subject}&body=${body}`;
      }
    } catch (error) {
      setSubmitError("Couldn’t open the next step. Please try again or contact me by email.");
      console.error("Payment error:", error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <PageWrapper>
      <div className="pb-20 px-4 sm:px-6 flex items-start justify-center min-h-[calc(100svh-4rem)]">
        <div className="max-w-lg w-full mt-8 md:mt-12">

          {/* Back button */}
          <m.button
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            onClick={() => navigate("/services")}
            className="flex items-center gap-2 text-sm text-cream/50 hover:text-cream transition-colors mb-8 group"
          >
            <ArrowLeft className="w-4 h-4 group-hover:-translate-x-1 transition-transform" />
            Back to Services
          </m.button>

          {/* Progress Indicator */}
          <m.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex items-center gap-3 mb-8"
          >
            <div className={`flex items-center gap-2 text-xs uppercase tracking-wider ${step >= 1 ? "text-red-400" : "text-cream/30"}`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-semibold border ${
                step > 1 ? "bg-red-700 border-red-700 text-white" : step === 1 ? "border-red-700 text-red-400" : "border-cream/20 text-cream/30"
              }`}>
                {step > 1 ? <Check className="w-3 h-3" /> : "1"}
              </div>
              Details
            </div>
            <div className={`flex-1 h-px ${step > 1 ? "bg-red-700" : "bg-red-900/30"}`} />
            <div className={`flex items-center gap-2 text-xs uppercase tracking-wider ${step >= 2 ? "text-red-400" : "text-cream/30"}`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[10px] font-semibold border ${
                step === 2 ? "border-red-700 text-red-400" : "border-cream/20 text-cream/30"
              }`}>
                2
              </div>
              {isStripeConfigured ? "Payment" : "Review"}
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
              <div className="w-12 h-12 shrink-0 bg-red-950/40 border border-red-900/40 rounded-sm flex items-center justify-center text-2xl">
                {service.emoji}
              </div>
              <div className="min-w-0 flex-1 [overflow-wrap:anywhere]">
                <h2 className="text-lg font-serif italic">{service.checkoutTitle}</h2>
                <p className="text-cream/45 text-xs mt-0.5">{service.checkoutDescription}</p>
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
                <h3 className="font-serif italic text-xl mb-1">Your Details</h3>
                <p className="text-cream/40 text-xs mb-6">Add your name, email, and what you'd like to make.</p>

                <form onSubmit={handleFormSubmit} className="space-y-4">
                  {/* Name Field */}
                  <div>
                    <label htmlFor="checkout-name" className="block text-[10px] uppercase tracking-widest text-cream/40 mb-2">
                      Your Name <span className="text-red-400">*</span>
                    </label>
                    <div className="relative">
                      <input
                        id="checkout-name"
                        type="text"
                        value={form.name}
                        onChange={(e) => {
                          setForm({ ...form, name: e.target.value });
                          if (errors.name) setErrors({ ...errors, name: undefined });
                        }}
                        placeholder="How should I address you?"
                        className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder-cream/25 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                          errors.name ? "border-red-500 focus:border-red-500" : "border-red-900/30 focus:border-red-600"
                        }`}
                      />
                      {errors.name && (
                        <AlertCircle className="absolute right-3 top-3.5 w-4 h-4 text-red-400" />
                      )}
                    </div>
                    {errors.name && (
                      <p className="text-xs text-red-400 mt-1.5 flex items-center gap-1">
                        <AlertCircle className="w-3 h-3" />
                        {errors.name}
                      </p>
                    )}
                  </div>

                  {/* Email Field */}
                  <div>
                    <label htmlFor="checkout-email" className="block text-[10px] uppercase tracking-widest text-cream/40 mb-2">
                      Email <span className="text-red-400">*</span>
                    </label>
                    <div className="relative">
                      <input
                        id="checkout-email"
                        type="email"
                        value={form.email}
                        onChange={(e) => {
                          setForm({ ...form, email: e.target.value });
                          if (errors.email) setErrors({ ...errors, email: undefined });
                        }}
                        placeholder="your@email.com"
                        className={`w-full bg-black/50 border px-4 py-4 text-base sm:text-sm text-cream placeholder-cream/25 focus:outline-none focus:bg-black/70 transition-all rounded-sm ${
                          errors.email ? "border-red-500 focus:border-red-500" : "border-red-900/30 focus:border-red-600"
                        }`}
                      />
                      {errors.email && (
                        <AlertCircle className="absolute right-3 top-3.5 w-4 h-4 text-red-400" />
                      )}
                    </div>
                    {errors.email && (
                      <p className="text-xs text-red-400 mt-1.5 flex items-center gap-1">
                        <AlertCircle className="w-3 h-3" />
                        {errors.email}
                      </p>
                    )}
                  </div>

                  {/* Project Details */}
                  <div>
                    <label htmlFor="checkout-details" className="block text-[10px] uppercase tracking-widest text-cream/40 mb-2">Project details</label>
                    <textarea
                      id="checkout-details"
                      rows={4}
                      value={form.details}
                      onChange={(e) => setForm({ ...form, details: e.target.value })}
                      placeholder="What do you want to shoot? Any date or location in mind?"
                      className="w-full bg-black/50 border border-red-900/30 px-4 py-4 text-base sm:text-sm text-cream placeholder-cream/25 focus:outline-none focus:border-red-600 focus:bg-black/70 transition-all rounded-sm resize-none"
                    />
                    <p className="text-xs text-cream/30 mt-1">Optional</p>
                  </div>

                  <m.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
                    <Button
                      type="submit"
                      className="w-full btn-sheen bg-red-700 hover:bg-red-600 text-white py-4 sm:py-3 px-6 uppercase tracking-wider font-semibold text-sm sm:text-xs"
                    >
                      {isStripeConfigured ? "Continue to payment" : "Review inquiry"}
                    </Button>
                  </m.div>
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
                <h3 className="font-serif italic text-xl mb-1">{isStripeConfigured ? "Confirm & pay" : "Review your inquiry"}</h3>
                <p className="text-cream/40 text-xs mb-6">
                  {isStripeConfigured
                    ? "Check your details, then pay through Stripe."
                    : "Open your email draft and send it to ask for a quote."}
                </p>

                {/* Error Message */}
                {submitError && (
                  <m.div
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    className="mb-4 p-3 bg-red-950/30 border border-red-900/40 rounded-sm flex items-center gap-2 text-xs text-red-300"
                  >
                    <AlertCircle className="w-4 h-4" />
                    {submitError}
                  </m.div>
                )}

                {/* Summary */}
                <div className="space-y-3 mb-6 p-4 bg-black/40 border border-red-900/15 rounded-sm">
                  <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                    <span className="text-cream/45">Name</span>
                    <span className="text-right text-cream/90 font-medium [overflow-wrap:anywhere]">{form.name}</span>
                  </div>
                  <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                    <span className="text-cream/45">Email</span>
                    <span className="text-right text-cream/90 font-medium [overflow-wrap:anywhere]">{form.email}</span>
                  </div>
                  <div className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                    <span className="text-cream/45">Service</span>
                    <span className="text-right text-cream/90 font-medium [overflow-wrap:anywhere]">{service.checkoutTitle}</span>
                  </div>
                  {form.details && (
                    <div className="border-t border-red-900/15 pt-3">
                      <p className="text-cream/45 text-xs mb-1">Project details</p>
                      <p className="text-cream/70 text-sm whitespace-pre-wrap [overflow-wrap:anywhere]">{form.details}</p>
                    </div>
                  )}
                </div>

                <m.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
                  <Button
                    onClick={handleStripePayment}
                    disabled={isSubmitting}
                    className="w-full btn-sheen bg-red-700 hover:bg-red-600 disabled:bg-red-900 disabled:cursor-not-allowed text-white py-3 uppercase tracking-wider font-semibold flex items-center justify-center gap-2 text-sm transition-all"
                  >
                    {isSubmitting ? (
                      <>
                        <Loader className="w-4 h-4 animate-spin" />
                        Processing...
                      </>
                    ) : isStripeConfigured ? (
                      <>
                        <CreditCard className="w-4 h-4" />
                        Pay with Stripe
                        <ExternalLink className="w-3 h-3" />
                      </>
                    ) : (
                      <>
                        <ExternalLink className="w-4 h-4" />
                        Open email draft
                      </>
                    )}
                  </Button>
                </m.div>

                <button
                  onClick={() => setStep(1)}
                  disabled={isSubmitting}
                  className="w-full text-center text-xs text-cream/35 hover:text-cream/60 mt-4 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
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
            className="flex items-center justify-center gap-2 text-[11px] text-cream/30"
          >
            <ShieldCheck className="w-3.5 h-3.5 text-red-900/70" />
            <span>{isStripeConfigured ? "Payment takes place on Stripe." : "Sending an inquiry does not reserve a session."}</span>
          </m.div>
        </div>
      </div>
    </PageWrapper>
  );
}
