import policyFile from "../../config/policy.json";
import type { Policy } from "./index";

// The built-in rules from config/policy.json (contract C4)
export const DEFAULT_POLICY = policyFile as unknown as Policy;

function isPolicy(p: unknown): p is Policy {
  return !!p && typeof p === "object" && "rules" in p && "default" in p;
}

// Saved policy if there is one, otherwise the built-in file
export async function loadPolicy(): Promise<Policy> {
  try {
    const { policy } = await chrome.storage.local.get("policy");
    if (isPolicy(policy)) return policy;
  } catch {
    // storage unavailable - fall back
  }
  return DEFAULT_POLICY;
}

export async function savePolicy(policy: Policy): Promise<void> {
  await chrome.storage.local.set({ policy });
}

// Approved AI tools: a list of domains like "chatgpt.com"
export async function loadApprovedTools(): Promise<string[]> {
  try {
    const { approved_tools } = await chrome.storage.local.get("approved_tools");
    if (Array.isArray(approved_tools)) return approved_tools;
  } catch {
    // fall back
  }
  return [];
}

export async function saveApprovedTools(domains: string[]): Promise<void> {
  await chrome.storage.local.set({ approved_tools: domains });
}