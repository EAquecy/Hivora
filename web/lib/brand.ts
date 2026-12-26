// The name is still subject to a trademark check. Change it here and in the server's BRAND_NAME.
export const BRAND = process.env.NEXT_PUBLIC_BRAND_NAME ?? "Hivora";
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000").replace(/\/$/, "");
export const NOTICE_EMAIL = process.env.NEXT_PUBLIC_NOTICE_EMAIL ?? "";
