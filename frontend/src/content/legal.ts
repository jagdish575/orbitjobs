/**
 * Legal texts, in English. They describe what this codebase actually collects and stores.
 * OPERATOR_DETAILS must be completed with the real legal entity before public launch,
 * and the texts should be reviewed by counsel for the launch jurisdictions.
 */
export const LEGAL_UPDATED = "2026-12-16";
export const OPERATOR_DETAILS = "[Operator legal name, registered address and jurisdiction — to be completed before launch]";

export type LegalDoc = { title: string; sections: { heading: string; paragraphs: string[] }[] };

export const privacy: LegalDoc = {
  title: "Privacy policy",
  sections: [
    { heading: "Who we are", paragraphs: [`JobOrbit AI is operated by ${OPERATOR_DETAILS}. You can reach us through the contact page.`] },
    {
      heading: "What we collect",
      paragraphs: [
        "Account details: your name, email address, chosen language, the role you signed up with, and a one-way hash of your password. We never store your password itself.",
        "Profile details you choose to add: headline, phone number, location, work history, education, certifications, skills, links, job preferences and a profile photo. Employers add company name, company email, website, industry, location, description and a logo.",
        "Sign-in records: when you sign in we store the session, the IP address and the browser's user-agent string so we can secure your account and let you sign out everywhere.",
        "Security and audit records: account actions such as registration, sign-in, password reset and account deletion are logged with the time and IP address.",
        "Outbound clicks: when you press Apply we record which job was clicked and a keyed hash of your IP address (not the address itself), and your account if you are signed in.",
        "Newsletter and contact: your email address and language if you subscribe, and the name, email and message you send through the contact form.",
        "Job activity you choose to keep: saved jobs, the last 50 jobs you viewed, the applications you record with their status and notes, and your job alerts and email settings.",
        "Email records: for each alert, digest or reminder we send, the time, the type of email, the jobs it listed and whether delivery succeeded.",
      ],
    },
    {
      heading: "Resumes",
      paragraphs: [
        "If you upload a resume we store the file privately; only you can download it. Every file is scanned for viruses before we read it, and files that fail the scan are deleted at once.",
        "We read the text of the resume to suggest profile details. Nothing is added to your profile until you review the suggestions and choose Save to profile.",
        "AI help is optional and off unless you tick it for an upload. When you tick it, the text of that resume (up to 12,000 characters) is sent to our AI provider to suggest missing details. We record only how many tokens the request used, never its content.",
        "We keep the text and the details we read from a resume only until you review them, and never longer than 7 days. The file stays until you delete it or delete your account.",
      ],
    },
    {
      heading: "How we use it",
      paragraphs: [
        "To run your account, show your profile to you, send the emails you ask for (confirmation, password reset, newsletter), keep the service secure, and count outbound application clicks so employers and we can see which listings are useful.",
        "We do not sell personal data. We do not use your data for advertising profiles. If we introduce advertising, we will ask for consent where the law requires it before any advertising cookies are set.",
      ],
    },
    {
      heading: "Who we share it with",
      paragraphs: [
        "Our hosting provider stores the service's data. Our email provider delivers the emails we send you. When you choose AI help for a resume, our AI provider (EURI by Euron) receives that resume's text to return suggestions. They process data only on our instructions.",
        "When you press Apply you leave JobOrbit AI for the employer's own site. What you share there is governed by that employer's privacy policy, not this one.",
      ],
    },
    {
      heading: "How long we keep it",
      paragraphs: [
        "Sessions expire after 14 days (8 hours for administrators). Password-reset links expire after 60 minutes and confirmation links after 48 hours.",
        "When you delete your account we remove your profile and company link immediately, sign you out everywhere and replace your name and email with placeholders. Audit records keep the anonymised account reference so security history stays intact.",
        "Contact messages are kept for up to 24 months. Newsletter records are kept until you unsubscribe.",
        "Account deletion also removes your resumes and their files, saved and viewed jobs, recorded applications, alerts, email settings and any emails not yet sent. Records of emails already sent keep only their type, delivery status and dates, linked to the anonymised account. If an address permanently refused our email, it stays on a do-not-send list so we never retry it.",
      ],
    },
    {
      heading: "Your rights",
      paragraphs: [
        "You can view and edit your profile at any time, change your language, and delete your account from Settings. You can also contact us to request a copy of your data, a correction, or to object to processing.",
        "Alerts, digests and reminders are off unless you turn them on. Every one of these emails has a one-click unsubscribe link, and you can change all of them in Settings.",
      ],
    },
    { heading: "Children", paragraphs: ["JobOrbit AI is not intended for people under 16."] },
    { heading: "Changes", paragraphs: ["We will update the date at the top of this page when we change this policy, and email account holders about significant changes."] },
  ],
};

export const terms: LegalDoc = {
  title: "Terms of service",
  sections: [
    { heading: "The service", paragraphs: [`JobOrbit AI, operated by ${OPERATOR_DETAILS}, helps people find job openings published by employers and lets employers present their company. It is free for candidates and employers during the launch period.`] },
    {
      heading: "Listings",
      paragraphs: [
        "Most listings come from employers' own career pages and public job feeds. We check that listings are still open and remove duplicates, but we can't guarantee that every listing is accurate, current or still accepting applications. The employer's own page is the authoritative source.",
        "Applying happens on the employer's site. We are not party to any hiring decision or employment relationship.",
      ],
    },
    {
      heading: "Your account",
      paragraphs: [
        "Give accurate information and keep your password to yourself. You are responsible for activity on your account. You can delete it at any time from Settings.",
        "Employer accounts must represent a real organisation that the person registering is authorised to act for. We review employers before marking a company as verified and may decline or remove companies.",
      ],
    },
    {
      heading: "Acceptable use",
      paragraphs: [
        "Don't post or submit false, discriminatory or illegal content; impersonate others; scrape the service in bulk; probe or disrupt its security; or use it to send unsolicited messages. We may suspend accounts that do.",
      ],
    },
    { heading: "Content you provide", paragraphs: ["You keep ownership of what you upload. You give us permission to store and display it as needed to run the service for you."] },
    { heading: "Liability", paragraphs: ["The service is provided as is. To the extent the law allows, we are not liable for losses arising from listings published by third parties or from decisions made by employers."] },
    { heading: "Changes and termination", paragraphs: ["We may change or discontinue features. We will update the date above when these terms change and notify account holders of significant changes."] },
    { heading: "Governing law", paragraphs: ["[Governing law and venue — to be completed with the operator's details before launch.]"] },
  ],
};

export const cookies: LegalDoc = {
  title: "Cookies",
  sections: [
    {
      heading: "Cookies we set",
      paragraphs: [
        "jo_session — keeps you signed in. Set only after you sign in; HttpOnly; expires after 14 days or when you sign out.",
        "jo_csrf — a random value that protects forms against cross-site request forgery. Expires after 14 days.",
        "NEXT_LOCALE — remembers the language you chose. Expires after one year.",
      ],
    },
    {
      heading: "What we don't set",
      paragraphs: [
        "We don't currently use analytics, advertising or third-party tracking cookies. If that changes we will update this page and, where the law requires, ask for your consent first.",
      ],
    },
    { heading: "Managing cookies", paragraphs: ["You can delete cookies in your browser settings. Without jo_session you will be signed out; without jo_csrf forms will ask the browser for a new one."] },
  ],
};
