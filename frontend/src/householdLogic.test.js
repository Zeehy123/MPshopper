import test from "node:test";
import assert from "node:assert/strict";
import {
  formatInviteCode,
  inviteMessage,
  isCompleteInviteCode,
  normalizeInviteCode,
} from "./householdLogic.js";

test("a typed code is tidied up however it is written", () => {
  assert.equal(normalizeInviteCode(" abcd-2345 "), "ABCD2345");
  assert.equal(normalizeInviteCode("abcd 2345"), "ABCD2345");
  assert.equal(normalizeInviteCode(null), "");
});

test("only eight characters make a complete code", () => {
  assert.equal(isCompleteInviteCode("ABCD-2345"), true);
  assert.equal(isCompleteInviteCode("ABCD-234"), false);
  assert.equal(isCompleteInviteCode(""), false);
});

test("a code is shown in two groups of four", () => {
  assert.equal(formatInviteCode("abcd2345"), "ABCD-2345");
  assert.equal(formatInviteCode("ABC"), "ABC");
});

test("the invite message names the household and carries the code", () => {
  const text = inviteMessage("The Okafors", "ABCD2345");
  assert.match(text, /The Okafors/);
  assert.match(text, /ABCD-2345/);
});
