// Small rules for household invite codes, kept free of the browser so they are testable.

// what is typed or pasted -> the 8 characters the server expects
export const normalizeInviteCode = (text) =>
  String(text ?? "").replace(/[^a-z0-9]/gi, "").toUpperCase();

export const isCompleteInviteCode = (text) => normalizeInviteCode(text).length === 8;

// ABCD2345 -> ABCD-2345, easier to read out loud
export function formatInviteCode(code) {
  const clean = normalizeInviteCode(code);
  return clean.length === 8 ? `${clean.slice(0, 4)}-${clean.slice(4)}` : clean;
}

// the text sent to a family member
export const inviteMessage = (name, code) =>
  `Join "${name}" on My Grocery Shopper: open the app, go to More > Household, ` +
  `choose Join, and enter the code ${formatInviteCode(code)}.`;
