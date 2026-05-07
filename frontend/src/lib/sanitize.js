// Client-side sanitization helpers. Applied at submit time, not on every
// keystroke — keeps typing smooth. Backend also validates length/type via
// pydantic, so this is defense in depth.

const MAX_ANSWER_LENGTH = 20000;
const MAX_SINGLELINE_LENGTH = 200;
const MAX_EMAIL_LENGTH = 254; // RFC 5321 practical limit

// Strip HTML-ish brackets and control characters that could cause issues
// when rendered or stored. We deliberately keep normal punctuation and
// non-ASCII text intact — students may legitimately write in any language.
const HTML_TAGS = /<[^>]*>/g;
// Keep \n and \t; strip everything else in the control range.
const CONTROL_CHARS = /[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/g;

export function sanitizeAnswer(text) {
  if (typeof text !== "string") return "";
  return text
    .replace(HTML_TAGS, "")
    .replace(CONTROL_CHARS, "")
    .slice(0, MAX_ANSWER_LENGTH)
    .trim();
}

export function sanitizeSingleLine(text, maxLen = MAX_SINGLELINE_LENGTH) {
  if (typeof text !== "string") return "";
  return text
    .replace(HTML_TAGS, "")
    .replace(/[\r\n\t]/g, " ")
    .replace(CONTROL_CHARS, "")
    .slice(0, maxLen)
    .trim();
}

export function sanitizeEmail(email) {
  return sanitizeSingleLine(email, MAX_EMAIL_LENGTH).toLowerCase();
}

// Simple email shape check. Final authority is the server — this is just
// to give instant feedback before a round-trip.
const EMAIL_SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(email) {
  return EMAIL_SHAPE.test(email || "");
}

export function validatePassword(password) {
  if (!password || password.length < 8) {
    return "Password must be at least 8 characters.";
  }
  if (password.length > 128) {
    return "Password is too long.";
  }
  return null;
}
