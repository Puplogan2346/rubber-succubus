/**
 * DRAFT legal page content — templates for owner review, not legal advice.
 *
 * Every [BRACKETED] value needs replacing with your real details, and the
 * whole text deserves a read-through (ideally by a lawyer familiar with
 * adult-content businesses) before you rely on it. While `legalReviewed` is
 * false, Legal.tsx hides this draft text, shows an "under review" notice, and
 * emits a `noindex` robots tag; flip `legalReviewed` to true once you've
 * finalized the copy.
 *
 * ADULT-CONTENT PROCESSOR WARNING: Stripe and Mailchimp prohibit sexually
 * explicit adult services under their Terms of Service / Acceptable Use
 * Policies and can freeze funds or terminate accounts. Verify adult-friendly
 * payment processors (e.g., CCBill, Epoch, Segpay, Paxum, Cosmo Payment, or
 * creator platforms like OnlyFans / JustFor.Fans) and adult-friendly email
 * providers before configuring integrations or publishing final legal copy.
 */

import { brand } from "./site";

/** Set to true after you've reviewed/edited the text below. */
export const legalReviewed = false;

export interface LegalSection {
  heading?: string;
  body: string[];
}

export interface LegalDoc {
  title: string;
  description: string;
  lastUpdated: string;
  sections: LegalSection[];
}

export const legalDocs: Record<"privacy" | "terms" | "compliance", LegalDoc> = {
  privacy: {
    title: "Privacy Policy",
    description: "How this site handles your information.",
    lastUpdated: "[DATE — set when finalized]",
    sections: [
      {
        body: [
          `${brand.name} ("this site") is a portfolio and booking site for custom adult content. Your privacy and discretion matter here — this policy explains what little information the site touches and where it goes.`,
        ],
      },
      {
        heading: "What this site collects",
        body: [
          "The site itself has no accounts, no databases, and stores nothing about you on any server it controls. Two things are kept in your own browser only: your 18+ confirmation and any dismissed announcement banner. Clearing your browser data removes both.",
          "Information you type into the contact, booking, or newsletter forms is sent directly to the third-party services below — it is not stored by this site.",
        ],
      },
      {
        heading: "Third-party services",
        body: [
          "Form submissions are delivered through the configured form provider (such as Formspree) for contact and custom-order inquiries. Newsletter signups are handled by the configured mailing-list provider. Payments are handled entirely on the third-party payment processor's own hosted pages — this site never sees or stores payment card details. [REVIEW: name your actual adult-friendly payment processor and email provider once configured.]",
          "If analytics are enabled, they load only after you confirm you are 18 or older. Depending on configuration, this site may use privacy-friendly, cookieless Plausible Analytics (which measures aggregate page views and referrals without cookies or cross-site tracking) and/or Google Analytics (which collects standard usage data such as pages visited, referring platform, and approximate region). No advertising identifiers are used, and analytics data is not shared beyond the configured analytics service. [REVIEW: keep only the analytics provider(s) you actually enable.]",
          "Each of these services has its own privacy policy that governs the data you send it.",
        ],
      },
      {
        heading: "Discretion",
        body: [
          "This site sends a strict no-referrer policy so your browser does not tell external sites you came from here when you follow outbound links. Client work and correspondence are never shared without explicit written permission.",
        ],
      },
      {
        heading: "Your choices",
        body: [
          `You can unsubscribe from the newsletter at any time via the link in any email. To ask about or request deletion of anything you've submitted through a form, email ${brand.email}.`,
        ],
      },
      {
        heading: "Contact",
        body: [`Questions about this policy: ${brand.email}.`],
      },
    ],
  },

  terms: {
    title: "Terms of Service",
    description: "The terms that apply to using this site and commissioning work.",
    lastUpdated: "[DATE — set when finalized]",
    sections: [
      {
        heading: "Adults only",
        body: [
          "This site contains adult material and is strictly for adults 18 years of age or older (or the age of majority where you live, if higher). By using the site you confirm you meet that requirement and that viewing adult content is legal in your jurisdiction.",
        ],
      },
      {
        heading: "Content ownership",
        body: [
          `All content on this site — photography, video, text, and branding — is the property of ${brand.name} unless stated otherwise. It may not be downloaded, reproduced, redistributed, or reposted anywhere without explicit written permission. Unauthorized redistribution of paid or private content is a violation of these terms and applicable copyright law.`,
        ],
      },
      {
        heading: "Custom orders & bookings",
        body: [
          "Custom work is priced and commissioned on a quote-by-quote basis. Before you book, we agree in writing on the scope, delivery timeline, included revisions, payment method, and any deposit required to reserve your slot. Payments are processed through the third-party payment processor specified in your quote.",
          "Any deposits on commissioned work are non-refundable once production has begun. [REVIEW: confirm your actual refund/cancellation policy.]",
          "All custom work stays within the boundaries discussed during consultation. Requests may be declined at the creator's sole discretion, before or during a project, with any unearned payment returned.",
        ],
      },
      {
        heading: "Client content & privacy",
        body: [
          "Commissioned content is delivered for the personal use agreed at booking. Client identities and correspondence are kept confidential and are never shared without explicit written permission.",
        ],
      },
      {
        heading: "Acceptable use",
        body: [
          "You agree not to use this site or its content for anything unlawful, to misrepresent your age, or to attempt to scrape, mirror, or archive the site's content.",
        ],
      },
      {
        heading: "Liability",
        body: [
          'The site is provided "as is" without warranties of any kind. To the fullest extent permitted by law, the creator is not liable for indirect or consequential damages arising from use of the site.',
        ],
      },
      {
        heading: "Governing law",
        body: [
          "These terms are governed by the laws of the State of [STATE], without regard to conflict-of-law rules. [REVIEW with a lawyer.]",
        ],
      },
      {
        heading: "Contact",
        body: [`Questions about these terms: ${brand.email}.`],
      },
    ],
  },

  compliance: {
    title: "18 U.S.C. § 2257 Statement",
    description: "Age verification and records compliance statement.",
    lastUpdated: "[DATE — set when finalized]",
    sections: [
      {
        body: [
          "All models, actors, actresses, and other persons who appear in any visual depiction of actual or simulated sexually explicit conduct appearing or otherwise contained on this website were over the age of eighteen (18) years at the time the visual depiction was produced.",
          "Records required to be maintained pursuant to 18 U.S.C. § 2257 and 28 C.F.R. Part 75 are kept by the Custodian of Records:",
          "[LEGAL NAME OF CUSTODIAN]\n[STREET ADDRESS — a business address or registered agent, not necessarily your home]\n[CITY, STATE ZIP]",
          "[REVIEW: a lawyer can confirm which of your content categories require §2257 records and whether any exemption statement applies. Do not publish this page with placeholders.]",
        ],
      },
    ],
  },
};

export type LegalDocKey = keyof typeof legalDocs;
