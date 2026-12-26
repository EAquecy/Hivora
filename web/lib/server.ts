import "server-only";
import { cookies } from "next/headers";
import { cache } from "react";
import type { Passport } from "./types";

/** Read a passport on the server, so shared links show a proper preview without JavaScript. */
export const getPassport = cache(async (hcid: string): Promise<Passport | null> => {
  const jar = await cookies();
  const session = jar.get("sessionid");
  const response = await fetch(`${process.env.BACKEND_URL ?? "http://localhost:8000"}/api/v1/works/${encodeURIComponent(hcid)}`, {
    cache: "no-store",
    headers: session ? { Cookie: `sessionid=${session.value}` } : {},
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Passport request failed: ${response.status}`);
  return response.json();
});
