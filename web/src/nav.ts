// Navigation model: grouped by what an officer is trying to do. Routes and order are unchanged.
export type NavItem = { route: string; label: string; sub: string; group: string };

export const NAV: NavItem[] = [
  { route: "command", label: "Command Centre", sub: "Every monitored asset and its risk at a glance", group: "Overview" },
  { route: "triage", label: "Batch Triage", sub: "Upload citizen complaints and auto-sort them", group: "Bring in reports" },
  { route: "lab", label: "Signal Lab", sub: "Test a single report in any language", group: "Bring in reports" },
  { route: "genealogy", label: "Incident Genealogy", sub: "How scattered reports join into one incident", group: "Investigate an asset" },
  { route: "fingerprint", label: "Failure Fingerprint", sub: "Which kind of failure is building up, and how fast", group: "Investigate an asset" },
  { route: "nearmiss", label: "Near-Miss Radar", sub: "Reports that almost triggered an alert", group: "Investigate an asset" },
  { route: "blackbox", label: "Black Box", sub: "Rewind what the system knew at any moment", group: "Investigate an asset" },
  { route: "inspection", label: "Inspection Brief", sub: "A printable checklist for engineers on site", group: "Act" },
  { route: "replay", label: "Morbi Replay", sub: "The 2022 bridge collapse, replayed hour by hour", group: "Proof & honesty" },
  { route: "eval", label: "Precision & Recall", sub: "How often the system is right, and where it fails", group: "Proof & honesty" },
  { route: "implementation", label: "Implementation", sub: "Deploy on the grievance portals states already run", group: "Deploy nationally" },
];

export const navOf = (route: string) => {
  const i = NAV.findIndex((n) => n.route === route);
  return i < 0 ? undefined : { ...NAV[i], n: String(i + 1).padStart(2, "0") };
};

export const GROUP_DESC: Record<string, string> = {
  "Overview": "Start here. See which bridges, buildings and roads have growing warnings.",
  "Bring in reports": "Get citizen complaints into the system — a whole batch, or one sentence at a time.",
  "Investigate an asset": "Dig into one asset: how its reports connect, what kind of failure they point to, and what nearly triggered an alert.",
  "Act": "Turn evidence into an order engineers can take on site.",
  "Proof & honesty": "See the system tested on the Morbi collapse, and exactly where it gets things wrong.",
  "Deploy nationally": "How DaraarVec plugs into existing state grievance portals without replacing them.",
};

export const LEVEL_WORDS: Record<string, string> = { RED: "act now", AMBER: "watch", GREEN: "no action" };
