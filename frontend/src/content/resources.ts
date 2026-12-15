/**
 * Original career articles. Written in English; other locales show an "available in English"
 * note rather than an unreviewed machine translation of long-form advice.
 */
export type Article = {
  slug: string;
  title: string;
  summary: string;
  readingMinutes: number;
  sections: { heading: string; paragraphs: string[] }[];
};

export const articles: Article[] = [
  {
    slug: "spot-a-fake-job-posting",
    title: "How to spot a fake job posting",
    summary: "Seven warning signs that a vacancy is a scam, and what to check before you share any personal details.",
    readingMinutes: 5,
    sections: [
      {
        heading: "Start with the employer, not the ad",
        paragraphs: [
          "A real vacancy almost always exists on the employer's own careers page or in its applicant tracking system. Search the company's official website for the role. If you can't find it there, treat the posting with caution.",
          "Check that the company's website, email domain and social profiles match each other. A recruiter writing from a free webmail address on behalf of a large company is a common sign of impersonation.",
        ],
      },
      {
        heading: "Warning signs",
        paragraphs: [
          "You're asked to pay for training, equipment, a background check or a visa before you're hired. Legitimate employers don't charge candidates to apply.",
          "The offer arrives without an interview, or the interview happens only by text chat. Salary far above the market rate for vague duties, pressure to decide within hours, and requests for bank details or ID scans early in the process are other strong signals.",
          "The job description is generic, full of spelling mistakes, or copied from another company's listing with the name changed.",
        ],
      },
      {
        heading: "How JobOrbit AI helps",
        paragraphs: [
          "Every listing on JobOrbit AI shows where we found it and when we last checked that it was still open. Apply always takes you to the employer's original application page, so you can confirm the address in your browser before entering anything.",
          "If something about a listing looks wrong, contact us and we'll review it.",
        ],
      },
    ],
  },
  {
    slug: "resume-for-applicant-tracking-systems",
    title: "Writing a resume that applicant tracking systems can read",
    summary: "Most large employers screen resumes with software first. Simple formatting choices decide whether yours is read correctly.",
    readingMinutes: 6,
    sections: [
      {
        heading: "Keep the layout simple",
        paragraphs: [
          "Applicant tracking systems extract text from your file. Columns, text boxes, tables and text inside images often come out scrambled or not at all. A single-column layout with clear headings is the safest choice.",
          "Use standard section names such as Experience, Education and Skills. Save as PDF or DOCX unless the employer asks for something else, and make sure the PDF contains real text rather than a scanned image.",
        ],
      },
      {
        heading: "Mirror the job's language honestly",
        paragraphs: [
          "Screening often looks for the skills and titles named in the job description. If you have a required skill, use the same wording the employer uses, for example “PostgreSQL” rather than only “SQL databases”.",
          "Don't add skills you don't have. Recruiters check, and a mismatch in the interview costs more than a missing keyword.",
        ],
      },
      {
        heading: "Show results, not duties",
        paragraphs: [
          "For each role, lead with what changed because of your work: time saved, revenue, customers served, incidents reduced. Numbers help a human reviewer once the software has passed your resume along.",
          "Keep dates consistent (month and year) and explain gaps briefly if you want to; a single line is enough.",
        ],
      },
    ],
  },
  {
    slug: "remote-job-interview",
    title: "Preparing for a remote job interview",
    summary: "A practical checklist for video interviews, from the technical setup to the questions remote employers ask.",
    readingMinutes: 4,
    sections: [
      {
        heading: "Test your setup the day before",
        paragraphs: [
          "Install and open the meeting software the employer uses, and check your camera, microphone and connection. Sit facing a window or lamp so your face is lit from the front.",
          "Have a phone number for the interviewer in case the call drops, and keep a copy of the job description and your resume open in another window.",
        ],
      },
      {
        heading: "Expect questions about how you work",
        paragraphs: [
          "Remote employers want evidence that you can work without someone watching. Prepare examples of how you plan your week, communicate progress in writing and unblock yourself when colleagues are in other time zones.",
          "Ask about overlap hours, how decisions are documented and how the team meets in person, if at all. The answers tell you a lot about what the job is really like.",
        ],
      },
      {
        heading: "Follow up in writing",
        paragraphs: [
          "Send a short note the same day that thanks the interviewer and adds anything you forgot to mention. Clear written communication is part of the job you're applying for.",
        ],
      },
    ],
  },
];

export function findArticle(slug: string): Article | undefined {
  return articles.find((a) => a.slug === slug);
}
