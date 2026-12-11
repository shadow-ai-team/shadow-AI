import type { DetectionResult } from "../detectors/index";

export type Action = "allow" | "warn" | "redact" | "block";
export type ToolStatus = "approved" | "unapproved" | "unknown";

// Contract C4
export interface Policy {
  rules: Record<string, Action>;
  unapproved_tool_with_any_sensitive: Action;
  default: Action;
}

const SEVERITY: Record<Action, number> = { allow: 0, warn: 1, redact: 2, block: 3 };

function mostSevere(a: Action, b: Action): Action {
  return SEVERITY[a] >= SEVERITY[b] ? a : b;
}

// What should happen to this prompt?
export function decide(result: DetectionResult, toolStatus: ToolStatus, policy: Policy): Action {
  if (result.categories.length === 0) return policy.default;

  let action: Action = "allow";
  for (const category of result.categories) {
    action = mostSevere(action, policy.rules[category] ?? policy.default);
  }
  if (toolStatus === "unapproved") {
    action = mostSevere(action, policy.unapproved_tool_with_any_sensitive);
  }
  return action;
}

// Should values of this category be replaced by placeholders when redacting?
// Yes if its rule is redact or block. On an unapproved tool, everything sensitive is.
export function redactsCategory(category: string, toolStatus: ToolStatus, policy: Policy): boolean {
  const rule = policy.rules[category] ?? policy.default;
  if (SEVERITY[rule] >= SEVERITY.redact) return true;
  return toolStatus === "unapproved" &&
    SEVERITY[policy.unapproved_tool_with_any_sensitive] >= SEVERITY.redact;
}