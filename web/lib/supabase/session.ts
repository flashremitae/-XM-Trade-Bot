// Keep authenticated browser sessions across reloads and browser restarts.
// Supabase refresh-token rotation continues to maintain the session securely.
export const SESSION_COOKIE_OPTIONS = {
  maxAge: 60 * 60 * 24 * 30,
  path: "/",
  sameSite: "lax" as const,
  secure: process.env.NODE_ENV === "production",
};
