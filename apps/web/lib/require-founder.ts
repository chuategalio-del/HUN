import { cookies } from "next/headers";
import { redirect } from "next/navigation";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

type FounderIdentity = {
  authenticated: true;
  user: { email: string; role: "founder" };
};

export async function requireFounder(): Promise<FounderIdentity["user"]> {
  const cookieStore = await cookies();
  const session = cookieStore.get("hun_founder_session")?.value;
  if (!session) redirect("/closed/login");

  let response: Response;
  try {
    response = await fetch(`${API}/v1/auth/me`, {
      headers: { Cookie: `hun_founder_session=${session}` },
      cache: "no-store",
    });
  } catch {
    throw new Error("HUN Identity service is unavailable; private content remains locked.");
  }

  if (response.status === 401) redirect("/closed/login");
  if (!response.ok) {
    throw new Error("HUN Identity verification failed; private content remains locked.");
  }

  const identity = (await response.json()) as FounderIdentity;
  if (!identity.authenticated || identity.user.role !== "founder") redirect("/closed/login");
  return identity.user;
}
