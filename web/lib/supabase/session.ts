// Keep the browser's auth cookies through browser restarts.
// Supabase Auth remains responsible for deciding whether the refresh-token session is valid.
export const SESSION_COOKIE_OPTIONS = {
  // Browser cookie retention (400 days, the common browser maximum).
  // This does not extend or bypass Supabase Auth session expiry or revocation.
  maxAge: 60 * 60 * 24 * 400,
  path: "/",
  sameSite: "lax" as const,
  secure: process.env.NODE_ENV === "production",
};
