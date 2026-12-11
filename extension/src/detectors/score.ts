// Weights from Sweethe's plan, Day 4 step 4
const WEIGHTS: Record<string, number> = {
  AWS_KEY: 0.9, GOOGLE_API_KEY: 0.9, OPENAI_KEY: 0.9, GITHUB_TOKEN: 0.9,
  JWT: 0.9, PRIVATE_KEY: 0.9,
  HIGH_ENTROPY_SECRET: 0.5,
  AADHAAR: 0.7, PAN: 0.7, CREDIT_CARD: 0.7, BANK_ACCOUNT: 0.7, PASSPORT_IN: 0.7,
  SOURCE_CODE: 0.5, CONFIDENTIAL_MARKER: 0.5,
  PHONE_IN: 0.3, EMAIL: 0.3, IFSC: 0.3,
};

export function computeScore(categories: string[]): number {
  let safe = 1; // chance that nothing here is sensitive
  for (const c of categories) safe *= 1 - (WEIGHTS[c] ?? 0);
  return Math.round((1 - safe) * 100) / 100; // 2 decimal places
}